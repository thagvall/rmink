"""Flowers and plants built from a few simple parts: blades (petals and
leaves), tubes (stems), and turned shapes (pots, caps, discs). Every part is
a closed solid, so that its outline can be found the same way as a body's."""

from __future__ import annotations

import numpy as np

from .mesh import Mesh

Part = tuple[np.ndarray, np.ndarray]  # points and faces
UP = np.array([0.0, 1.0, 0.0])
GOLDEN = np.radians(137.5)  # the turn between one leaf and the next in a spiral


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _solid(points, faces) -> Part:
    """The part with its faces turned outwards."""
    points = np.asarray(points, float).reshape(-1, 3)
    faces = np.asarray(faces, np.int64).reshape(-1, 3)
    a, b, c = (points[faces[:, i]] - points.mean(0) for i in range(3))
    if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() < 0:
        faces = faces[:, ::-1]
    return points, faces


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def blade(length, width, p=1.0, q=0.7, bend=(0.0, 0.0), cup=0.0, thick=0.05, wave=0.0,
          n=14, m=6) -> Part:  # fmt: skip
    """A petal or a leaf: it grows along z from the origin, lies across x and
    has its upper side towards y. ``p`` moves the widest place (below 1
    towards the base, above 1 towards the tip), ``q`` makes the ends blunt
    (low) or pointed (high). ``bend`` curls it towards its upper side, the
    first number all along and the second mostly at the tip; ``cup`` lifts
    the edges, ``wave`` crinkles them. ``thick`` is a share of the width."""
    u = np.linspace(0.02, 0.995, n + 1)
    half = width / 2 * np.sin(np.pi * u**p) ** q
    fine = np.linspace(0, 1, 201)
    angle = bend[0] * fine + bend[1] * fine**3
    step = length / 200
    along = np.concatenate([[0], np.cumsum((np.cos(angle[1:]) + np.cos(angle[:-1])) / 2)]) * step
    lift = np.concatenate([[0], np.cumsum((np.sin(angle[1:]) + np.sin(angle[:-1])) / 2)]) * step
    z, y = np.interp(u, fine, along), np.interp(u, fine, lift)
    theta = bend[0] * u + bend[1] * u**3
    v = np.linspace(-1, 1, m + 1)
    x = half[:, None] * v[None, :]
    h = cup * half[:, None] * v[None, :] ** 2
    h = h + wave * half[:, None] * np.sin(3 * np.pi * v)[None, :] * u[:, None]
    taper = np.sin(np.pi * (u - u[0]) / (u[-1] - u[0])) ** 0.5
    t = thick * width * (1 - v**2)[None, :] * taper[:, None]
    ny, nz = np.cos(theta)[:, None], -np.sin(theta)[:, None]

    def side(off: np.ndarray) -> np.ndarray:
        return np.stack([x, y[:, None] + (h + off) * ny, z[:, None] + (h + off) * nz], -1)

    top = side(t / 2).reshape(-1, 3)
    under = side(-t / 2)
    index = np.arange((n + 1) * (m + 1)).reshape(n + 1, m + 1)
    below = index.copy()
    inner = np.zeros_like(index, dtype=bool)
    inner[1:-1, 1:-1] = True
    below[inner] = len(top) + np.arange(inner.sum())
    points = np.concatenate([top, under[inner]])
    faces = []
    for i in range(n):
        for j in range(m):
            a, b, c, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
            faces += [(index[a], index[b], index[d]), (index[b], index[c], index[d])]
            faces += [(below[a], below[d], below[b]), (below[b], below[d], below[c])]
    return np.asarray(points), np.asarray(faces, np.int64)


def tube(path, radius, sides=10, ribs=0, depth=0.0) -> Part:
    """A round rod along ``path``, as thick as ``radius`` (one number or one
    per point), with ``ribs`` ridges along it."""
    path = np.asarray(path, float)
    count = len(path)
    r = np.broadcast_to(np.asarray(radius, float), (count,))
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    ref = UP if abs(tang[0][1]) < 0.9 else np.array([1.0, 0, 0])
    a = _unit(np.cross(ref, tang[0]))
    phi = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    rings = []
    for k in range(count):
        a = _unit(a - tang[k] * (a @ tang[k]))
        b = np.cross(tang[k], a)
        rr = r[k] * (1 + depth * np.cos(ribs * phi))
        rings.append(path[k] + rr[:, None] * (np.cos(phi)[:, None] * a + np.sin(phi)[:, None] * b))
    points = np.concatenate([*rings, path[:1], path[-1:]])
    faces = []
    for k in range(count - 1):
        for s in range(sides):
            i0, i1 = k * sides + s, k * sides + (s + 1) % sides
            faces += [(i0, i1, i0 + sides), (i1, i1 + sides, i0 + sides)]
    last = (count - 1) * sides
    for s in range(sides):
        t = (s + 1) % sides
        faces += [(count * sides, t, s), (count * sides + 1, last + s, last + t)]
    return _solid(points, faces)


def _rounded(profile, pieces=40) -> np.ndarray:
    """The profile with its corners cut and its long runs divided, so that
    the turned shape has no sharp edge: an outline is found where a smooth
    surface turns away, and a sharp edge hides it."""
    line = np.asarray(profile, float)
    for _ in range(2):
        a, b = line[:-1], line[1:]
        cut = np.stack([0.8 * a + 0.2 * b, 0.2 * a + 0.8 * b], 1).reshape(-1, 2)
        line = np.concatenate([line[:1], cut, line[-1:]])
    lengths = np.linalg.norm(np.diff(line, axis=0), axis=1)
    longest = lengths.sum() / pieces
    out_ = [line[0]]
    for a, b, length in zip(line[:-1], line[1:], lengths, strict=True):
        steps = max(1, int(np.ceil(length / longest)))
        out_ += [a + (b - a) * k / steps for k in range(1, steps + 1)]
    return np.array(out_)


def lathe(profile, sides=24, ribs=0, depth=0.0) -> Part:
    """A shape turned about the y axis from ``profile``, radius and height
    from one end to the other; it should start and end on the axis."""
    profile = _rounded(profile)
    points: list = []
    rows = []
    phi = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for r, y in profile:
        if r <= 1e-9:
            rows.append([len(points)] * sides)
            points.append((0.0, y, 0.0))
        else:
            rr = r * (1 + depth * np.cos(ribs * phi))
            rows.append(list(range(len(points), len(points) + sides)))
            points += [(rr[s] * np.cos(phi[s]), y, rr[s] * np.sin(phi[s])) for s in range(sides)]
    faces = []
    for low, high in zip(rows, rows[1:], strict=False):
        for s in range(sides):
            t = (s + 1) % sides
            for tri in ((low[s], high[s], low[t]), (low[t], high[s], high[t])):
                if len(set(tri)) == 3:
                    faces.append(tri)
    return _solid(points, faces)


def put(part: Part, at, z, y=None) -> Part:
    """The part moved so that its origin is ``at``, its z points along ``z``
    and its y as near ``y`` as that allows."""
    zc = _unit(z)
    hint = UP if y is None else np.asarray(y, float)
    if np.linalg.norm(np.cross(hint, zc)) < 1e-6:
        hint = np.array([1.0, 0, 0])
    xc = _unit(np.cross(hint, zc))
    yc = np.cross(zc, xc)
    points = part[0] @ np.stack([xc, yc, zc]) + np.asarray(at, float)
    return points, part[1]


def stand(part: Part, at, axis) -> Part:
    """The part moved to ``at`` with its y along ``axis``."""
    axis = _unit(axis)
    side = np.cross(axis, [1.0, 0, 0])
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(axis, [0, 0, 1.0])
    return put(part, at, side, axis)


def merge(parts: list[Part]) -> Part:
    points, faces, count = [], [], 0
    for p, f in parts:
        points.append(p)
        faces.append(f + count)
        count += len(p)
    return np.concatenate(points), np.concatenate(faces)


def out(phi: float) -> np.ndarray:
    return np.array([np.sin(phi), 0.0, np.cos(phi)])


def ray(part: Part, phi: float, alpha: float, radius=0.0, height=0.0) -> Part:
    """The part pointing out from the y axis at the turn ``phi``, raised
    ``alpha`` degrees from flat, its upper side towards the axis."""
    a = np.radians(alpha)
    o = out(phi)
    return put(part, radius * o + height * UP, np.cos(a) * o + np.sin(a) * UP,
               np.cos(a) * UP - np.sin(a) * o)  # fmt: skip


def curve(start, end, bow=(0.0, 0.0, 0.0), count=12) -> np.ndarray:
    """Points from ``start`` to ``end``, pushed ``bow`` aside on the way."""
    start, end = np.asarray(start, float), np.asarray(end, float)
    t = np.linspace(0, 1, count)[:, None]
    mid = (start + end) / 2 + 2 * np.asarray(bow, float)
    return (1 - t) ** 2 * start + 2 * t * (1 - t) * mid + t**2 * end


def pot(size=1.0) -> Part:
    profile = [(0, 0), (0.05, 0), (0.068, 0.09), (0.072, 0.09), (0.072, 0.1), (0.062, 0.1),
               (0.06, 0.094), (0, 0.094)]  # fmt: skip
    return lathe([(r * size, y * size) for r, y in profile])


def tulpan(oppen=0.7) -> list[Part]:
    stem = curve((0, 0, 0), (0.01, 0.42, 0), (0.012, 0, 0))
    parts = [tube(stem, 0.006)]
    for phi, length in ((0.3, 0.36), (3.3, 0.31), (1.9, 0.22)):
        leaf = blade(length, 0.075, p=0.75, q=0.8, bend=(-0.1, -0.9), cup=0.3, thick=0.03)
        parts.append(ray(leaf, phi, 78, 0.006, 0.01))
    alpha, curl = _lerp(52, 26, oppen), _lerp(1.0, 0.8, oppen)
    for k in range(6):
        petal = blade(0.085, 0.058, p=1.15, q=0.6, bend=(curl, 0), cup=0.45, thick=0.05)
        petal = ray(petal, k * np.pi / 3, alpha + (4 if k % 2 else 0), 0.005 + 0.002 * (k % 2))
        parts.append((petal[0] + stem[-1], petal[1]))
    return parts


def prastkrage() -> list[Part]:
    rng = np.random.default_rng(3)
    stem = curve((0, 0, 0), (0.03, 0.45, 0.02), (0.02, 0, 0), 16)
    parts = [tube(stem, 0.004)]
    head = [lathe([(0, -0.004), (0.017, -0.004), (0.019, 0), (0.014, 0.007), (0, 0.01)])]
    for k in range(21):
        petal = blade(0.05, 0.013, p=1.1, q=0.45, bend=(-0.05, -0.25), cup=0.15, thick=0.08,
                      n=10, m=4)  # fmt: skip
        head.append(ray(petal, k * 2 * np.pi / 21, rng.normal(3, 4), 0.014))
    parts.append(stand(merge(head), stem[-1], (0, 1, 0.45)))
    for n, i in enumerate((2, 5, 8, 10)):
        leaf = blade(0.075, 0.022, p=0.9, q=0.8, bend=(0, -0.5), cup=0.2)
        leaf = ray(leaf, n * GOLDEN, 45, 0.003)
        parts.append((leaf[0] + stem[i], leaf[1]))
    return parts


def solros() -> list[Part]:
    rng = np.random.default_rng(5)
    stem = curve((0, 0, 0), (0, 0.95, 0.06), (0, 0, -0.02), 20)
    parts = [tube(stem, 0.013)]
    head = [lathe([(0, -0.02), (0.07, -0.02), (0.1, -0.005), (0.1, 0.008), (0.085, 0.016),
                   (0, 0.02)], 32)]  # fmt: skip
    for row in range(2):
        for k in range(21):
            petal = blade(0.11, 0.038, p=1.0, q=0.7, bend=(0.05, -0.3), cup=0.2, thick=0.06,
                          n=10, m=4)  # fmt: skip
            phi = (k + row / 2) * 2 * np.pi / 21
            head.append(ray(petal, phi, rng.normal(6 + 14 * row, 4), 0.088, 0.004 * row))
    for k in range(13):
        sepal = blade(0.055, 0.03, q=0.9, thick=0.08, n=8, m=4)
        head.append(ray(sepal, k * 2 * np.pi / 13, -35, 0.07, -0.018))
    parts.append(stand(merge(head), stem[-1], (0, 0.45, 1)))
    for n, i in enumerate((4, 7, 10, 13, 15)):
        phi = n * GOLDEN + 0.6
        end = stem[i] + 0.1 * (np.cos(0.6) * out(phi) + np.sin(0.6) * UP)
        parts.append(tube(curve(stem[i], end, count=5), 0.004, 8))
        leaf = blade(0.24 - 0.02 * n, 0.2 - 0.02 * n, p=0.6, q=0.75, bend=(-0.3, -0.5), cup=0.1,
                     thick=0.02)  # fmt: skip
        leaf = ray(leaf, phi, 12)
        parts.append((leaf[0] + end, leaf[1]))
    return parts


def lilja() -> list[Part]:
    stem = curve((0, 0, 0), (0, 0.6, 0.03), (0.01, 0, 0), 20)
    parts = [tube(stem, 0.007)]
    for n, i in enumerate(range(2, 16)):
        leaf = blade(0.12, 0.017, p=0.9, q=0.9, bend=(0, -0.6), cup=0.25, n=10, m=4)
        leaf = ray(leaf, n * GOLDEN, 42, 0.005)
        parts.append((leaf[0] + stem[i], leaf[1]))
    head = []
    for k in range(6):
        tepal = blade(0.13, 0.042, p=1.0, q=0.9, bend=(0.5, -2.6), cup=0.25, thick=0.05, n=18)
        head.append(ray(tepal, k * np.pi / 3, 62 - 6 * (k % 2), 0.006))
    for k in range(6):
        phi = (k + 0.5) * np.pi / 3
        tip = 0.085 * (np.cos(1.25) * out(phi) + np.sin(1.25) * UP)
        head.append(tube(curve((0, 0, 0), tip, count=5), 0.0013, 6))
        head.append(put(lathe([(0, -0.008), (0.003, -0.004), (0.003, 0.004), (0, 0.008)], 8),
                        tip, UP, out(phi)))  # fmt: skip
    head.append(tube(curve((0, 0, 0), (0, 0.1, 0), count=5), 0.002, 6))
    head.append(lathe([(0, 0.097), (0.005, 0.1), (0.005, 0.104), (0, 0.107)], 10))
    parts.append(stand(merge(head), stem[-1], (0, 0.5, 1)))
    return parts


def vallmo() -> list[Part]:
    stem = curve((0, 0, 0), (0.02, 0.5, 0), (0.015, 0, 0.01), 16)
    parts = [tube(stem, 0.004, 8)]
    head = [lathe([(0, 0), (0.008, 0.002), (0.012, 0.012), (0.011, 0.022), (0.014, 0.026),
                   (0.012, 0.029), (0, 0.03)], 16)]  # fmt: skip
    for k in range(4):
        petal = blade(0.08, 0.105, p=1.25, q=0.45, bend=(0.9, -0.5), cup=0.3, wave=0.08,
                      thick=0.03, n=14, m=8)  # fmt: skip
        head.append(ray(petal, k * np.pi / 2, 22 + 12 * (k % 2), 0.006, 0.003 * (k % 2)))
    parts.append(stand(merge(head), stem[-1], (0, 1, 0.3)))
    side = curve(stem[6], (-0.11, 0.33, 0.02), (-0.03, 0.08, 0), 12)
    parts.append(tube(side, 0.003, 8))
    bud = lathe([(0, -0.02), (0.01, -0.014), (0.013, 0), (0.01, 0.014), (0, 0.02)], 14)
    parts.append(stand(bud, side[-1] + [0, -0.018, 0], (-0.2, -1, 0)))
    for n in range(3):
        leaf = blade(0.15, 0.05, p=0.8, q=0.9, bend=(0, -0.7), cup=0.1, wave=0.15, m=8)
        parts.append(ray(leaf, n * 2.2 + 0.4, 55, 0.004, 0.01))
    return parts


def ros(oppen=0.8) -> list[Part]:
    stem = curve((0, 0, 0), (0, 0.5, 0), (0.01, 0, 0.01), 16)
    parts = [tube(stem, 0.006)]
    count = round(_lerp(9, 26, oppen))
    head = [lathe([(0, -0.022), (0.008, -0.019), (0.012, -0.007), (0.008, 0.002), (0, 0.004)], 14)]
    for i in range(count):
        f = i / (count - 1)
        size = _lerp(0.03, 0.062, f)
        petal = blade(size, size * 1.05, p=1.3, q=0.5, cup=_lerp(0.5, 0.3, f), thick=0.04,
                      bend=(_lerp(0.5, 0.15, f), _lerp(0, -0.9 * oppen, f)), n=10)  # fmt: skip
        alpha = _lerp(88, _lerp(62, 18, oppen), f**1.3)
        head.append(ray(petal, i * GOLDEN, alpha, _lerp(0.001, 0.012, f), _lerp(0.012, 0, f)))
    for k in range(5):
        sepal = blade(0.04, 0.012, q=1.0, thick=0.08, bend=(0, -0.5), n=8, m=4)
        head.append(ray(sepal, k * 2 * np.pi / 5, _lerp(55, -40, oppen), 0.008, -0.005))
    parts.append(stand(merge(head), stem[-1], (0, 1, 0.2)))
    for n, i in enumerate((5, 9)):
        phi = n * 2.6 + 0.5
        end = stem[i] + 0.08 * (np.cos(0.7) * out(phi) + np.sin(0.7) * UP)
        parts.append(tube(curve(stem[i], end, count=5), 0.0025, 6))
        for turn, back in ((0, 0), (1.0, 0.035), (-1.0, 0.035)):
            leaf = blade(0.065, 0.038, p=0.8, q=0.8, bend=(0, -0.3), cup=0.15, n=10)
            leaf = ray(leaf, phi + turn, 20)
            at = end - back * (np.cos(0.7) * out(phi) + np.sin(0.7) * UP)
            parts.append((leaf[0] + at, leaf[1]))
    return parts


def nackros() -> list[Part]:
    parts = []
    for phi in (0.4, 2.6, 4.5):
        pad = blade(0.22, 0.22, p=0.85, q=0.3, cup=0.02, thick=0.02, n=14, m=10)
        parts.append(ray(pad, phi, 0, 0.035))
    rings = ((8, 0.09, 12), (8, 0.078, 32), (8, 0.062, 52), (6, 0.046, 70))
    for n, (count, length, alpha) in enumerate(rings):
        for k in range(count):
            petal = blade(length, length * 0.36, q=0.9, bend=(0.25, 0), cup=0.35, thick=0.06,
                          n=10, m=4)  # fmt: skip
            phi = (k + n / 2) * 2 * np.pi / count
            parts.append(ray(petal, phi, alpha, 0.012 - 0.002 * n, 0.008))
    parts.append(lathe([(0, 0.004), (0.012, 0.006), (0.012, 0.014), (0, 0.02)], 14))
    return parts


def _frond(length: float) -> Part:
    """One fern leaf, growing along z with its upper side towards y."""
    u = np.linspace(0, 1, 60)
    angle = -0.3 * u - 1.3 * u**3
    step = length / 59
    z = np.concatenate([[0], np.cumsum(np.cos(angle[1:]))]) * step
    y = np.concatenate([[0], np.cumsum(np.sin(angle[1:]))]) * step
    line = np.stack([np.zeros_like(u), y, z], 1)
    parts = [tube(line[::4], np.linspace(0.004, 0.0012, len(line[::4])), 6)]
    for i in np.linspace(8, 57, 18).astype(int):
        tang = np.array([0, np.sin(angle[i]), np.cos(angle[i])])
        normal = np.array([0, np.cos(angle[i]), -np.sin(angle[i])])
        size = length * 0.24 * np.sin(np.pi * u[i] ** 0.7) ** 0.8 + 0.004
        for side in (1.0, -1.0):
            leaf = blade(size, size * 0.32, p=0.8, q=0.9, bend=(0, -0.3), cup=0.1, thick=0.08,
                         n=6, m=2)  # fmt: skip
            parts.append(put(leaf, line[i], side * 0.94 * np.array([1.0, 0, 0]) + 0.34 * tang,
                             normal))  # fmt: skip
    return merge(parts)


def ormbunke() -> list[Part]:
    rng = np.random.default_rng(7)
    parts = []
    for k in range(6):
        frond = _frond(0.5 * rng.uniform(0.8, 1.0))
        parts.append(ray(frond, k * np.pi / 3 + rng.normal(0, 0.15), rng.uniform(62, 76), 0.01))
    return parts


def suckulent() -> list[Part]:
    parts = [pot()]
    count = 34
    for i in range(count):
        f = i / (count - 1)
        size = _lerp(0.02, 0.075, f)
        leaf = blade(size, size * 0.5, p=1.2, q=0.6, bend=(0.25, 0), cup=0.25, thick=0.3,
                     n=8, m=4)  # fmt: skip
        parts.append(ray(leaf, i * GOLDEN, _lerp(85, 12, f**0.8), _lerp(0.001, 0.012, f),
                         0.1 + _lerp(0.02, 0, f)))  # fmt: skip
    return parts


def kaktus() -> list[Part]:
    dome = [(0.1 * np.cos(a), 0.8 + 0.15 * np.sin(a)) for a in np.linspace(0, np.pi / 2, 7)]
    parts = [lathe([(0, 0), (0.09, 0), (0.1, 0.05), *dome[:-1], (0, 0.95)], 48, 12, 0.1)]
    for sign, base, rise in ((1.0, 0.38, 0.32), (-1.0, 0.5, 0.22)):
        elbow = [(sign * (0.05 + 0.17 * np.sin(a)), base + 0.1 * (1 - np.cos(a)), 0)
                 for a in np.linspace(0, np.pi / 2, 7)]  # fmt: skip
        up = [(sign * 0.22, base + 0.1 + h, 0) for h in np.linspace(0.04, rise, 6)]
        radius = np.full(len(elbow) + len(up), 0.055)
        radius[-3:] = (0.05, 0.036, 0.012)
        parts.append(tube(elbow + up, radius, 36, 9, 0.1))
    return parts


def krukvaxt() -> list[Part]:
    parts = [pot(1.6)]
    for i in range(8):
        f = i / 7
        phi, lean = i * GOLDEN, np.radians(_lerp(82, 38, f))
        reach = _lerp(0.2, 0.3, f)
        start = np.array([0, 0.15, 0]) + 0.012 * out(phi)
        end = start + reach * (np.cos(lean) * out(phi) + np.sin(lean) * UP)
        stalk = curve(start, end, 0.03 * UP - 0.02 * out(phi), 8)
        parts.append(tube(stalk, 0.004, 8))
        leaf = blade(0.2, 0.1, p=0.65, q=0.85, bend=(-0.3, -0.9), cup=0.15, thick=0.03)
        heading = _unit(stalk[-1] - stalk[-2])
        parts.append(put(leaf, stalk[-1], heading, UP))
    return parts


def gran() -> list[Part]:
    profile = [(0, 0.1)]
    tiers = 7
    for k in range(tiers):
        outer = 0.32 * (1 - k / (tiers + 0.5))
        y = 0.1 + 0.125 * k
        profile += [(outer, y), (0.32 * (1 - (k + 1) / (tiers + 0.5)) * 0.55, y + 0.17)]
    profile.append((0, 1.08))
    return [lathe([(0, 0), (0.035, 0), (0.03, 0.14), (0, 0.14)], 12),
            lathe(profile, 54, 9, 0.12)]  # fmt: skip


def trad() -> list[Part]:
    rng = np.random.default_rng(11)
    parts = []

    def branch(start, heading, length, radius, depth) -> None:
        end = start + heading * length
        side = _unit(np.cross(heading, rng.normal(size=3)))
        path = curve(start, end, side * length * 0.06, 6)
        parts.append(tube(path, np.linspace(radius, radius * 0.7, 6), 8))
        if depth == 0:
            return
        turn = rng.uniform(0, 2 * np.pi)
        for n in range(3 if depth >= 3 and rng.random() < 0.5 else 2):
            lean = np.radians(rng.uniform(24, 42))
            across = _unit(np.cross(heading, [1.0, 0.3, 0.2]))
            other = np.cross(heading, across)
            way = turn + n * (2 * np.pi / 2.6)
            new = _unit(np.cos(lean) * heading
                        + np.sin(lean) * (np.cos(way) * across + np.sin(way) * other)
                        + 0.12 * UP)  # fmt: skip
            branch(end, new, length * 0.72, radius * 0.66, depth - 1)

    branch(np.zeros(3), UP, 0.42, 0.045, 5)
    return parts


def flugsvamp() -> list[Part]:
    rng = np.random.default_rng(13)
    cap = [(0.13 * np.sin(a), 0.2 + 0.13 * np.cos(a)) for a in np.linspace(np.pi / 2, 0, 10)]
    parts = [
        lathe([(0, 0), (0.035, 0), (0.04, 0.02), (0.025, 0.06), (0.02, 0.2), (0, 0.2)], 20),
        lathe([(0, 0.15), (0.04, 0.135), (0.042, 0.14), (0, 0.165)], 20),
        lathe([(0, 0.2), (0.115, 0.193), *cap], 36),
    ]
    for k in range(16):
        a, phi = rng.uniform(0.25, 1.3), k * GOLDEN
        normal = np.array([np.sin(a) * np.cos(phi), np.cos(a), np.sin(a) * np.sin(phi)])
        size = rng.uniform(0.008, 0.014)
        dot = lathe([(0, -0.004), (size, 0), (size * 0.7, 0.004), (0, 0.006)], 10)
        parts.append(stand(dot, np.array([0, 0.2, 0]) + 0.13 * normal, normal))
    return parts


PLANTS = {
    "tulpan": tulpan, "prastkrage": prastkrage, "solros": solros, "lilja": lilja,
    "vallmo": vallmo, "ros": ros, "nackros": nackros, "ormbunke": ormbunke,
    "suckulent": suckulent, "kaktus": kaktus, "krukvaxt": krukvaxt, "gran": gran,
    "trad": trad, "flugsvamp": flugsvamp,
}  # fmt: skip


def build(name: str, **matt) -> Mesh:
    """The plant ``name`` as one mesh; ``matt`` are its own measures, such
    as how far a flower has opened."""
    if name not in PLANTS:
        raise ValueError(f"Okänd växt: {name}")
    points, faces = merge(PLANTS[name](**matt))
    return Mesh(points, faces)
