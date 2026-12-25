"""A triangle mesh read from an OBJ file."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import numpy as np


@dataclass
class Mesh:
    points: np.ndarray  # (N, 3) x right, y up, z towards the viewer of the front
    faces: np.ndarray  # (M, 3) indices of points
    group: np.ndarray = None  # (M,) index into names
    names: list[str] = field(default_factory=lambda: ["hud"])

    def __post_init__(self) -> None:
        self.points = np.asarray(self.points, dtype=np.float64).reshape(-1, 3)
        self.faces = np.asarray(self.faces, dtype=np.int64).reshape(-1, 3)
        if self.group is None:
            self.group = np.zeros(len(self.faces), dtype=np.int64)

    @cached_property
    def face_normals(self) -> np.ndarray:
        """Not normalised: the length is twice the area of the face."""
        a, b, c = (self.points[self.faces[:, i]] for i in range(3))
        return np.cross(b - a, c - a)

    @cached_property
    def normals(self) -> np.ndarray:
        """One unit normal per point, the faces around it weighted by area."""
        total = np.zeros_like(self.points)
        for i in range(3):
            np.add.at(total, self.faces[:, i], self.face_normals)
        length = np.linalg.norm(total, axis=1, keepdims=True)
        return total / np.where(length > 0, length, 1.0)

    @cached_property
    def edges(self) -> tuple[np.ndarray, np.ndarray]:
        """``(E, 2)`` points of each edge and ``(E, 2)`` its faces, -1 where
        there is none (an open edge)."""
        f = self.faces
        pairs = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        pairs.sort(axis=1)
        owner = np.tile(np.arange(len(f)), 3)
        edges, inverse = np.unique(pairs, axis=0, return_inverse=True)
        inverse = inverse.reshape(-1)
        sides = np.full((len(edges), 2), -1, dtype=np.int64)
        order = np.argsort(inverse, kind="stable")
        inv, own = inverse[order], owner[order]
        first = np.ones(len(inv), dtype=bool)
        first[1:] = inv[1:] != inv[:-1]
        sides[inv[first], 0] = own[first]
        second = np.zeros(len(inv), dtype=bool)
        second[1:] = (inv[1:] == inv[:-1]) & first[:-1]
        sides[inv[second], 1] = own[second]
        return edges, sides

    def part(self, *names: str) -> np.ndarray:
        """Mask of the faces in the named groups."""
        wanted = [i for i, n in enumerate(self.names) if n in names]
        return np.isin(self.group, wanted)

    @cached_property
    def centre(self) -> np.ndarray:
        return (self.points.min(0) + self.points.max(0)) / 2

    @cached_property
    def radius(self) -> float:
        return float(np.linalg.norm(self.points - self.centre, axis=1).max())


def load_obj(path: str | Path) -> Mesh:
    """Read points, faces and ``o``/``g`` groups; faces with more than three
    corners are split into triangles."""
    points: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    group: list[int] = []
    names: list[str] = []
    current = -1
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("v "):
            x, y, z = line.split()[1:4]
            points.append((float(x), float(y), float(z)))
        elif line.startswith("f "):
            if current < 0:
                names.append("hud")
                current = 0
            idx = [int(tok.split("/")[0]) for tok in line.split()[1:]]
            idx = [i - 1 if i > 0 else len(points) + i for i in idx]
            if len(idx) == 4:
                # split a quad along its shorter diagonal
                p = [points[i] for i in idx]
                d02 = sum((p[0][k] - p[2][k]) ** 2 for k in range(3))
                d13 = sum((p[1][k] - p[3][k]) ** 2 for k in range(3))
                if d13 < d02:
                    idx = idx[1:] + idx[:1]
            for k in range(1, len(idx) - 1):
                faces.append((idx[0], idx[k], idx[k + 1]))
                group.append(current)
        elif line.startswith(("o ", "g ")):
            name = line[2:].strip() or "hud"
            if name not in names:
                names.append(name)
            current = names.index(name)
    if not faces:
        raise ValueError(f"Inga ytor i {path}")
    return Mesh(np.array(points), np.array(faces), np.array(group), names or ["hud"])


def curvature(mesh: Mesh) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """How the normal changes over the surface at each point: two unit
    tangents ``u`` and ``v`` and the symmetric ``(N, 3)`` form ``e, f, g`` with
    change of normal along ``a u + b v`` = ``(e a + f b) u + (f a + g b) v``.
    Fitted to the edges around each point; positive where the surface bulges."""
    n = mesh.normals
    helper = np.where(np.abs(n[:, [0]]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]])
    u = np.cross(n, helper)
    u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-30)
    v = np.cross(n, u)
    edges, _ = mesh.edges
    i = np.concatenate([edges[:, 0], edges[:, 1]])
    j = np.concatenate([edges[:, 1], edges[:, 0]])
    d = mesh.points[j] - mesh.points[i]
    dn = n[j] - n[i]
    du, dv = np.einsum("ij,ij->i", d, u[i]), np.einsum("ij,ij->i", d, v[i])
    nu, nv = np.einsum("ij,ij->i", dn, u[i]), np.einsum("ij,ij->i", dn, v[i])
    zero = np.zeros_like(du)
    rows = np.stack([np.stack([du, dv, zero], 1), np.stack([zero, du, dv], 1)], 1)  # (E,2,3)
    rhs = np.stack([nu, nv], 1)
    ata = np.zeros((len(n), 3, 3))
    atb = np.zeros((len(n), 3))
    np.add.at(ata, i, np.einsum("eki,ekj->eij", rows, rows))
    np.add.at(atb, i, np.einsum("eki,ek->ei", rows, rhs))
    scale = np.trace(ata, axis1=1, axis2=2)[:, None, None]
    ata += np.eye(3) * (1e-9 * scale + 1e-30)
    form = np.linalg.solve(ata, atb[:, :, None])[:, :, 0]
    return u, v, form
