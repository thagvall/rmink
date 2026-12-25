"""Lines of a mesh as chains of points in space."""

from __future__ import annotations

import numpy as np

from .mesh import Mesh


def chain(a: np.ndarray, b: np.ndarray) -> list[np.ndarray]:
    """Chains of node numbers from segments ``a[i]``-``b[i]``; a closed chain
    ends on the node it starts on. A node where more than two segments meet
    ends the chains there."""
    links: dict[int, list[int]] = {}
    for i, (p, q) in enumerate(zip(a.tolist(), b.tolist(), strict=True)):
        links.setdefault(p, []).append(i)
        links.setdefault(q, []).append(i)
    ends = a.tolist(), b.tolist()
    used = np.zeros(len(a), dtype=bool)
    chains: list[np.ndarray] = []

    def walk(node: int, seg: int) -> list[int]:
        nodes = [node]
        while True:
            used[seg] = True
            node = ends[1][seg] if ends[0][seg] == node else ends[0][seg]
            nodes.append(node)
            around = links[node]
            if len(around) != 2:
                return nodes
            seg = around[0] if around[1] == seg else around[1]
            if used[seg]:
                return nodes

    for node, around in links.items():  # open chains first, from their ends
        if len(around) != 2:
            for seg in around:
                if not used[seg]:
                    chains.append(np.array(walk(node, seg)))
    for seg in range(len(a)):  # what is left is closed
        if not used[seg]:
            chains.append(np.array(walk(ends[0][seg], seg)))
    return chains


def contours(mesh: Mesh, towards_eye: np.ndarray, faces: np.ndarray | None = None):
    """Where the surface turns away from the eye: the zero of normal . view,
    interpolated inside each triangle. ``towards_eye`` is one direction per
    point, in the mesh's own frame. Returns chains of points in space."""
    g = np.einsum("ij,ij->i", mesh.normals, towards_eye)
    g = np.where(g == 0, 1e-12, g)
    f = mesh.faces if faces is None else mesh.faces[faces]
    s = g[f] > 0
    mixed = s.any(1) & ~s.all(1)
    f, s = f[mixed], s[mixed]
    # the corner alone on its side of the zero, then the other two in order
    lone = np.where(s.sum(1) == 1, s.argmax(1), (~s).argmax(1))
    rows = np.arange(len(f))
    i0, i1, i2 = f[rows, lone], f[rows, (lone + 1) % 3], f[rows, (lone + 2) % 3]
    n = len(mesh.points)
    key_a = np.minimum(i0, i1) * n + np.maximum(i0, i1)
    key_b = np.minimum(i0, i2) * n + np.maximum(i0, i2)
    keys, inverse = np.unique(np.concatenate([key_a, key_b]), return_inverse=True)
    lo, hi = keys // n, keys % n
    t = (g[lo] / (g[lo] - g[hi]))[:, None]
    crossing = mesh.points[lo] + t * (mesh.points[hi] - mesh.points[lo])
    return [crossing[c] for c in chain(inverse[: len(f)], inverse[len(f) :])]


def creases(mesh: Mesh, angle: float, faces: np.ndarray | None = None) -> list[np.ndarray]:
    """Edges where the two faces meet at more than ``angle`` degrees."""
    edges, sides = mesh.edges
    both = (sides >= 0).all(1)
    if faces is not None:
        both &= faces[sides[:, 0]] & faces[sides[:, 1]]
    unit = mesh.face_normals / np.maximum(
        np.linalg.norm(mesh.face_normals, axis=1, keepdims=True), 1e-30
    )
    cos = np.einsum("ij,ij->i", unit[sides[:, 0]], unit[sides[:, 1]])
    sharp = both & (cos < np.cos(np.radians(angle)))
    e = edges[sharp]
    return [mesh.points[c] for c in chain(e[:, 0], e[:, 1])]


def open_edges(mesh: Mesh, faces: np.ndarray | None = None) -> list[np.ndarray]:
    """Edges with a face on one side only, such as the cut of a neck."""
    edges, sides = mesh.edges
    alone = sides[:, 1] < 0
    if faces is not None:
        alone &= faces[sides[:, 0]]
    e = edges[alone]
    return [mesh.points[c] for c in chain(e[:, 0], e[:, 1])]


def sections(mesh: Mesh, normal: np.ndarray, levels: np.ndarray) -> list[np.ndarray]:
    """Cuts through the mesh by planes ``normal . p = level``."""
    normal = np.asarray(normal, dtype=float)
    height = mesh.points @ normal
    out: list[np.ndarray] = []
    n = len(mesh.points)
    for level in levels:
        g = height - level
        g = np.where(g == 0, 1e-12, g)
        s = g[mesh.faces] > 0
        mixed = s.any(1) & ~s.all(1)
        f, sm = mesh.faces[mixed], s[mixed]
        if not len(f):
            continue
        lone = np.where(sm.sum(1) == 1, sm.argmax(1), (~sm).argmax(1))
        rows = np.arange(len(f))
        i0, i1, i2 = f[rows, lone], f[rows, (lone + 1) % 3], f[rows, (lone + 2) % 3]
        key_a = np.minimum(i0, i1) * n + np.maximum(i0, i1)
        key_b = np.minimum(i0, i2) * n + np.maximum(i0, i2)
        keys, inverse = np.unique(np.concatenate([key_a, key_b]), return_inverse=True)
        lo, hi = keys // n, keys % n
        t = (g[lo] / (g[lo] - g[hi]))[:, None]
        crossing = mesh.points[lo] + t * (mesh.points[hi] - mesh.points[lo])
        out += [crossing[c] for c in chain(inverse[: len(f)], inverse[len(f) :])]
    return out


def _zero_chains(mesh: Mesh, g: np.ndarray, keep: np.ndarray) -> list[np.ndarray]:
    """Chains along the zero of ``g`` (one value per point) through the faces
    in ``keep``."""
    g = np.where(g == 0, 1e-12, g)
    s = g[mesh.faces] > 0
    mixed = s.any(1) & ~s.all(1) & keep
    f, s = mesh.faces[mixed], s[mixed]
    if not len(f):
        return []
    lone = np.where(s.sum(1) == 1, s.argmax(1), (~s).argmax(1))
    rows = np.arange(len(f))
    i0, i1, i2 = f[rows, lone], f[rows, (lone + 1) % 3], f[rows, (lone + 2) % 3]
    n = len(mesh.points)
    key_a = np.minimum(i0, i1) * n + np.maximum(i0, i1)
    key_b = np.minimum(i0, i2) * n + np.maximum(i0, i2)
    keys, inverse = np.unique(np.concatenate([key_a, key_b]), return_inverse=True)
    lo, hi = keys // n, keys % n
    t = (g[lo] / (g[lo] - g[hi]))[:, None]
    crossing = mesh.points[lo] + t * (mesh.points[hi] - mesh.points[lo])
    return [crossing[c] for c in chain(inverse[: len(f)], inverse[len(f) :])]


def suggestive(
    mesh: Mesh,
    towards_eye: np.ndarray,
    shape: tuple[np.ndarray, np.ndarray, np.ndarray],
    facing: float = 0.15,
    strength: float = 60.0,
    smooth: int = 3,
    faces: np.ndarray | None = None,
) -> list[np.ndarray]:
    """Where the surface almost turns away: the zero of the curvature along
    the line of sight, kept where that curvature grows towards the eye
    (DeCarlo and others 2003). ``facing`` drops what the eye meets nearly
    head on or nearly edge on; ``strength`` drops faint ones, as a share of
    1 / the model's radius squared."""
    u, v, form = shape
    eye = towards_eye / np.maximum(np.linalg.norm(towards_eye, axis=1, keepdims=True), 1e-30)
    cos = np.einsum("ij,ij->i", mesh.normals, eye)
    a, b = np.einsum("ij,ij->i", eye, u), np.einsum("ij,ij->i", eye, v)
    sin2 = np.maximum(a * a + b * b, 1e-12)
    radial = (form[:, 0] * a * a + 2 * form[:, 1] * a * b + form[:, 2] * b * b) / sin2
    edges, _ = mesh.edges
    for _ in range(smooth):  # even out the fit: each point with its neighbours
        total, count = radial.copy(), np.ones(len(radial))
        np.add.at(total, edges[:, 0], radial[edges[:, 1]])
        np.add.at(total, edges[:, 1], radial[edges[:, 0]])
        np.add.at(count, edges[:, 0], 1)
        np.add.at(count, edges[:, 1], 1)
        radial = total / count
    # the slope of the curvature along the line of sight, one per face
    f = mesh.faces
    p0, p1, p2 = (mesh.points[f[:, i]] for i in range(3))
    fn = mesh.face_normals
    area2 = np.maximum(np.einsum("ij,ij->i", fn, fn), 1e-30)[:, None]
    grad = (
        radial[f[:, 0], None] * np.cross(fn, p2 - p1)
        + radial[f[:, 1], None] * np.cross(fn, p0 - p2)
        + radial[f[:, 2], None] * np.cross(fn, p1 - p0)
    ) / area2
    w = eye[f].mean(1)
    w = w - np.einsum("ij,ij->i", w, fn)[:, None] * fn / area2
    w /= np.maximum(np.linalg.norm(w, axis=1, keepdims=True), 1e-30)
    slope = np.einsum("ij,ij->i", grad, w)
    c = cos[f].mean(1)
    keep = (slope > strength / mesh.radius**2) & (c > facing) & (c < 1 - facing / 3)
    if faces is not None:
        keep &= faces
    return _zero_chains(mesh, radial, keep)
