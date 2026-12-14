"""Line drawings of the articles in the catalogue: a water can, a battery, a candle.

Each is drawn in a square of 100 units, in black lines with a little grey, so it
reads on a tablet without colour. Shapes that come in sizes or sorts share one
function, so a 5 litre can and a 20 litre can look like the same thing in two
sizes. A figure is named in the catalogue as ``dunk:20`` or ``ficklampa``: the
function and, after the colon, what it is told.
"""

from __future__ import annotations

import math

import pymupdf

from rmink.beredskap import symbols
from rmink.forms import blocks

BLACK = (0.0, 0.0, 0.0)
WHITE = (1.0, 1.0, 1.0)
PALE = (0.9, 0.9, 0.9)
MID = (0.72, 0.72, 0.72)
DEEP = (0.32, 0.32, 0.32)


class Canvas:
    """A square on a page with its corner at (x, y), drawn on in units of a hundredth."""

    def __init__(self, page: pymupdf.Page, x: float, y: float, side: float, ink=BLACK):
        self.page, self.x, self.y, self.k = page, x, y, side / 100
        self.ink = ink
        self.pen = max(0.6, side / 80)

    def at(self, x: float, y: float) -> tuple[float, float]:
        return (self.x + x * self.k, self.y + y * self.k)

    def poly(self, pts, fill=None, w: float = 1.0, close: bool = True, color=None, dashes=None):
        self.page.draw_polyline(
            [self.at(x, y) for x, y in pts],
            color=color or self.ink,
            width=w * self.pen,
            closePath=close,
            fill=fill if close else None,
            lineJoin=1,
            lineCap=1,
            dashes=dashes,
        )

    def line(self, *pts, w: float = 1.0, color=None, dashes=None):
        self.poly(list(pts), close=False, w=w, color=color, dashes=dashes)

    def rect(self, x0, y0, x1, y1, r: float = 0.0, fill=None, w: float = 1.0, color=None):
        self.poly(_round(x0, y0, x1, y1, r) if r else [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                  fill=fill, w=w, color=color)  # fmt: skip

    def oval(self, cx, cy, rx, ry=None, fill=None, w: float = 1.0, a0=0.0, a1=360.0, color=None):
        whole = abs(a1 - a0) >= 360
        self.poly(_arc(cx, cy, rx, rx if ry is None else ry, a0, a1), fill=fill, w=w, close=whole,
                  color=color)  # fmt: skip

    def text(self, x, y, text: str, size: float, bold: bool = True, color=None):
        px, py = self.at(x, y)
        blocks._label(self.page, px, py, text, size * self.k, bold=bold, color=color or self.ink,
                      align="center")  # fmt: skip

    def sym(self, kind: str, x, y, s: float, fill=None, w: float = 0.9):
        px, py = self.at(x, y)
        symbols.draw(self.page, kind, px, py, s * self.k, color=self.ink, width=w * self.pen,
                     fill=fill)  # fmt: skip

    def flame(self, x, y, h: float, fill=MID):
        """A flame standing on (x, y): a leaning tip, a lick on the side and a pale core, so it
        is not taken for the drop that means water."""
        outer = [(0, 0), (-0.22, 0.02), (-0.36, 0.2), (-0.36, 0.4), (-0.22, 0.56), (-0.1, 0.74),
                 (-0.12, 1.0), (0.1, 0.84), (0.2, 0.66), (0.19, 0.52), (0.31, 0.62), (0.4, 0.4),
                 (0.38, 0.2), (0.24, 0.03)]  # fmt: skip
        core = [(0, 0.04), (-0.14, 0.1), (-0.17, 0.26), (-0.06, 0.4), (0.0, 0.56), (0.1, 0.4),
                (0.17, 0.24), (0.12, 0.08)]  # fmt: skip
        self.poly([(x + px * h, y - py * h) for px, py in _smooth(outer)], fill=fill)
        if h >= 12:
            self.poly([(x + px * h, y - py * h) for px, py in _smooth(core)], fill=WHITE, w=0.6)

    def cylinder(self, x0, y0, x1, y1, ry: float = 5.0, fill=PALE, top=WHITE):
        """An upright can seen a little from above."""
        cx, rx = (x0 + x1) / 2, (x1 - x0) / 2
        self.poly([(x0, y0), *_arc(cx, y1, rx, ry, 180, 0), (x1, y0)], fill=fill)
        self.oval(cx, y0, rx, ry, fill=top)


def _smooth(pts, times: int = 2):
    """Round a closed outline by cutting its corners."""
    for _ in range(times):
        out = []
        for i, (ax, ay) in enumerate(pts):
            bx, by = pts[(i + 1) % len(pts)]
            out += [(0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by),
                    (0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by)]  # fmt: skip
        pts = out
    return pts


def _arc(cx, cy, rx, ry, a0, a1, n: int = 0):
    n = n or max(6, int(abs(a1 - a0) / 12))
    return [
        (
            cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
        )
        for i in range(n + (0 if abs(a1 - a0) >= 360 else 1))
    ]


def _round(x0, y0, x1, y1, r):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    return [
        *_arc(x1 - r, y0 + r, r, r, -90, 0, 4),
        *_arc(x1 - r, y1 - r, r, r, 0, 90, 4),
        *_arc(x0 + r, y1 - r, r, r, 90, 180, 4),
        *_arc(x0 + r, y0 + r, r, r, 180, 270, 4),
    ]


# --- Vatten -----------------------------------------------------------------


def dunk(c: Canvas, liter: str = "10"):
    """A water can; the bigger it is the more of the square it takes. 20 litres has a tap."""
    w, h = {"5": (38, 42), "10": (50, 58), "20": (60, 76)}.get(liter, (50, 58))
    cx = 44 if liter == "20" else 50
    x0, x1, y1 = cx - w / 2, cx + w / 2, 93
    y0 = y1 - h
    c.line((6, y1), (94, y1), w=0.6, color=MID)
    c.rect(x0, y0 + 9, x1, y1, r=5, fill=PALE)
    c.rect(x0 + 3, y0, x0 + w * 0.62, y0 + 13, r=4, fill=PALE)  # the handle
    c.rect(x0 + 8, y0 + 4, x0 + w * 0.62 - 5, y0 + 9, r=2, fill=WHITE)
    c.rect(x1 - w * 0.3, y0 + 2, x1 - 4, y0 + 9, r=1, fill=DEEP)  # the cap
    for i in range(1, 5):  # litre marks
        y = y1 - 5 - i * (h - 22) / 4
        c.line((x1 - 3 - (5 if i % 2 == 0 else 3), y), (x1 - 3, y), w=0.7)
    c.line((x0 + 4, y1 - 6), (x1 - 12, y1 - 6), w=0.6, color=MID)
    c.line((x0 + 4, y0 + 17), (x1 - 12, y0 + 17), w=0.6, color=MID)
    c.text(cx - 3, y0 + 13 + (h - 9) / 2 + w * 0.09, f"{liter} L", w * 0.27)
    if liter == "20":
        c.rect(x1, y1 - 17, x1 + 9, y1 - 11, fill=DEEP)
        c.rect(x1 + 5, y1 - 11, x1 + 9, y1 - 5, fill=DEEP)
        c.line((x1 + 5, y1 - 17), (x1 + 5, y1 - 23), (x1 + 13, y1 - 23), w=1.4)


def hink(c: Canvas):
    c.oval(50, 50, 34, 40, a0=200, a1=340, w=1.3)  # the bail, up over the lid
    c.rect(43, 8, 57, 14, r=3, fill=WHITE)  # its grip
    c.poly([(22, 36), *_arc(50, 88, 20, 5, 180, 0), (78, 36)], fill=PALE)
    c.line((27, 60), (73, 60), w=0.6, color=MID)
    c.poly([(19, 32), (81, 32), (81, 38), (19, 38)], fill=MID)  # the lid's rim
    c.oval(50, 32, 31, 7, fill=MID)
    c.oval(50, 31, 20, 4)
    c.oval(20, 40, 2.6, fill=DEEP)
    c.oval(80, 40, 2.6, fill=DEEP)


def tablettror(c: Canvas):
    c.rect(26, 30, 46, 90, r=4, fill=PALE)
    c.rect(24, 18, 48, 32, r=3, fill=MID)
    c.rect(26, 46, 46, 76, fill=WHITE)
    c.sym("vatten", 36, 61, 8)
    for x, y in ((66, 84), (80, 80), (72, 68)):
        c.oval(x, y, 7, 4.5, fill=WHITE)
        c.line((x - 5, y), (x + 5, y), w=0.6)


def vattenfilter(c: Canvas):
    c.rect(44, 8, 56, 18, r=1, fill=DEEP)
    c.rect(36, 18, 64, 68, r=6, fill=PALE)
    for y in (28, 36, 44, 52, 60):
        c.line((36, y), (64, y), w=0.6, color=DEEP)
    c.poly([(44, 68), (56, 68), (53, 76), (47, 76)], fill=MID)
    c.sym("vatten", 50, 88, 7, fill=WHITE)
    c.line((16, 30), (16, 56), w=1.2)
    c.line((11, 50), (16, 57), (21, 50), w=1.2)
    c.oval(16, 22, 1.5, fill=DEEP)
    c.oval(12, 16, 1.5, fill=DEEP)
    c.oval(20, 14, 1.5, fill=DEEP)


# --- Flaskor, burkar, påsar, kartonger, rullar ------------------------------


def flaska(c: Canvas, sort: str = "pet"):
    if sort == "pet":
        c.rect(43, 10, 57, 18, r=1, fill=DEEP)
        c.poly([(44, 18), (56, 18), (56, 24), (67, 36), (67, 88), (63, 92), (37, 92), (33, 88),
                (33, 36), (44, 24)], fill=PALE)  # fmt: skip
        for y in (42, 80, 86):
            c.line((33, y), (67, y), w=0.6, color=DEEP)
        c.rect(33, 50, 67, 72, fill=WHITE)
        c.text(50, 65, "1,5 L", 11)
    elif sort == "pump":
        c.line((50, 44), (50, 28), w=1.6)
        c.poly([(26, 22), (58, 22), (58, 30), (40, 30), (26, 27)], fill=DEEP)  # the pump
        c.rect(43, 36, 57, 46, fill=MID)
        c.rect(32, 46, 68, 92, r=7, fill=PALE)
        c.rect(32, 56, 68, 82, fill=WHITE)
        c.sym("medicin", 50, 69, 8, fill=MID)
    else:
        c.rect(43, 10, 57, 20, r=1, fill=DEEP)
        c.poly([(45, 20), (55, 20), (55, 28), (70, 38), (70, 92), (30, 92), (30, 38), (45, 28)],
               fill=PALE)  # fmt: skip
        c.rect(34, 46, 66, 84, fill=WHITE)
        c.poly([(50, 50), (60, 61), (50, 72), (40, 61)], w=1.2)  # the warning diamond
        c.flame(50, 67, 11, fill=DEEP)
        c.text(50, 81, "SPRIT" if sort == "sprit" else "OLJA", 7.5)


def burk(c: Canvas, sort: str = "konserv"):
    if sort == "gasol":
        c.rect(45, 20, 55, 30, fill=DEEP)  # the valve
        c.poly([(38, 30), (62, 30), (78, 50), (78, 84), *_arc(50, 84, 28, 6, 0, 180), (22, 50)],
               fill=PALE)  # fmt: skip
        c.line((22, 50), (78, 50), w=0.7)
        c.poly([(50, 53), (63, 67), (50, 81), (37, 67)], fill=WHITE, w=1.2)
        c.flame(50, 75, 14, fill=DEEP)
        return
    wide = 24 if sort == "pulver" else 20
    c.cylinder(50 - wide, 28, 50 + wide, 86, ry=6)
    if sort == "pulver":
        c.poly([(24, 22), *_arc(50, 30, 26, 6, 180, 0), (76, 22)], fill=MID)  # the lid
        c.oval(50, 22, 26, 6, fill=MID)
        c.rect(26, 46, 74, 74, fill=WHITE)
        c.text(50, 64, "PULVER", 9)
    else:
        c.oval(50, 28, 15, 4)
        c.oval(56, 28, 3.5, 1.6, fill=DEEP)  # the ring to pull
        for y in (38, 80):
            c.poly(_arc(50, y, wide, 5, 180, 0), close=False, w=0.6, color=DEEP)
        c.poly([(30, 46), *_arc(50, 46, 20, 5, 180, 0), (70, 72), *_arc(50, 72, 20, 5, 0, 180)],
               fill=WHITE)  # fmt: skip
        c.sym("mat", 50, 62, 8)


def pase(c: Canvas, sort: str = "pasta"):
    if sort == "frystorkad":
        c.rect(26, 16, 74, 92, r=4, fill=PALE)
        c.line((26, 26), (74, 26), w=0.7)
        c.line((30, 32), (70, 32), w=0.7, dashes="[2 2] 0")  # the zip
        c.line((70, 16), (70, 22), w=0.7)
        c.rect(34, 42, 66, 82, r=3, fill=WHITE)
        c.poly([(38, 62), *_arc(50, 62, 12, 12, 180, 0, 8), (62, 62)], fill=MID)  # a bowl
        for x in (44, 50, 56):
            c.line((x, 58), (x - 2, 54), (x + 2, 50), (x, 46), w=0.8)
        return
    top = [(26 + i * 4, 16 if i % 2 else 20) for i in range(13)]
    c.poly([*top, (76, 90), (24, 90)], fill=PALE)
    c.line((27, 28), (73, 28), w=0.7)
    c.rect(34, 40, 66, 80, r=4, fill=WHITE)
    for x, y in ((43, 50), (57, 56), (44, 66), (57, 72)):  # bows of pasta
        c.poly([(x - 6, y - 4), (x, y - 1), (x + 6, y - 4), (x + 6, y + 4), (x, y + 1),
                (x - 6, y + 4)], fill=MID, w=0.7)  # fmt: skip


def kartong(c: Canvas, sort: str = "gryn"):
    if sort == "tandstickor":
        c.rect(58, 50, 90, 72, fill=WHITE)  # the tray, pulled out
        for y in (55, 60, 65):
            c.line((60, y), (82, y), w=1.0)
            c.oval(84, y, 2.6, 2.2, fill=DEEP)
        c.rect(14, 46, 62, 76, fill=PALE)  # the sleeve
        c.rect(14, 68, 62, 76, fill=DEEP)  # where to strike
        c.flame(38, 64, 14, fill=MID)
        c.line((20, 92), (56, 84), w=1.2)  # one match lying in front
        c.oval(58, 83.5, 3, 2.4, fill=DEEP)
    elif sort == "plaster":
        c.poly([(16, 44), (28, 34), (84, 34), (72, 44)], fill=WHITE)
        c.poly([(72, 44), (84, 34), (84, 70), (72, 82)], fill=MID)
        c.rect(16, 44, 72, 82, fill=PALE)
        c.rect(24, 56, 64, 70, r=7, fill=WHITE)
        c.rect(38, 56, 50, 70, fill=MID)
        for x in (29, 33, 55, 59):
            c.oval(x, 63, 0.9, fill=DEEP)
    elif sort == "knacke":
        c.oval(56, 46, 32, fill=WHITE)  # a round behind
        c.oval(46, 56, 32, fill=PALE)  # round crispbread with the hole in the middle
        c.oval(46, 56, 5.5, fill=WHITE)
        for ring, n in ((13, 8), (20, 13), (27, 18)):
            for qx, qy in _arc(46, 56, ring, ring, 0, 360, n):
                c.oval(qx, qy, 1.2, fill=DEEP, w=0.3)
        c.poly([(46, 56), (78, 56), *_arc(46, 56, 32, 32, 0, 42, 5)], fill=WHITE)  # a piece off
        c.line((46, 56), (78, 56), w=0.8)
    else:
        c.poly([(26, 30), (38, 20), (76, 20), (64, 30)], fill=WHITE)
        c.poly([(64, 30), (76, 20), (76, 80), (64, 92)], fill=MID)
        c.rect(26, 30, 64, 92, fill=PALE)
        c.rect(30, 40, 60, 82, fill=WHITE)
        c.poly([(35, 60), *_arc(45, 60, 10, 9, 180, 0, 8), (55, 60)], fill=MID)  # a bowl
        c.oval(45, 60, 10, 2.5, fill=WHITE)
        c.text(45, 79, "GRYN", 7.5)


def rulle(c: Canvas, sort: str = "toa"):
    if sort == "toa":
        c.poly([(70, 44), (88, 44), (88, 92), (70, 92)], fill=WHITE)  # the loose sheet
        c.line((70, 72), (88, 72), w=0.7, dashes="[1.5 1.5] 0")
        c.cylinder(20, 34, 72, 80, ry=9, fill=PALE)
        c.oval(46, 34, 9, 3.2, fill=MID)
    elif sort == "tejp":
        c.oval(57, 52, 30, 32, fill=DEEP)  # the far side
        c.oval(47, 52, 30, 32, fill=MID)
        c.oval(47, 52, 15, 16, fill=WHITE)
        c.oval(51, 52, 12, 15, a0=-90, a1=90, w=0.7)
        c.poly([(60, 23), (92, 30), (90, 40), (68, 35)], fill=MID)  # the loose end
    elif sort == "sopsack":
        c.poly([(24, 70), (62, 70), (68, 94), (18, 94)], fill=MID)  # a bag rolled out
        c.line((21, 84), (65, 84), w=0.7, dashes="[1.5 1.5] 0")
        c.poly([(24, 36), (72, 36), *_arc(72, 54, 7, 18, -90, 90), (24, 72),
                *_arc(24, 54, 7, 18, 90, 270)], fill=DEEP)  # fmt: skip
        c.oval(72, 54, 7, 18, fill=MID)
        c.oval(72, 54, 2.5, 6, fill=WHITE)
        c.rect(36, 36, 56, 72, fill=WHITE)
    elif sort == "liggunderlag":
        c.cylinder(32, 24, 68, 88, ry=7, fill=PALE)
        c.oval(50, 24, 12, 4.5, w=0.7)
        c.oval(50, 24, 6, 2.2, w=0.7)
        for y in (42, 70):
            c.poly([(32, y), *_arc(50, y, 18, 7, 180, 0), (68, y + 6),
                    *_arc(50, y + 6, 18, 7, 0, 180)], fill=DEEP)  # fmt: skip
    else:  # a roll of gauze
        c.rect(40, 64, 92, 76, fill=WHITE)
        for x in range(44, 92, 6):
            c.line((x, 64), (x + 4, 76), w=0.5, color=MID)
            c.line((x + 4, 64), (x, 76), w=0.5, color=MID)
        c.oval(38, 52, 24, 24, fill=PALE)
        c.oval(38, 52, 16, 16, w=0.7)
        c.oval(38, 52, 8, 8, w=0.7)
        c.oval(38, 52, 2.5, fill=DEEP)


# --- El och ljus ------------------------------------------------------------


def _cell(c: Canvas, cx, w, h, label):
    y1 = 90
    y0 = y1 - h
    c.rect(cx - w * 0.2, y0 - 5, cx + w * 0.2, y0 + 1, fill=MID)
    c.rect(cx - w / 2, y0, cx + w / 2, y1, r=3, fill=PALE)
    c.rect(cx - w / 2, y0, cx + w / 2, y0 + h * 0.24, r=3, fill=DEEP)
    c.text(cx, y0 + h * 0.19, "+", w * 0.5, color=WHITE)
    c.text(cx, y0 + h * 0.62, label, w * (0.44 if len(label) < 3 else 0.34))
    c.line((cx - w / 2, y1 - 6), (cx + w / 2, y1 - 6), w=0.6)


def batteri(c: Canvas, sort: str = "AA"):
    if sort == "9V":
        c.oval(42, 28, 5, 4, fill=MID)
        c.poly(_arc(60, 28, 6.5, 5, 0, 360, 6), fill=MID)
        c.rect(28, 32, 74, 90, r=3, fill=PALE)
        c.rect(28, 32, 74, 46, r=3, fill=DEEP)
        c.text(42, 43, "+", 12, color=WHITE)
        c.text(60, 43, "–", 12, color=WHITE)
        c.text(51, 74, "9V", 18)
    elif sort == "AAA":
        _cell(c, 37, 17, 54, "AAA")
        _cell(c, 63, 17, 54, "AAA")
    else:
        _cell(c, 34, 24, 66, "AA")
        _cell(c, 66, 24, 66, "AA")


def powerbank(c: Canvas):
    c.line((50, 90), (50, 96), (80, 96), (80, 84), w=1.4)  # the cable
    c.rect(76, 74, 84, 84, fill=DEEP)
    c.rect(26, 14, 70, 90, r=7, fill=PALE)
    for i in range(4):
        c.oval(37 + i * 7.4, 26, 2.2, fill=DEEP if i < 3 else WHITE)
    c.sym("el", 48, 56, 15, fill=WHITE, w=1.1)
    c.rect(43, 84, 53, 90, fill=WHITE)


def solpanel(c: Canvas):
    c.oval(80, 20, 8, fill=WHITE)
    for a in range(0, 360, 45):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        c.line((80 + 11 * dx, 20 + 11 * dy), (80 + 15 * dx, 20 + 15 * dy), w=0.9)
    for i in range(3):
        x0 = 8 + i * 27
        c.poly([(x0 + 6, 42), (x0 + 30, 42), (x0 + 24, 88), (x0, 88)], fill=MID if i != 1 else PALE)
        for t in (1 / 3, 2 / 3):
            y = 42 + 46 * t
            c.line((x0 + 6 - 6 * t, y), (x0 + 30 - 6 * t, y), w=0.6)
        c.line((x0 + 18, 42), (x0 + 12, 88), w=0.6)
    c.line((84, 88), (92, 94), (92, 100), w=1.2)


def ficklampa(c: Canvas):
    for y1 in (36, 52, 68):
        c.line((76, 52 + (y1 - 52) * 0.35), (96, y1), w=1.0, dashes="[2 2] 0")
    c.rect(8, 44, 54, 60, r=3, fill=PALE)
    for x in range(14, 40, 5):
        c.line((x, 46), (x, 58), w=0.6, color=DEEP)
    c.rect(40, 40, 50, 44, fill=DEEP)  # the switch
    c.poly([(54, 43), (68, 34), (72, 34), (72, 70), (68, 70), (54, 61)], fill=MID)
    c.line((72, 34), (72, 70), w=2.0)


def pannlampa(c: Canvas):
    c.oval(50, 44, 40, 22, w=3.2, color=MID)  # the band round the head
    c.oval(50, 44, 40, 22, a0=200, a1=340, w=3.2, color=DEEP)
    c.rect(34, 50, 66, 80, r=5, fill=PALE)
    c.oval(50, 65, 10, fill=WHITE)
    c.oval(50, 65, 4.5, fill=MID)
    c.rect(44, 46, 56, 50, fill=DEEP)
    for a in (20, 50, 90, 130, 160):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        c.line((50 + 19 * dx, 72 + 14 * dy), (50 + 28 * dx, 72 + 24 * dy), w=1.0, dashes="[2 2] 0")


def lykta(c: Canvas, sort: str = "fotogen"):
    c.oval(50, 40, 24, 32, a0=205, a1=335, w=1.0)  # the handle
    if sort == "batteri":
        c.rect(32, 26, 68, 36, r=3, fill=MID)
        c.rect(36, 36, 64, 74, fill=WHITE)
        for x in (42, 48, 54, 60):
            c.line((x, 36), (x, 74), w=0.6, color=MID)
        c.rect(30, 74, 70, 90, r=3, fill=MID)
        c.oval(50, 82, 4, fill=WHITE)
        for y in (46, 56, 66):
            c.line((24, y), (14, y - 3), w=0.9, dashes="[2 2] 0")
            c.line((76, y), (86, y - 3), w=0.9, dashes="[2 2] 0")
        return
    c.line((30, 78), (30, 44), (42, 30), w=1.4)
    c.line((70, 78), (70, 44), (58, 30), w=1.4)
    c.rect(45, 20, 55, 30, fill=MID)
    c.rect(41, 30, 59, 36, fill=MID)
    c.oval(50, 54, 14, 18, fill=WHITE)
    c.flame(50, 68, 14)
    c.rect(40, 70, 60, 78, fill=DEEP)
    c.poly([(32, 78), (68, 78), (73, 90), (27, 90)], fill=MID)
    c.oval(76, 74, 3, fill=WHITE)  # the wheel for the wick


def ljus(c: Canvas, sort: str = "stearin"):
    if sort == "varme":
        for cx, y in ((26, 66), (74, 66), (50, 82)):
            c.poly([(cx - 14, y - 8), *_arc(cx, y, 14, 4, 180, 0), (cx + 14, y - 8)], fill=MID)
            c.oval(cx, y - 8, 14, 4, fill=WHITE)
            c.line((cx, y - 8), (cx, y - 12), w=0.9)
            c.flame(cx, y - 12, 13)
        return
    for cx, y0 in ((34, 34), (64, 46)):
        c.rect(cx - 6, y0, cx + 6, 80, fill=WHITE)
        c.line((cx, y0), (cx, y0 - 4), w=0.9)
        c.flame(cx, y0 - 4, 17)
        c.poly([(cx - 6, y0 + 6), (cx - 6, y0 + 16), (cx - 3, y0 + 12), (cx - 3, y0 + 6)],
               fill=PALE, w=0.6)  # fmt: skip
        c.poly([(cx - 13, 80), (cx + 13, 80), (cx + 9, 88), (cx - 9, 88)], fill=DEEP)


def tandare(c: Canvas):
    c.flame(44, 26, 20)
    c.oval(58, 27, 5.5, fill=DEEP)  # the wheel
    c.rect(36, 28, 54, 42, fill=MID)
    for y in (32, 36):
        c.oval(41, y, 1.1, fill=DEEP)
        c.oval(47, y, 1.1, fill=DEEP)
    c.poly([(54, 34), (66, 32), (66, 42), (54, 42)], fill=DEEP)  # the button
    c.rect(34, 42, 66, 92, r=6, fill=PALE)
    c.line((40, 52), (40, 84), w=0.6, color=MID)


# --- Värme ------------------------------------------------------------------


def filt(c: Canvas):
    for i in range(3):
        y = 28 + i * 20
        c.rect(14, y, 86, y + 22, r=8, fill=PALE if i % 2 == 0 else WHITE)
        c.line((66, y + 1), (66, y + 21), w=0.8, color=DEEP)
        c.line((72, y + 1), (72, y + 21), w=0.8, color=DEEP)
        c.oval(22, y + 11, 5, 7, a0=90, a1=270, w=0.7)
    for y in range(31, 50, 4):
        c.line((86, y), (92, y + 1), w=0.7)


def sovsack(c: Canvas):
    c.poly(
        [*_arc(50, 24, 13, 15, 180, 360, 8), (70, 36), (72, 52), (62, 90),
         *_arc(50, 90, 12, 5, 0, 180, 6), (28, 52), (30, 36)],
        fill=PALE,
    )  # fmt: skip
    c.oval(50, 24, 8, 9, fill=WHITE)
    for y, half in ((44, 21), (56, 20), (68, 17), (80, 14)):
        c.poly(_arc(50, y, half, 4, 180, 0), close=False, w=0.6, color=DEEP)
    c.line((66, 36), (58, 88), w=0.9, dashes="[1.5 1.5] 0")
    c.rect(63, 42, 68, 48, fill=DEEP)


def kok(c: Canvas, sort: str = "sprit"):
    if sort == "gasol":
        for cx in (30, 38, 46):
            c.flame(cx, 50, 9)
        c.line((22, 50), (22, 44), w=1.4)
        c.line((54, 50), (54, 44), w=1.4)
        c.line((16, 44), (60, 44), w=1.4)  # what the pot stands on
        c.oval(38, 52, 13, 3.5, fill=DEEP)
        c.rect(8, 54, 92, 86, r=4, fill=PALE)
        c.rect(60, 58, 88, 82, r=3, fill=WHITE)  # where the cartridge lies
        c.poly([(74, 61), (83, 70), (74, 79), (65, 70)], w=1.0)
        c.flame(74, 76, 9, fill=DEEP)
        c.oval(24, 72, 6, fill=WHITE)
        c.line((24, 72), (28, 68), w=1.2)
        c.line((40, 66), (52, 66), w=0.7, color=DEEP)
        c.line((40, 72), (52, 72), w=0.7, color=DEEP)
        return
    for x in (40, 50, 60):
        c.line((x, 16), (x - 2, 12), (x + 2, 8), (x, 4), w=0.8, color=MID)
    c.rect(28, 20, 72, 44, r=3, fill=WHITE)  # the pot
    c.line((28, 25), (72, 25), w=0.7)
    c.line((72, 30), (92, 26), w=2.0)
    c.poly([(23, 44), (77, 44), (75, 62), (25, 62)], fill=PALE)
    c.poly([(25, 62), (75, 62), (71, 90), (29, 90)], fill=MID)
    for x in range(34, 70, 8):
        c.oval(x, 68, 2, fill=WHITE, w=0.6)
    c.poly([(42, 90), *_arc(50, 82, 8, 8, 180, 360, 8), (58, 90)], fill=WHITE)
    c.flame(50, 90, 10, fill=DEEP)


def termos(c: Canvas):
    c.rect(36, 30, 64, 92, r=4, fill=PALE)
    c.rect(34, 10, 66, 32, r=4, fill=MID)  # the cup on top
    c.line((34, 26), (66, 26), w=0.7)
    for y in (40, 84):
        c.line((36, y), (64, y), w=0.7, color=DEEP)
    c.line((42, 46), (42, 78), w=0.6, color=WHITE)
    c.oval(74, 60, 10, 14, a0=-80, a1=80, w=1.6)  # the handle
    c.line((64, 46), (76, 46), w=1.6)
    c.line((64, 74), (76, 74), w=1.6)


def mossa(c: Canvas):
    c.poly([(14, 60), *_arc(38, 60, 24, 30, 180, 360, 12), (62, 60)], fill=PALE)
    c.oval(38, 27, 8, fill=WHITE)
    for a in range(0, 360, 60):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        c.line((38 + 3 * dx, 27 + 3 * dy), (38 + 6 * dx, 27 + 6 * dy), w=0.6)
    c.rect(11, 58, 65, 74, r=3, fill=MID)
    for x in range(17, 62, 6):
        c.line((x, 60), (x, 72), w=0.6, color=DEEP)
    c.oval(70, 62, 5, 9, fill=PALE)  # the thumb of a mitten
    c.rect(70, 44, 92, 82, r=10, fill=PALE)
    c.rect(71, 78, 91, 92, r=2, fill=MID)
    for x in (76, 81, 86):
        c.line((x, 80), (x, 90), w=0.6, color=DEEP)


# --- Medicin och hygien -----------------------------------------------------


def lada(c: Canvas):
    """A first-aid box."""
    c.rect(38, 22, 62, 40, r=4, w=2.2)
    c.rect(14, 34, 86, 88, r=6, fill=PALE)
    c.line((14, 48), (86, 48), w=0.8)
    c.rect(28, 44, 36, 52, fill=DEEP)
    c.rect(64, 44, 72, 52, fill=DEEP)
    c.oval(50, 68, 15, fill=WHITE)
    c.sym("medicin", 50, 68, 10, fill=DEEP)


def blister(c: Canvas):
    c.rect(14, 18, 68, 50, r=2, fill=PALE)  # the box
    c.sym("medicin", 26, 34, 6, fill=WHITE)
    c.line((38, 30), (60, 30), w=0.8)
    c.line((38, 38), (54, 38), w=0.8)
    c.rect(28, 44, 90, 90, r=4, fill=WHITE)
    for i in range(4):
        for j in range(2):
            c.oval(38 + i * 14, 57 + j * 20, 5, 6.5, fill=MID)


def pillerburk(c: Canvas):
    c.rect(32, 34, 68, 92, r=4, fill=PALE)
    c.rect(30, 16, 70, 36, r=3, fill=MID)
    for x in range(35, 70, 5):
        c.line((x, 19), (x, 33), w=0.6, color=DEEP)
    c.rect(32, 48, 68, 82, fill=WHITE)
    c.sym("medicin", 41, 57, 4.5, fill=DEEP)
    c.line((49, 55), (63, 55), w=0.8)
    for y in (64, 70, 76):
        c.line((37, y), (63, y), w=0.7, color=DEEP)


def termometer(c: Canvas):
    c.rect(76, 47, 96, 57, r=4, fill=MID)  # the tip
    c.rect(8, 40, 78, 64, r=10, fill=PALE)
    c.rect(24, 45, 58, 59, fill=WHITE)
    c.text(41, 56.5, "37,0", 10)
    c.oval(67, 52, 4, fill=DEEP)


def sachet(c: Canvas):
    c.rect(16, 18, 54, 80, r=1, fill=PALE)
    for y in (24, 74):
        c.line(*[(16 + i * 3.8, y + (1.5 if i % 2 else -1.5)) for i in range(11)], w=0.6)
    c.sym("vatten", 30, 48, 8, fill=WHITE)
    c.text(43, 53, "+", 16)
    c.poly([(60, 46), (90, 46), (86, 92), (64, 92)], fill=WHITE)  # a glass
    c.poly([(61.3, 60), (88.7, 60), (86, 92), (64, 92)], fill=PALE, w=0.6)


def vatservetter(c: Canvas):
    c.poly([(48, 44), (46, 30), (54, 34), (58, 26), (62, 44)], fill=WHITE)  # one coming out
    c.rect(10, 40, 90, 86, r=11, fill=PALE)
    for x in (15, 85):
        for y in range(46, 82, 5):
            c.line((x - 2, y), (x + 2, y), w=0.6, color=DEEP)
    c.rect(32, 46, 70, 64, r=8, fill=WHITE)
    c.line((48, 64), (54, 64), w=2.0)
    c.sym("vatten", 51, 75, 5)


def tval(c: Canvas):
    for x, y, r in ((68, 34, 8), (82, 46, 4.5), (56, 26, 4.5), (76, 22, 3)):
        c.oval(x, y, r, fill=WHITE)
    c.rect(16, 50, 76, 86, r=12, fill=PALE)
    c.rect(24, 57, 68, 79, r=8, w=0.7)
    c.line((16, 90), (80, 90), w=0.6, color=MID)


def paket(c: Canvas):
    """A soft pack with a nappy on it, and a pad beside."""
    c.rect(14, 18, 64, 92, r=6, fill=PALE)
    c.line((14, 30), (64, 30), w=0.7)
    c.oval(39, 24, 8, 3, fill=WHITE)  # the hole to carry it by
    c.poly([(22, 44), (56, 44), (56, 54), (49, 58), (46, 76), (32, 76), (29, 58), (22, 54)],
           fill=WHITE)  # a nappy, seen from the front  # fmt: skip
    c.line((22, 49), (28, 49), w=1.6, color=DEEP)  # its tapes
    c.line((50, 49), (56, 49), w=1.6, color=DEEP)
    c.rect(72, 30, 90, 92, r=9, fill=WHITE)  # a pad
    c.rect(77, 40, 85, 82, r=4, fill=PALE, w=0.6)
    c.poly([(72, 56), (66, 59), (66, 65), (72, 68)], fill=WHITE)  # its wings
    c.poly([(90, 56), (96, 59), (96, 65), (90, 68)], fill=WHITE)


# --- Kommunikation ----------------------------------------------------------


def radio(c: Canvas, sort: str = "vev"):
    c.line((68, 36), (88, 8), w=1.6)  # the aerial
    c.oval(88, 8, 2, fill=DEEP)
    c.oval(40, 36, 18, 10, a0=180, a1=360, w=1.4)  # the handle
    c.rect(12, 36, 80, 86, r=5, fill=PALE)
    c.oval(34, 61, 16, fill=WHITE)
    for y in (53, 61, 69):
        half = 14 if y == 61 else 11
        c.line((34 - half, y), (34 + half, y), w=0.8)
    c.rect(56, 44, 74, 56, fill=WHITE)
    for x in (60, 64, 68):
        c.line((x, 46), (x, 50), w=0.6)
    c.line((66, 44), (66, 56), w=1.2)
    c.oval(65, 71, 7, fill=MID)
    c.line((65, 71), (69, 66), w=1.0)
    if sort == "vev":
        c.line((80, 58), (92, 58), (92, 74), w=2.0)
        c.oval(92, 78, 4, fill=DEEP)
    else:
        c.rect(84, 60, 94, 84, r=2, fill=WHITE)
        c.rect(87, 57, 91, 60, fill=MID)
        c.text(89, 75, "AA", 5)


def visselpipa(c: Canvas):
    for r in (8, 14):
        c.oval(60, 38, r, r, a0=220, a1=320, w=0.9)
    c.oval(16, 54, 6, w=1.4)
    c.poly([(16, 60), (12, 74), (20, 84), (14, 96)], close=False, w=1.2)  # the cord
    c.poly([(22, 44), (88, 44), (88, 56), (58, 58), *_arc(40, 62, 18, 18, 0, 180, 10)], fill=PALE)
    c.rect(52, 44, 64, 50, fill=DEEP)
    c.oval(40, 64, 7, fill=WHITE)


def karta(c: Canvas):
    xs = [10, 30, 50, 70, 90]
    for i in range(4):
        a, b = 30 if i % 2 == 0 else 22, 22 if i % 2 == 0 else 30
        c.poly([(xs[i], a), (xs[i + 1], b), (xs[i + 1], b + 56), (xs[i], a + 56)],
               fill=WHITE if i % 2 == 0 else PALE)  # fmt: skip
    c.line((16, 72), (28, 60), (42, 64), (56, 48), (70, 50), w=1.2, dashes="[2.5 2] 0")
    c.line((66, 46), (74, 54), w=1.6)
    c.line((74, 46), (66, 54), w=1.6)
    c.oval(26, 44, 6, 4, w=0.6, color=DEEP)
    c.oval(26, 44, 11, 8, w=0.6, color=DEEP)
    c.line((82, 78), (82, 66), w=1.0)
    c.line((79, 70), (82, 65), (85, 70), w=1.0)
    c.text(82, 62, "N", 6)


def kontanter(c: Canvas):
    c.rect(20, 26, 82, 58, r=2, fill=PALE)
    c.rect(12, 34, 74, 66, r=2, fill=WHITE)
    c.oval(43, 50, 10, 11)
    c.text(43, 54, "kr", 9)
    c.text(20, 43, "100", 5)
    c.text(66, 63, "100", 5)
    for y in (86, 81, 76):
        c.poly([(60, y - 4), *_arc(74, y, 14, 5, 180, 0), (88, y - 4)], fill=MID)
        c.oval(74, y - 4, 14, 5, fill=PALE if y != 76 else WHITE)
    c.oval(34, 82, 10, 8, fill=PALE)
    c.text(34, 85.5, "5", 8)


def lista(c: Canvas):
    """A sheet with the numbers to ring."""
    c.rect(24, 14, 76, 92, r=2, fill=WHITE)
    c.rect(40, 8, 60, 20, r=2, fill=MID)
    for y, text in ((36, "112"), (50, "1177"), (64, "113 13"), (78, "114 14")):
        c.text(40, y, text, 7.5)
        c.line((54, y - 1), (70, y - 1), w=0.7, color=DEEP)
    c.line((30, 84), (70, 84), w=0.7, color=MID)


# --- Verktyg ----------------------------------------------------------------


def kniv(c: Canvas):
    c.poly([(50, 44), (82, 44), (94, 57), (50, 62)], fill=WHITE)
    c.line((52, 56), (88, 53), w=0.6, color=MID)
    c.rect(46, 41, 51, 66, fill=DEEP)
    c.rect(8, 44, 46, 63, r=7, fill=MID)
    for x in (16, 23, 30, 37):
        c.line((x, 47), (x, 60), w=0.6, color=DEEP)
    c.oval(13, 53, 2, fill=WHITE)


def multiverktyg(c: Canvas):
    """Pliers with the tools folded out of the handles."""
    c.poly([(30, 96), (40, 96), (50, 50), (43, 46)], fill=PALE)  # the two handles
    c.poly([(70, 96), (60, 96), (50, 50), (57, 46)], fill=PALE)
    c.poly([(43, 46), (40, 22), (46, 6), (50, 6), (50, 46)], fill=MID)  # the jaws
    c.poly([(57, 46), (60, 22), (54, 6), (50, 6), (50, 46)], fill=MID)
    for y in (14, 19, 24):
        c.line((46, y), (54, y), w=0.6)
    c.oval(50, 47, 5, fill=WHITE)
    c.oval(50, 47, 1.6, fill=DEEP)
    c.poly([(33, 84), (6, 58), (4, 50), (12, 54), (37, 74)], fill=WHITE)  # a knife blade
    c.line((64, 78), (90, 60), w=2.6)  # a screwdriver
    c.poly([(88, 56), (96, 54), (94, 62)], fill=DEEP)
    c.poly([(66, 88), (92, 82), (93, 87), (67, 93)], fill=WHITE)  # a saw
    for x in range(70, 92, 4):
        c.line((x, 92.2 - (x - 66) * 0.23), (x + 1.5, 95 - (x - 66) * 0.23), w=0.6)


def rep(c: Canvas):
    """A coil of rope, bound in the middle, with an end hanging."""
    for r in (30, 25, 20):
        c.oval(46, 46, r, w=3.4, color=DEEP)
        c.oval(46, 46, r, w=2.0, color=PALE)
        for qx, qy in _arc(46, 46, r, r, 0, 360, 22):
            c.line((qx - 1.6, qy - 1.6), (qx + 1.6, qy + 1.6), w=0.5, color=DEEP)
    c.rect(38, 62, 54, 80, r=2, fill=WHITE)  # the binding
    for y in (66, 70, 74, 78):
        c.line((38, y), (54, y - 2), w=0.7)
    c.poly([(66, 68), (78, 74), (84, 84), (80, 94)], close=False, w=3.4, color=DEEP)
    c.poly([(66, 68), (78, 74), (84, 84), (80, 94)], close=False, w=2.0, color=PALE)
    for dx in (-3, 0, 3):
        c.line((80, 94), (80 + dx, 99), w=0.6)


def presenning(c: Canvas):
    c.rect(12, 36, 88, 88, r=2, fill=PALE)
    c.line((12, 54), (88, 54), w=0.8)
    c.line((12, 71), (88, 71), w=0.8)
    c.poly([(56, 36), (88, 36), (88, 66)], fill=WHITE)  # a corner folded over
    c.oval(80, 44, 3.2, fill=MID)
    c.oval(80, 44, 1.3, fill=WHITE)
    for x in (22, 42):
        c.oval(x, 42, 2.6, fill=WHITE)
    c.poly([(80, 44), (90, 30), (84, 16)], close=False, w=1.2)  # a line through the eyelet


def brandslackare(c: Canvas):
    c.poly([(54, 30), (68, 34), (76, 50), (74, 76)], close=False, w=2.6, color=DEEP)  # the hose
    c.rect(71, 74, 77, 86, fill=DEEP)
    c.poly([(38, 18), (64, 12), (64, 17), (44, 25)], fill=DEEP)
    c.line((46, 27), (64, 25), w=2.0)
    c.rect(43, 24, 53, 34, fill=MID)
    c.oval(36, 28, 4, fill=WHITE)
    c.rect(32, 34, 64, 92, r=8, fill=MID)
    c.rect(36, 50, 60, 78, fill=WHITE)
    c.flame(48, 72, 16, fill=DEEP)


def brandfilt(c: Canvas):
    for x in (36, 58):
        c.rect(x, 72, x + 7, 92, fill=WHITE)
        c.oval(x + 3.5, 94, 3.5, 2.5, fill=DEEP)
    c.rect(24, 10, 76, 74, r=3, fill=MID)
    c.rect(30, 18, 70, 64, r=2, fill=WHITE)
    c.flame(50, 48, 22, fill=DEEP)
    c.text(50, 60, "FILT", 8)


def brandvarnare(c: Canvas):
    for r in (9, 15):
        c.oval(82, 24, r, r, a0=250, a1=340, w=0.9)
    c.poly([(12, 52), *_arc(50, 60, 38, 22, 180, 0), (88, 52)], fill=MID)
    c.oval(50, 52, 38, 22, fill=PALE)
    c.oval(50, 52, 25, 14, w=0.7)
    c.oval(50, 52, 9, 5, fill=MID)
    for a in range(20, 360, 40):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        c.line((50 + 28 * dx, 52 + 16 * dy), (50 + 34 * dx, 52 + 19.5 * dy), w=1.0)
    c.oval(70, 44, 1.8, fill=DEEP)


def konservoppnare(c: Canvas):
    """The opener on its tin: two handles, a cutting wheel and a key to turn."""
    c.cylinder(8, 58, 56, 94, ry=5)
    c.line((8, 72), (56, 72), w=0.6, color=MID)
    c.poly([(50, 44), (94, 30), (96, 37), (52, 52)], fill=MID)  # the handles
    c.poly([(50, 54), (94, 46), (96, 53), (52, 62)], fill=MID)
    c.rect(36, 40, 58, 64, r=4, fill=PALE)  # the head
    c.oval(47, 56, 6.5, fill=WHITE)  # the wheel that cuts
    for qx, qy in _arc(47, 56, 6.5, 6.5, 0, 360, 10):
        c.line((47 + (qx - 47) * 0.6, 56 + (qy - 56) * 0.6), (qx, qy), w=0.5)
    c.line((47, 40), (47, 26), w=2.2)
    c.poly([(47, 26), (30, 16), (30, 26), (47, 30)], fill=WHITE)  # the key's two wings
    c.poly([(47, 26), (64, 16), (64, 26), (47, 30)], fill=WHITE)


# --- Bränsle ----------------------------------------------------------------


def ved(c: Canvas):
    for cx, cy in ((24, 78), (50, 78), (76, 78), (37, 56), (63, 56), (50, 34)):
        c.oval(cx, cy, 13, fill=PALE)
        c.oval(cx, cy, 8, w=0.6)
        c.oval(cx, cy, 3.5, w=0.6)
        c.line((cx, cy), (cx + 9, cy - 9), w=0.7)
    c.line((6, 92), (94, 92), w=0.6, color=MID)


FIGURES = {
    f.__name__: f
    for f in (
        dunk, hink, tablettror, vattenfilter, flaska, burk, pase, kartong, rulle, batteri,
        powerbank, solpanel, ficklampa, pannlampa, lykta, ljus, tandare, filt, sovsack, kok,
        termos, mossa, lada, blister, pillerburk, termometer, sachet, vatservetter, tval, paket,
        radio, visselpipa, karta, kontanter, lista, kniv, multiverktyg, rep, presenning,
        brandslackare, brandfilt, brandvarnare, konservoppnare, ved,
    )
}  # fmt: skip


def known(name: str) -> bool:
    return name.split(":")[0] in FIGURES


def generic(c: Canvas, area: str) -> None:
    """A box with the product area's symbol: for an article nobody has drawn."""
    c.rect(18, 26, 82, 88, r=4, fill=PALE)
    c.line((18, 40), (82, 40), w=0.7)
    c.sym(area, 50, 64, 14)


def draw(page: pymupdf.Page, name: str, x: float, y: float, side: float, area: str = "annat",
         ink=BLACK) -> None:  # fmt: skip
    """The figure ``name`` (``dunk:20``) in the square of ``side`` with its corner at (x, y)."""
    c = Canvas(page, x, y, side, ink)
    what, _, told = name.partition(":")
    if what not in FIGURES:
        generic(c, area)
    elif told:
        FIGURES[what](c, told)
    else:
        FIGURES[what](c)
