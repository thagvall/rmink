"""A body put in a pose: a skeleton, how the skin follows it, and poses given
as the direction each bone points in."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import sparse

from .mesh import Mesh

SIDES = (("v", 1.0), ("h", -1.0))  # the model's left (+x) and right


@dataclass
class Skelett:
    names: list[str]
    parents: list[int]  # -1 for the root; a parent comes before its children
    starts: np.ndarray  # (B, 3)
    ends: np.ndarray  # (B, 3)
    thick: np.ndarray  # (B,) how far from the bone the body reaches
    middle: float  # x of the body's middle

    @classmethod
    def from_toml(cls, data: dict) -> Skelett:
        middle = float(data.get("mitt", 0.0))
        rows = [(name, b, 1.0, "") for name, b in data.get("ben", {}).items()]
        for letter, sign in SIDES:
            rows += [(f"{letter}_{n}", b, sign, letter) for n, b in data.get("sida", {}).items()]
        names = [r[0] for r in rows]
        own = set(data.get("ben", {}))
        parents, starts, ends, thick = [], [], [], []
        for _, bone, sign, letter in rows:
            parent = bone.get("foralder", "")
            if parent and parent not in own:
                parent = f"{letter}_{parent}"
            parents.append(names.index(parent) if parent else -1)
            flip = np.array([sign, 1.0, 1.0])
            starts.append(np.array(bone["start"], float) * flip + [middle, 0, 0])
            ends.append(np.array(bone["slut"], float) * flip + [middle, 0, 0])
            thick.append(float(bone.get("tjocklek", 0.05)))
        if any(p >= i for i, p in enumerate(parents)):
            raise ValueError("Ett ben ska stå efter sin förälder i skelettet.")
        return cls(names, parents, np.array(starts), np.array(ends), np.array(thick), middle)

    def weights(self, mesh: Mesh, rounds: int = 24) -> np.ndarray:
        """``(N, B)``: how much each point follows each bone. A point belongs
        to the bone it is nearest, measured in that bone's thickness, and the
        shares are then evened out over the surface so that joints bend softly."""
        p = mesh.points
        near = np.empty((len(p), len(self.names)))
        for b in range(len(self.names)):
            a, d = self.starts[b], self.ends[b] - self.starts[b]
            t = np.clip((p - a) @ d / (d @ d), 0.0, 1.0)
            near[:, b] = np.linalg.norm(p - (a + t[:, None] * d), axis=1) / self.thick[b]
            # a leg or an arm takes no points from the other side of the body
            side = self.names[b][:2]
            if side == "v_":
                near[p[:, 0] < self.middle, b] = np.inf
            elif side == "h_":
                near[p[:, 0] > self.middle, b] = np.inf
        w = np.zeros_like(near)
        w[np.arange(len(p)), near.argmin(1)] = 1.0
        edges, _ = mesh.edges
        n = len(p)
        i = np.concatenate([edges[:, 0], edges[:, 1]])
        j = np.concatenate([edges[:, 1], edges[:, 0]])
        link = sparse.csr_matrix((np.ones(len(i)), (i, j)), shape=(n, n))
        degree = np.maximum(np.asarray(link.sum(1)).ravel(), 1.0)
        for _ in range(rounds):
            w = 0.5 * w + 0.5 * (link @ w) / degree[:, None]
        return w / w.sum(1, keepdims=True)


def _turn(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The smallest rotation that takes the direction ``a`` to ``b``."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    axis = np.cross(a, b)
    s, c = np.linalg.norm(axis), float(a @ b)
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        # straight back: turn half a circle about any axis across
        other = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
        axis = np.cross(a, other)
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    k = axis / s
    cross = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * cross + (1 - c) * cross @ cross


def pose(mesh: Mesh, skelett: Skelett, weights: np.ndarray, riktningar: dict) -> Mesh:
    """The mesh with each bone pointing as ``riktningar`` says (a direction x,
    y, z per bone name; a bone not named follows its parent), standing on
    y = 0. A name without ``v_`` or ``h_`` in front sets both sides, mirrored."""
    wanted = directions(skelett, riktningar)
    rot, at = _bones(skelett, wanted)
    points = move(mesh.points, skelett, weights, rot, at)
    points[:, 1] -= points[:, 1].min()
    return Mesh(points, mesh.faces, mesh.group, list(mesh.names))


def directions(skelett: Skelett, riktningar: dict) -> dict:
    """The direction of each bone by its full name. A name without ``v_`` or
    ``h_`` in front sets both sides, mirrored."""
    wanted = {}
    for name, direction in riktningar.items():
        direction = np.array(direction, float)
        if name in skelett.names:
            wanted[name] = direction
        else:
            for letter, sign in SIDES:
                if f"{letter}_{name}" in skelett.names:
                    wanted.setdefault(f"{letter}_{name}", direction * [sign, 1.0, 1.0])
    unknown = [n for n in riktningar if n not in skelett.names and f"v_{n}" not in skelett.names]
    if unknown:
        raise ValueError(f"Okänt ben i ställningen: {', '.join(unknown)}")
    return wanted


def _bones(skelett: Skelett, wanted: dict) -> tuple[np.ndarray, np.ndarray]:
    """How each bone is turned, and where it starts, in the pose."""
    count = len(skelett.names)
    rot = np.zeros((count, 3, 3))
    at = np.zeros((count, 3))
    for b, name in enumerate(skelett.names):
        parent = skelett.parents[b]
        base = rot[parent] if parent >= 0 else np.eye(3)
        if parent >= 0:
            at[b] = at[parent] + base @ (skelett.starts[b] - skelett.starts[parent])
        else:
            at[b] = skelett.starts[b]
        rest = base @ (skelett.ends[b] - skelett.starts[b])
        rot[b] = _turn(rest, wanted[name]) @ base if name in wanted else base
    return rot, at


def bones(skelett: Skelett, riktningar: dict) -> tuple[np.ndarray, np.ndarray]:
    """``(B, 3, 3)`` turns and ``(B, 3)`` starts of the bones in a pose."""
    return _bones(skelett, directions(skelett, riktningar))


def move(points, skelett: Skelett, weights: np.ndarray, rot, at) -> np.ndarray:
    """Points that follow the bones by ``weights``, where the pose puts them."""
    out = np.zeros_like(points)
    for b in range(len(skelett.names)):
        share = weights[:, b]
        used = share > 1e-4
        moved = (points[used] - skelett.starts[b]) @ rot[b].T + at[b]
        out[used] += share[used, None] * moved
    return out


def place(
    mesh: Mesh, skelett: Skelett, plats=(0.0, 0.0), vand: float = 0.0, hojd: float = 0.0
) -> Mesh:
    """A posed figure moved to its place on the floor: the hips over
    ``plats`` (x, z), turned ``vand`` degrees (0 faces z, 90 faces x) and
    lifted ``hojd``."""
    points = mesh.points - [skelett.starts[0][0], 0.0, skelett.starts[0][2]]
    a = np.radians(vand)
    c, s = np.cos(a), np.sin(a)
    x, z = points[:, 0].copy(), points[:, 2].copy()
    points[:, 0] = x * c + z * s + plats[0]
    points[:, 2] = -x * s + z * c + plats[1]
    points[:, 1] += hojd
    return Mesh(points, mesh.faces, mesh.group, list(mesh.names))


def join(meshes: list[Mesh]) -> Mesh:
    """Several figures as one mesh, groups of the same name kept together."""
    names: list[str] = []
    points, faces, group = [], [], []
    count = 0
    for mesh in meshes:
        for name in mesh.names:
            if name not in names:
                names.append(name)
        to = np.array([names.index(name) for name in mesh.names])
        points.append(mesh.points)
        faces.append(mesh.faces + count)
        group.append(to[mesh.group])
        count += len(mesh.points)
    return Mesh(np.concatenate(points), np.concatenate(faces), np.concatenate(group), names)
