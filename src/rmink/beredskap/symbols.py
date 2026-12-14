"""Small line symbols: one per area, product area, kind of marker and view.

The same symbol stands for the same thing on every page and on the map, so a
page can be read without its words. Each is drawn inside a square of side
``2 * s`` around its centre, in lines only: they read the same in grey.
"""

from __future__ import annotations

import math

import pymupdf

BLACK = (0.0, 0.0, 0.0)
WHITE = (1.0, 1.0, 1.0)

Line = tuple[list[tuple[float, float]], bool]  # points in a -1..1 square, and whether it closes


def _arc(cx: float, cy: float, r: float, a0: float, a1: float, n: int = 10):
    return [
        (
            cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
        )
        for i in range(n + 1)
    ]


def _heart():
    pts = []
    for i in range(24):
        t = 2 * math.pi * i / 24
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((x / 17, y / 17 - 0.1))
    return pts


_PLUS = [
    (-0.33, -1), (0.33, -1), (0.33, -0.33), (1, -0.33), (1, 0.33), (0.33, 0.33),
    (0.33, 1), (-0.33, 1), (-0.33, 0.33), (-1, 0.33), (-1, -0.33), (-0.33, -0.33),
]  # fmt: skip
_ANTENNA: list[Line] = [
    ([(0, 1), (0, -0.2)], False),
    (_arc(0, -0.35, 0.16, 0, 360, 12), True),
    (_arc(0, -0.35, 0.55, -50, 50), False),
    (_arc(0, -0.35, 0.55, 130, 230), False),
    (_arc(0, -0.35, 0.95, -40, 40), False),
    (_arc(0, -0.35, 0.95, 140, 220), False),
]

SHAPES: dict[str, list[Line]] = {
    "vatten": [([(0, -1), *_arc(0, 0.32, 0.64, -35, 215, 14)], True)],
    "el": [
        ([(0.3, -1), (-0.55, 0.12), (-0.02, 0.12), (-0.3, 1), (0.55, -0.2), (0.02, -0.2)], True)
    ],
    "varme": [
        (
            [
                (0.05, -1),
                (0.42, -0.4),
                (0.62, 0.15),
                (0.52, 0.65),
                (0.2, 0.98),
                (-0.25, 0.98),
                (-0.55, 0.65),
                (-0.62, 0.2),
                (-0.4, -0.2),
                (-0.22, 0.12),
                (-0.12, -0.5),
            ],
            True,
        ),
        ([(0, 0.98), (-0.2, 0.6), (0.02, 0.25), (0.22, 0.6)], True),
    ],  # fmt: skip
    "mat": [
        ([(-0.42, -0.35), (-0.42, 1)], False),
        ([(-0.75, -1), (-0.75, -0.35), (-0.1, -0.35), (-0.1, -1)], False),
        ([(-0.42, -1), (-0.42, -0.35)], False),
        ([(0.45, 1), (0.45, -1), (0.8, -0.55), (0.8, 0.05), (0.45, 0.05)], False),
    ],
    "medicin": [(_PLUS, True)],
    "transport": [
        (
            [
                (-1, 0.35),
                (-1, -0.05),
                (-0.62, -0.1),
                (-0.38, -0.6),
                (0.38, -0.6),
                (0.62, -0.1),
                (1, -0.05),
                (1, 0.35),
            ],
            True,
        ),
        (_arc(-0.52, 0.42, 0.24, 0, 360, 12), True),
        (_arc(0.52, 0.42, 0.24, 0, 360, 12), True),
    ],  # fmt: skip
    "omsorg": [(_heart(), True)],
    "annat": [
        (_arc(-0.62, 0, 0.17, 0, 360, 8), True),
        (_arc(0, 0, 0.17, 0, 360, 8), True),
        (_arc(0.62, 0, 0.17, 0, 360, 8), True),
    ],
    "hygien": [
        (_arc(-0.25, 0.3, 0.6, 0, 360, 16), True),
        (_arc(0.55, -0.35, 0.32, 0, 360, 12), True),
        (_arc(0.0, -0.8, 0.16, 0, 360, 8), True),
    ],
    "kommunikation": _ANTENNA,
    "verktyg": [
        ([(-0.14, -0.4), (-0.14, 1), (0.14, 1), (0.14, -0.4)], False),
        ([(-0.8, -0.95), (0.8, -0.95), (0.8, -0.4), (-0.8, -0.4)], True),
    ],
    "bransle": [
        ([(-0.65, -0.55), (0.65, -0.55), (0.65, 1), (-0.65, 1)], True),
        ([(0.05, -0.55), (0.05, -1), (0.5, -1), (0.5, -0.55)], False),
        ([(-0.35, -0.2), (0.35, 0.65)], False),
        ([(0.35, -0.2), (-0.35, 0.65)], False),
    ],
    "hushall": [
        ([(-1, 0.02), (0, -0.92), (1, 0.02)], False),
        ([(-0.7, -0.2), (-0.7, 0.92), (0.7, 0.92), (0.7, -0.2)], False),
    ],
    "lager": [
        ([(-0.9, -0.55), (0.9, -0.55), (0.9, 0.9), (-0.9, 0.9)], True),
        ([(-0.9, -0.1), (0.9, -0.1)], False),
        ([(-0.25, -0.1), (-0.25, 0.3), (0.25, 0.3), (0.25, -0.1)], False),
    ],
    "skydd": [
        ([(-1, 0.85), (0, -0.85), (1, 0.85)], True),
        ([(-0.3, 0.85), (0, 0.3), (0.3, 0.85)], False),
    ],
    "varning": [
        ([(-1, 0.85), (0, -0.9), (1, 0.85)], True),
        ([(0, -0.3), (0, 0.3)], False),
        (_arc(0, 0.58, 0.07, 0, 360, 6), True),
    ],
    "samling": [
        ([(-0.55, 1), (-0.55, -1)], False),
        ([(-0.55, -1), (0.8, -0.55), (-0.55, -0.1)], True),
    ],
    "laget": [
        ([(-0.9, 0.9), (-0.9, 0.1), (-0.45, 0.1), (-0.45, 0.9)], False),
        ([(-0.22, 0.9), (-0.22, -0.9), (0.22, -0.9), (0.22, 0.9)], False),
        ([(0.45, 0.9), (0.45, -0.35), (0.9, -0.35), (0.9, 0.9)], False),
        ([(-1, 0.9), (1, 0.9)], False),
    ],
    "behov": [
        (_arc(0, 0, 0.95, 0, 360, 20), True),
        ([(0, -0.55), (0, 0.15)], False),
        (_arc(0, 0.5, 0.07, 0, 360, 6), True),
    ],
    "matchning": [
        (_arc(-0.5, 0, 0.45, 0, 360, 14), True),
        (_arc(0.5, 0, 0.45, 0, 360, 14), True),
        ([(-0.05, 0), (0.05, 0)], False),
    ],
    "inventering": [
        ([(-0.75, -0.8), (0.75, -0.8), (0.75, 1), (-0.75, 1)], True),
        ([(-0.3, -1), (0.3, -1), (0.3, -0.65), (-0.3, -0.65)], True),
        ([(-0.5, -0.1), (-0.3, 0.12), (0.0, -0.3)], False),
        ([(-0.5, 0.5), (-0.3, 0.72), (0.0, 0.3)], False),
        ([(0.2, 0.0), (0.55, 0.0)], False),
        ([(0.2, 0.6), (0.55, 0.6)], False),
    ],
    "karta": [
        (
            [
                (-1, -0.6),
                (-0.35, -0.9),
                (0.35, -0.6),
                (1, -0.9),
                (1, 0.6),
                (0.35, 0.9),
                (-0.35, 0.6),
                (-1, 0.9),
            ],
            True,
        ),
        ([(-0.35, -0.9), (-0.35, 0.6)], False),
        ([(0.35, -0.6), (0.35, 0.9)], False),
    ],  # fmt: skip
    "kvitto": [
        ([(-0.7, -1), (0.7, -1), (0.7, 1), (0.35, 0.75), (0, 1), (-0.35, 0.75), (-0.7, 1)], True),
        ([(-0.4, -0.5), (0.4, -0.5)], False),
        ([(-0.4, -0.1), (0.4, -0.1)], False),
        ([(-0.4, 0.3), (0.1, 0.3)], False),
    ],
}
SHAPES["katalog"] = [
    ([(-0.9, -0.9), (-0.15, -0.9), (-0.15, -0.15), (-0.9, -0.15)], True),
    ([(0.15, -0.9), (0.9, -0.9), (0.9, -0.15), (0.15, -0.15)], True),
    ([(-0.9, 0.15), (-0.15, 0.15), (-0.15, 0.9), (-0.9, 0.9)], True),
    ([(0.15, 0.15), (0.9, 0.15), (0.9, 0.9), (0.15, 0.9)], True),
]
SHAPES["index"] = [
    line
    for y in (-0.7, 0.0, 0.7)
    for line in (([(-0.9, y), (-0.6, y)], False), ([(-0.25, y), (0.9, y)], False))
]
SHAPES["sjukvard"] = SHAPES["medicin"]
SHAPES["nod"] = SHAPES["kommunikation"]


def draw(
    page: pymupdf.Page, kind: str, cx: float, cy: float, s: float, color=BLACK, width: float = 0.9,
    fill=None,
) -> None:  # fmt: skip
    """The symbol of ``kind`` around (cx, cy), ``s`` from the centre to its edge."""
    for points, closed in SHAPES.get(kind, SHAPES["annat"]):
        at = [(cx + x * s, cy + y * s) for x, y in points]
        page.draw_polyline(
            at, color=color, width=width, closePath=closed, fill=fill if closed else None,
            lineJoin=1, lineCap=1,
        )  # fmt: skip
