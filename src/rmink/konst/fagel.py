"""Birds built from simple parts: a body drawn out along a spine from the
tail to the tip of the beak, feathers and wings as blades, legs as rods.
The head is towards z, x is the bird's left and y is up."""

from __future__ import annotations

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from .mesh import Mesh
from .vaxt import UP, Part, _solid, _unit, blade, lathe, merge, put, stand, tube

X = np.array([1.0, 0.0, 0.0])


def loft(path, across, sides=18) -> Part:
    """A skin along ``path``, which lies in the plane of y and z, with an
    oval section: ``across`` is half the width and half the height at each
    point."""
    path = np.asarray(path, float)
    across = np.asarray(across, float)
    tang = np.gradient(path, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    phi = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    rings = []
    for k in range(len(path)):
        b = np.cross(tang[k], X)
        ring = across[k, 0] * np.cos(phi)[:, None] * X + across[k, 1] * np.sin(phi)[:, None] * b
        rings.append(path[k] + ring)
    count = len(path)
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


def kropp(stations, count=44) -> Part:
    """The body from the root of the tail to the tip of the beak, through
    ``stations``: z, y, half the width and half the height."""
    s = np.asarray(stations, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s[:, :2], axis=0), axis=1))])
    t /= t[-1]
    tt = np.linspace(0, 1, count)
    zy = CubicSpline(t, s[:, :2])(tt)
    across = np.maximum(PchipInterpolator(t, s[:, 2:])(tt), 1e-4)
    return loft(np.stack([np.zeros(count), zy[:, 1], zy[:, 0]], 1), across)


def spegla(part: Part) -> Part:
    """The same part on the bird's other side."""
    return part[0] * [-1.0, 1.0, 1.0], part[1][:, ::-1]


def par(part: Part) -> list[Part]:
    return [part, spegla(part)]


def ogon(z, y, x, size) -> list[Part]:
    ring = [(size * np.sin(a), -size * np.cos(a)) for a in np.linspace(0, np.pi, 7)]
    ball = lathe([(0, -size), *ring[1:-1], (0, size)], 12)
    return par(stand(ball, (x, y, z), UP))


def vikt(x, y, z, length, width, pitch=20.0) -> list[Part]:
    """A wing folded along the side, from the shoulder backwards, ``pitch``
    degrees below level."""
    a = np.radians(pitch)
    wing = blade(length, width, p=0.6, q=0.75, cup=-0.25, thick=0.12)
    return par(put(wing, (x, y, z), (-0.06, -np.sin(a), -np.cos(a)), (1.0, 0.3, 0.0)))


def slagen(
    x, y, z, span, chord, lyft=5.0, svep=10.0, fingrar=0, bend=(-0.05, -0.2), p=0.6, q=0.9
) -> list[Part]:
    """A spread wing from the shoulder: raised ``lyft`` degrees, swept back
    ``svep`` degrees, with ``fingrar`` separate feathers at its tip."""
    d, s = np.radians(lyft), np.radians(svep)
    way = np.array([np.cos(d) * np.cos(s), np.sin(d), -np.cos(d) * np.sin(s)])
    reach = span * (0.72 if fingrar else 1.0)
    parts = [
        put(
            blade(reach, chord, p=p, q=q, bend=bend, cup=-0.1, thick=0.05, n=18), (x, y, z), way, UP
        )
    ]
    forward = -_unit(np.cross(UP, way))
    for n in range(fingrar):
        a = np.radians(-22 + 50 * n / max(1, fingrar - 1))
        feather = blade(span * 0.5, chord * 0.22, q=0.5, bend=(0.1, 0.1), thick=0.08, n=10, m=4)
        at = np.array([x, y, z]) + way * span * 0.5 + forward * chord * 0.55 * np.sin(a)
        parts.append(put(feather, at, np.cos(a) * way + np.sin(a) * forward, UP))
    return [side for part in parts for side in par(part)]


def stjart(y, z, length, width, n=5, spread=30.0, pitch=10.0, klyka=0.0) -> list[Part]:
    """A tail of ``n`` feathers fanned ``spread`` degrees, pointing back and
    ``pitch`` degrees down. ``klyka`` above 0 makes the outer ones longer (a
    fork), below 0 the middle ones."""
    parts = []
    p = np.radians(pitch)
    for i in range(n):
        f = 0.0 if n == 1 else 2 * i / (n - 1) - 1
        a = np.radians(spread / 2) * f
        way = (np.sin(a) * np.cos(p), -np.sin(p), -np.cos(a) * np.cos(p))
        feather = blade(
            length * (1 + klyka * (abs(f) - 0.5)), width, p=1.1, q=0.5, thick=0.06, n=10, m=4
        )
        parts.append(put(feather, (0, y - 0.02 * width * abs(f), z), way, UP))
    return parts


def ben(x, y, z, fot_z, ta, r, led=None, tar=True, mark=0.0) -> list[Part]:
    """One leg from the hip (x, y, z) to the ground at ``fot_z``, through
    the joint ``led`` (y, z) if it has one, with three toes forward and one
    back. ``mark`` is how high the ground, or the perch, is."""
    foot = np.array([x, mark + r, fot_z])
    path = [(x, y, z), *([(x, led[0], led[1])] if led else []), foot]
    parts = [
        tube(
            np.linspace(path[0], path[1], 4)
            if len(path) == 2
            else np.concatenate(
                [np.linspace(path[0], path[1], 4)[:-1], np.linspace(path[1], path[2], 4)]
            ),
            r,
            8,
        )
    ]
    if tar:
        for a in (-0.6, 0.0, 0.6, np.pi):
            reach = ta * (0.6 if a == np.pi else 1.0)
            tip = foot + reach * np.array([np.sin(a), 0, np.cos(a)]) - [0, r * 0.4, 0]
            parts.append(tube(np.linspace(foot, tip, 4), np.linspace(r * 0.8, r * 0.35, 4), 6))
    return parts


def benpar(x, y, z, fot_z, ta, r, led=None, mark=0.0) -> list[Part]:
    return ben(x, y, z, fot_z, ta, r, led, mark=mark) + ben(-x, y, z, fot_z, ta, r, led, mark=mark)


def gren(y, z, r, half=0.3) -> Part:
    """A branch to sit on, across the bird."""
    return tube(np.linspace((-half, y - r, z), (half, y - r, z), 6), r, 12)


def skala(stations, k) -> list:
    return [tuple(v * k for v in s) for s in stations]


SMA = [
    (-0.055, 0.050, 0.002, 0.002),
    (-0.035, 0.055, 0.014, 0.012),
    (0.0, 0.070, 0.026, 0.025),
    (0.025, 0.088, 0.024, 0.023),
    (0.038, 0.105, 0.016, 0.016),
    (0.047, 0.120, 0.017, 0.017),
    (0.060, 0.124, 0.010, 0.010),
    (0.068, 0.123, 0.004, 0.0035),
    (0.080, 0.121, 0.0005, 0.0005),
]


def smafagel() -> list[Part]:
    return [
        kropp(SMA),
        *ogon(0.058, 0.127, 0.0125, 0.003),
        *vikt(0.024, 0.085, 0.014, 0.075, 0.034, 28),
        *stjart(0.053, -0.045, 0.06, 0.012, 5, 22, 18),
        *benpar(0.011, 0.052, 0.0, 0.006, 0.016, 0.0018),
    ]


def skata() -> list[Part]:
    k = 2.3
    return [
        kropp(skala(SMA, k)),
        *ogon(0.058 * k, 0.127 * k, 0.0125 * k, 0.003 * k),
        *vikt(0.024 * k, 0.085 * k, 0.014 * k, 0.075 * k, 0.034 * k, 26),
        *stjart(0.053 * k, -0.045 * k, 0.25, 0.03, 7, 18, 16, -0.9),
        *benpar(0.011 * k, 0.052 * k, 0.0, 0.012, 0.04, 0.004),
    ]


def svala() -> list[Part]:
    body = [
        (-0.06, 0, 0.002, 0.002),
        (-0.04, 0, 0.012, 0.01),
        (0.0, 0, 0.02, 0.018),
        (0.035, 0.002, 0.018, 0.017),
        (0.052, 0.004, 0.014, 0.014),
        (0.063, 0.004, 0.008, 0.008),
        (0.074, 0.002, 0.0005, 0.0005),
    ]
    return [
        kropp(body),
        *ogon(0.056, 0.011, 0.011, 0.0025),
        *slagen(0.012, 0.004, 0.022, 0.15, 0.036, 6, 28, 0, (0.15, -0.4), 0.5, 1.1),
        *stjart(0.0, -0.05, 0.075, 0.011, 6, 42, 0, 0.9),
    ]


def kolibri() -> list[Part]:
    body = [
        (-0.03, -0.03, 0.001, 0.001),
        (-0.02, -0.02, 0.008, 0.007),
        (0.0, 0.0, 0.013, 0.012),
        (0.012, 0.014, 0.011, 0.011),
        (0.02, 0.026, 0.009, 0.009),
        (0.028, 0.03, 0.006, 0.006),
        (0.036, 0.031, 0.0016, 0.0016),
        (0.07, 0.033, 0.0004, 0.0004),
    ]
    return [
        kropp(body, 56),
        *ogon(0.024, 0.032, 0.007, 0.002),
        *slagen(0.008, 0.012, 0.008, 0.062, 0.022, 48, 30, 0, (0.0, 0.2), 0.6, 1.0),
        *stjart(-0.022, -0.022, 0.035, 0.01, 5, 55, 50),
    ]


def anka() -> list[Part]:
    body = [
        (-0.2, 0.06, 0.004, 0.004),
        (-0.17, 0.05, 0.03, 0.016),
        (-0.08, 0.03, 0.085, 0.06),
        (0.04, 0.03, 0.09, 0.065),
        (0.1, 0.055, 0.06, 0.055),
        (0.118, 0.12, 0.03, 0.03),
        (0.122, 0.17, 0.028, 0.028),
        (0.14, 0.2, 0.036, 0.035),
        (0.175, 0.195, 0.02, 0.014),
        (0.215, 0.19, 0.018, 0.006),
        (0.238, 0.188, 0.008, 0.003),
    ]
    return [
        kropp(body, 60),
        *ogon(0.152, 0.212, 0.03, 0.005),
        *vikt(0.082, 0.065, 0.03, 0.2, 0.09, -4),
        *stjart(0.055, -0.17, 0.06, 0.03, 5, 45, -22),
    ]


def svan() -> list[Part]:
    body = [
        (-0.42, 0.14, 0.008, 0.008),
        (-0.34, 0.1, 0.08, 0.04),
        (-0.15, 0.06, 0.2, 0.14),
        (0.08, 0.06, 0.2, 0.15),
        (0.22, 0.1, 0.12, 0.12),
        (0.29, 0.22, 0.045, 0.045),
        (0.27, 0.38, 0.034, 0.034),
        (0.23, 0.52, 0.03, 0.03),
        (0.26, 0.63, 0.032, 0.032),
        (0.31, 0.65, 0.04, 0.038),
        (0.36, 0.62, 0.024, 0.02),
        (0.41, 0.585, 0.016, 0.01),
        (0.435, 0.57, 0.006, 0.004),
    ]
    return [
        kropp(body, 80),
        *ogon(0.325, 0.662, 0.034, 0.006),
        *vikt(0.17, 0.17, 0.1, 0.48, 0.24, -12),
        *stjart(0.12, -0.36, 0.1, 0.05, 5, 40, -25),
    ]


def hager() -> list[Part]:
    body = [
        (-0.25, 0.62, 0.008, 0.008),
        (-0.18, 0.62, 0.07, 0.06),
        (0.0, 0.66, 0.11, 0.1),
        (0.12, 0.72, 0.08, 0.08),
        (0.17, 0.82, 0.03, 0.03),
        (0.13, 0.95, 0.025, 0.025),
        (0.12, 1.06, 0.024, 0.024),
        (0.17, 1.14, 0.028, 0.028),
        (0.21, 1.15, 0.032, 0.03),
        (0.27, 1.14, 0.014, 0.014),
        (0.42, 1.12, 0.0015, 0.0015),
    ]
    return [
        kropp(body, 80),
        *ogon(0.215, 1.162, 0.027, 0.006),
        *vikt(0.1, 0.71, 0.03, 0.38, 0.15, 14),
        *stjart(0.62, -0.2, 0.12, 0.035, 5, 22, 22),
        *benpar(0.045, 0.6, -0.02, -0.02, 0.09, 0.008, (0.3, -0.075)),
    ]


def flamingo() -> list[Part]:
    body = [
        (-0.2, 0.72, 0.008, 0.008),
        (-0.14, 0.74, 0.06, 0.055),
        (0.0, 0.78, 0.1, 0.09),
        (0.1, 0.82, 0.07, 0.07),
        (0.16, 0.92, 0.025, 0.025),
        (0.2, 1.08, 0.02, 0.02),
        (0.14, 1.22, 0.02, 0.02),
        (0.12, 1.34, 0.022, 0.022),
        (0.17, 1.4, 0.03, 0.03),
        (0.21, 1.38, 0.02, 0.022),
        (0.25, 1.33, 0.016, 0.02),
        (0.262, 1.28, 0.004, 0.006),
    ]
    folded = tube(
        [
            (-0.035, 0.72, 0.0),
            (-0.035, 0.6, 0.07),
            (-0.035, 0.52, 0.12),
            (-0.035, 0.57, 0.03),
            (-0.035, 0.63, -0.07),
        ],
        0.007,
        8,
    )
    return [
        kropp(body, 90),
        *ogon(0.172, 1.415, 0.026, 0.005),
        *vikt(0.09, 0.8, 0.03, 0.3, 0.13, 8),
        *stjart(0.73, -0.16, 0.08, 0.03, 5, 22, 25),
        *ben(0.035, 0.72, 0.0, 0.0, 0.065, 0.007, (0.36, -0.01)),
        folded,
    ]


def mas() -> list[Part]:
    body = [
        (-0.2, 0, 0.006, 0.006),
        (-0.12, 0, 0.05, 0.045),
        (0.0, 0, 0.075, 0.07),
        (0.12, 0.01, 0.06, 0.058),
        (0.19, 0.02, 0.04, 0.04),
        (0.24, 0.025, 0.04, 0.04),
        (0.28, 0.02, 0.016, 0.018),
        (0.335, 0.01, 0.003, 0.004),
    ]
    return [
        kropp(body),
        *ogon(0.25, 0.042, 0.033, 0.006),
        *slagen(0.06, 0.02, 0.06, 0.56, 0.16, 10, 12, 0, (0.55, -1.1), 0.5, 1.0),
        *stjart(0.0, -0.17, 0.14, 0.04, 7, 50, 0),
    ]


def pingvin() -> list[Part]:
    body = [
        (0.0, 0.03, 0.01, 0.01),
        (-0.005, 0.06, 0.07, 0.065),
        (0.0, 0.18, 0.105, 0.095),
        (0.005, 0.36, 0.095, 0.088),
        (0.012, 0.47, 0.062, 0.06),
        (0.02, 0.55, 0.056, 0.056),
        (0.07, 0.565, 0.02, 0.016),
        (0.125, 0.555, 0.002, 0.002),
    ]
    return [
        kropp(body, 50),
        *ogon(0.042, 0.572, 0.047, 0.007),
        *vikt(0.097, 0.38, 0.0, 0.23, 0.07, 78),
        *stjart(0.07, -0.07, 0.07, 0.03, 3, 30, 55),
        *benpar(0.045, 0.06, 0.01, 0.03, 0.055, 0.012),
    ]


ORN = [
    (0.26, 0.03, 0.06, 0.06),
    (0.33, 0.04, 0.055, 0.055),
    (0.38, 0.035, 0.03, 0.035),
    (0.42, 0.02, 0.018, 0.02),
    (0.44, -0.005, 0.004, 0.006),
]


def orn_flyger() -> list[Part]:
    body = [
        (-0.28, 0, 0.01, 0.01),
        (-0.2, 0, 0.06, 0.05),
        (0.0, 0, 0.11, 0.1),
        (0.15, 0.01, 0.1, 0.09),
        *ORN,
    ]
    return [
        kropp(body, 60),
        *ogon(0.352, 0.062, 0.045, 0.008),
        *slagen(0.09, 0.03, 0.08, 0.9, 0.36, 8, 4, 6, (-0.05, -0.2), 0.75, 0.35),
        *stjart(0.0, -0.24, 0.32, 0.07, 9, 70, 0),
    ]


def orn_sitter() -> list[Part]:
    body = [
        (-0.1, 0.12, 0.01, 0.01),
        (-0.07, 0.2, 0.07, 0.06),
        (0.0, 0.35, 0.12, 0.11),
        (0.04, 0.5, 0.11, 0.1),
        (0.06, 0.62, 0.065, 0.065),
        (0.08, 0.7, 0.058, 0.058),
        (0.13, 0.7, 0.03, 0.035),
        (0.17, 0.685, 0.018, 0.02),
        (0.185, 0.655, 0.004, 0.006),
    ]
    return [
        kropp(body, 60),
        *ogon(0.1, 0.722, 0.047, 0.008),
        *vikt(0.112, 0.52, 0.02, 0.45, 0.16, 76),
        *stjart(0.17, -0.09, 0.28, 0.07, 7, 25, 72),
        *benpar(0.06, 0.22, 0.02, 0.03, 0.07, 0.014, mark=0.1),
        gren(0.1, 0.03, 0.022),
    ]


def uggla() -> list[Part]:
    body = [
        (-0.06, 0.1, 0.01, 0.01),
        (-0.04, 0.16, 0.07, 0.06),
        (0.0, 0.3, 0.12, 0.11),
        (0.01, 0.42, 0.11, 0.1),
        (0.02, 0.52, 0.1, 0.095),
        (0.03, 0.6, 0.07, 0.06),
        (0.03, 0.635, 0.006, 0.006),
    ]
    beak = stand(
        lathe([(0, 0), (0.012, 0.003), (0.006, 0.02), (0, 0.03)], 10),
        (0, 0.51, 0.105),
        (0, -0.7, 1),
    )
    eye = stand(
        lathe([(0, 0), (0.026, 0.004), (0.02, 0.016), (0, 0.022)], 14),
        (0.042, 0.535, 0.088),
        (0.3, 0, 1),
    )
    tuft = put(
        blade(0.065, 0.028, q=0.8, thick=0.2, n=8, m=4),
        (0.05, 0.6, 0.02),
        (0.5, 1, -0.1),
        (0, 0, 1),
    )
    return [
        kropp(body, 50),
        beak,
        *par(eye),
        *par(tuft),
        *vikt(0.112, 0.4, 0.0, 0.3, 0.13, 80),
        *stjart(0.15, -0.05, 0.12, 0.05, 5, 22, 75),
        *benpar(0.05, 0.16, 0.02, 0.04, 0.05, 0.012, mark=0.08),
        gren(0.08, 0.04, 0.02),
    ]


HONA = [
    (-0.16, 0.3, 0.01, 0.01),
    (-0.1, 0.3, 0.08, 0.07),
    (0.0, 0.28, 0.12, 0.11),
    (0.1, 0.32, 0.09, 0.09),
    (0.14, 0.42, 0.045, 0.045),
    (0.15, 0.5, 0.04, 0.04),
    (0.19, 0.5, 0.018, 0.02),
    (0.225, 0.49, 0.003, 0.004),
]


def _hons(kam: float, drop: float) -> list[Part]:
    comb = put(
        blade(kam, kam * 0.65, q=0.4, wave=0.25, thick=0.25, n=10, m=8),
        (0, 0.525, 0.19),
        (0, 0.3, -1),
        X,
    )
    wattle = stand(
        lathe([(0, 0), (drop * 0.4, -drop * 0.5), (0, -drop)], 10), (0.012, 0.485, 0.185), UP
    )
    return [
        kropp(HONA, 60),
        comb,
        *par(wattle),
        *ogon(0.165, 0.515, 0.034, 0.006),
        *vikt(0.115, 0.34, 0.03, 0.2, 0.11, 10),
        *benpar(0.05, 0.22, 0.0, 0.01, 0.055, 0.008),
    ]


def hona() -> list[Part]:
    parts = _hons(0.05, 0.02)
    for i in range(7):
        a = np.radians(72 - 10 * i)
        feather = blade(0.17, 0.05, p=1.1, q=0.5, thick=0.1, n=10, m=4)
        parts.append(put(feather, (0.004 * (i - 3), 0.33, -0.13), (0, np.sin(a), -np.cos(a)), X))
    return parts


def tupp() -> list[Part]:
    parts = _hons(0.085, 0.04)
    for i in range(8):
        start, turn = np.radians(95 - 9 * i), np.radians(150)
        length = 0.42 - 0.03 * i
        s = np.linspace(0, 1, 24)
        angle = start - turn * s
        step = length / 23
        z = -0.13 - np.concatenate([[0], np.cumsum(np.cos(angle[1:]))]) * step
        y = 0.34 + np.concatenate([[0], np.cumsum(np.sin(angle[1:]))]) * step
        path = np.stack([np.full(24, 0.006 * (i - 3.5)), y, z], 1)
        across = np.stack([np.full(24, 0.004), 0.016 * np.sin(np.pi * (0.05 + 0.93 * s)) ** 0.6], 1)
        parts.append(loft(path, across, 10))
    return parts


BIRDS = {
    "smafagel": smafagel,
    "skata": skata,
    "svala": svala,
    "kolibri": kolibri,
    "anka": anka,
    "svan": svan,
    "hager": hager,
    "flamingo": flamingo,
    "mas": mas,
    "pingvin": pingvin,
    "orn_flyger": orn_flyger,
    "orn_sitter": orn_sitter,
    "uggla": uggla,
    "hona": hona,
    "tupp": tupp,
}


def build(name: str) -> Mesh:
    """The bird ``name`` as one mesh."""
    if name not in BIRDS:
        raise ValueError(f"Okänd fågel: {name}")
    points, faces = merge(BIRDS[name]())
    return Mesh(points, faces)
