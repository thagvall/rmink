"""The pictures of the public site: the films' hands, people and things, as SVG.

Two kinds. A close-up of the table (`bord`): the tablet with a real page, the hand
with the pen in the sleeve of whoever is writing, and a thing or two beside it. It
is put together in HTML from the hands in /hander and the symbols in SPRITE, so one
page picture serves every size. And a scene (`SCENES`): the people at their table, seen from the
front, one SVG file per context.

The shapes are those of promo/*-video/video.html (penHand, person, the kitchen,
the cottage), in the films' own coordinates with the table top at y = 770, so the
site and the films show the same people. The walls are night blue in every scene:
the colour is in the people and the things, and each scene has one yellow detail.
"""

from __future__ import annotations

import base64
from pathlib import Path

INK = "#1d1d1b"
PAPER = "#E8EEF6"
GUL = "#FFD633"
# The part of the films' frame a scene shows: x, y, width, height (4:3).
VIEW = (250, -20, 1100, 825)


def _n(v) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def el(tag: str, inner: str = "", **attrs) -> str:
    """An SVG element. `stroke_width` is written stroke-width, `class_` class."""
    a = "".join(f' {k.rstrip("_").replace("_", "-")}="{_n(v)}"' for k, v in attrs.items() if v is not None)
    return f"<{tag}{a}>{inner}</{tag}>" if inner else f"<{tag}{a}/>"


def rect(x, y, w, h, fill, rx=None, **a) -> str:
    return el("rect", x=x, y=y, width=w, height=h, rx=rx, fill=fill, **a)


def circle(cx, cy, r, fill, **a) -> str:
    return el("circle", cx=cx, cy=cy, r=r, fill=fill, **a)


def path(d, fill="none", **a) -> str:
    return el("path", d=d, fill=fill, **a)


def line(x1, y1, x2, y2, stroke, w, **a) -> str:
    return el("line", x1=x1, y1=y1, x2=x2, y2=y2, stroke=stroke, stroke_width=w, stroke_linecap="round", **a)


# ------------------------------------------------------------------ people


def person(x, *, shirt, skin, hair, style="short", cap=None, vest=None, glasses=False, beard=False,
           collar=None, look=0, parts=False) -> str:  # fmt: skip
    """An adult behind the table, drawn rather than built of circles: a face with a jaw, ears,
    brows, eyes and a nose, a neck with its shadow, and shoulders with arms. `look` moves the
    features to the left. style: short, long, bun or bald. cap: "cap" or "beanie".
    vest: (colour, stripes).

    With `parts` the drawing holds every optional piece, each in a group named by data-opt, the
    head in a group of class head and the features in one of class face: the form the films
    read (see film_shapes), where a person is put together and moved by script."""
    dark = {"stroke": "#000", "stroke_linecap": "round", "fill": "none"}

    def opt(name: str, on, inner: str) -> str:
        if parts:
            return f'<g data-opt="{name}">{inner}</g>'
        return inner if on else ""

    body = opt("bun", style == "bun", (
        circle(x + 8, 286, 38, hair) + path(f"M{x - 14} 262 q24 -14 46 4", stroke_width=4, stroke_opacity=.14, **dark)
    ))  # fmt: skip
    # shoulders and arms
    body += path(
        f"M{x - 168} 780 C{x - 172} 650 {x - 156} 566 {x - 96} 534 C{x - 62} 518 {x - 42} 514 {x - 30} 506 "
        f"L{x + 30} 506 C{x + 42} 514 {x + 62} 518 {x + 96} 534 C{x + 156} 566 {x + 172} 650 {x + 168} 780Z", shirt)  # fmt: skip
    body += path(f"M{x - 106} 780 C{x - 112} 706 {x - 106} 650 {x - 94} 616 M{x + 106} 780 C{x + 112} 706 {x + 106} 650 {x + 94} 616",
                 stroke_width=5, stroke_opacity=.16, **dark)  # fmt: skip
    body += path(f"M{x + 60} 524 C{x + 130} 548 {x + 160} 620 {x + 162} 780 L{x + 168} 780 C{x + 172} 650 {x + 156} 566 {x + 96} 534Z",
                 "#000", opacity=.1)  # fmt: skip
    body += opt("collar", collar, path(f"M{x - 40} 506 L{x} 604 L{x + 40} 506 C{x + 14} 498 {x - 14} 498 {x - 40} 506Z", collar or "none"))
    v = vest or ("none", "none")
    body += opt("vest", vest, (
        path(f"M{x - 118} 780 C{x - 110} 620 {x - 70} 530 {x - 34} 510 L{x} 610 L{x + 34} 510 "
             f"C{x + 74} 530 {x + 118} 620 {x + 124} 780Z", v[0])
        + "".join(rect(x - 122, y, 248, 15, v[1]) for y in (670, 730))
    ))  # fmt: skip
    body += opt("long", style == "long", (
        path(f"M{x - 88} 392 C{x - 100} 286 {x - 36} 272 {x + 6} 274 C{x + 72} 274 {x + 100} 330 {x + 88} 396 "
             f"L{x + 102} 552 C{x + 76} 574 {x + 46} 564 {x + 42} 520 L{x - 42} 520 C{x - 46} 564 {x - 76} 574 "
             f"{x - 102} 552Z", hair)
        + path(f"M{x - 84} 430 q-6 60 -4 108 M{x + 84} 430 q6 60 4 108", stroke_width=4, stroke_opacity=.14, **dark)
    ))  # fmt: skip
    # neck, with the shadow of the chin
    body += path(f"M{x - 29} 440 L{x - 31} 512 Q{x} 548 {x + 31} 512 L{x + 29} 440Z", skin)
    body += path(f"M{x - 30} 468 Q{x} 514 {x + 30} 468 L{x + 30} 452 L{x - 30} 452Z", "#000", opacity=.14)

    # ears, then the head with a jaw
    head = "".join(el("ellipse", cx=x + dx, cy=396, rx=11, ry=19, fill=skin) for dx in (-75, 75))
    head += "".join(path(f"M{x + dx} 386 q{-4 * sg} 10 0 20", stroke_width=3, stroke_opacity=.16, **dark) for dx, sg in ((-76, -1), (76, 1)))
    head += path(
        f"M{x - 74} 372 C{x - 78} 300 {x - 40} 290 {x} 290 C{x + 40} 290 {x + 78} 300 {x + 74} 372 "
        f"C{x + 74} 422 {x + 56} 464 {x + 28} 480 C{x + 10} 490 {x - 10} 490 {x - 28} 480 "
        f"C{x - 56} 464 {x - 74} 422 {x - 74} 372Z", skin)  # fmt: skip
    # the side of the face away from the light
    head += path(f"M{x + 74} 372 C{x + 74} 422 {x + 56} 464 {x + 28} 480 C{x + 50} 452 {x + 58} 410 {x + 56} 350Z", "#000", opacity=.07)
    head += opt("hair", style != "bald", (
        path(f"M{x - 78} 386 C{x - 92} 298 {x - 50} 264 {x + 4} 266 C{x + 64} 266 {x + 94} 310 {x + 78} 388 "
             f"C{x + 72} 350 {x + 56} 328 {x + 30} 320 C{x - 8} 334 {x - 46} 330 {x - 60} 316 "
             f"C{x - 70} 338 {x - 74} 360 {x - 78} 386Z", hair)
        + path(f"M{x - 40} 286 q30 -14 62 -4 M{x - 56} 304 q40 -22 96 -6 M{x + 52} 300 q16 20 18 44",
               stroke_width=4, stroke_opacity=.14, **dark)
    ))  # fmt: skip
    head += opt("cap", cap == "cap", (
        path(f"M{x - 82} 366 C{x - 82} 270 {x + 82} 270 {x + 82} 366Z", "#2f4258")
        + path(f"M{x - 112} 372 C{x - 60} 352 {x} 356 {x + 40} 366 L{x + 40} 378 C{x - 10} 368 {x - 70} 372 "
               f"{x - 112} 384Z", "#22303f")
    ))  # fmt: skip
    head += opt("beanie", cap == "beanie", (
        path(f"M{x - 84} 370 C{x - 90} 252 {x + 90} 252 {x + 84} 370Z", "#27382c")
        + rect(x - 86, 344, 172, 32, "#31473a", rx=12)
        + path("".join(f"M{x + dx} 350 v20 " for dx in range(-66, 80, 22)), stroke_width=3, stroke_opacity=.2, **dark)
    ))  # fmt: skip
    ex = x - look
    head += opt("beard", beard, path(
        f"M{x - 73} 404 C{x - 70} 472 {x - 30} 498 {x} 498 C{x + 30} 498 {x + 70} 472 {x + 73} 404 "
        f"C{x + 60} 436 {x + 40} 446 {x} 444 C{x - 40} 446 {x - 60} 436 {x - 73} 404Z", hair))  # fmt: skip
    head += opt("nobeard", not beard, "".join(circle(x + dx - look / 3, 432, 15, "#e8866f", opacity=.22) for dx in (-44, 44)))

    # the features: mouth, brows, eyes and nose
    face = opt("beard", beard, path(f"M{ex - 18} 458 q18 11 36 0", stroke="#fff", stroke_opacity=.8, stroke_width=5, stroke_linecap="round"))
    face += opt("nobeard", not beard, (
        path(f"M{ex - 21} 454 q21 13 42 0", stroke="#8f4a3a", stroke_width=5, stroke_linecap="round")
        + path(f"M{ex - 10} 469 q10 4 20 0", stroke_width=3, stroke_opacity=.12, **dark)
    ))  # fmt: skip
    face += path(f"M{ex - 45} 377 q15 -10 30 -3 M{ex + 15} 374 q15 -7 30 3", stroke_width=5, stroke_opacity=.62, **dark)
    for dx in (-30, 30):
        face += el("ellipse", cx=ex + dx, cy=399, rx=11, ry=7.5, fill="#fff", class_="white")
        face += circle(ex + dx - look / 3, 399, 6, INK, class_="iris")
        face += path(f"M{ex + dx - 12} 396 q12 -9 24 0", stroke_width=3, stroke_opacity=.5, **dark)
    face += path(f"M{ex - 2} 406 C{ex - 7} 424 {ex - 13} 430 {ex - 10} 437 q10 6 20 0", stroke_width=4, stroke_opacity=.24, **dark)
    face += opt("glasses", glasses, (
        "".join(circle(ex + dx, 399, 23, "none", stroke=INK, stroke_width=5) for dx in (-30, 30))
        + line(ex - 7, 398, ex + 7, 398, INK, 5)
    ))  # fmt: skip
    if parts:
        return f'{body}<g class="head">{head}<g class="face">{face}</g></g>'
    return body + head + face


def child(x, *, shirt="#d8533f", stripes="#f4ecdd", skin="#f0c3a0", hair="#a8672f") -> str:
    """Alva in the homework film: smaller, a striped jumper and a ponytail, looking to the right."""
    jumper = f"M{x - 122} 780 C{x - 122} 620 {x - 72} 560 {x} 560 C{x + 78} 560 {x + 128} 620 {x + 134} 780Z"
    p = [path(jumper, shirt), f'<clipPath id="jumper">{path(jumper, None)}</clipPath>']
    p += [path(f"M{x - 130} {y} H{x + 140}", stroke=stripes, stroke_width=18, clip_path="url(#jumper)") for y in (620, 672, 724)]
    p.append(path(f"M{x - 82} 420 C{x - 152} 430 {x - 164} 520 {x - 126} 548 C{x - 106} 500 {x - 102} 470 {x - 72} 450Z", hair))
    p.append(rect(x - 20, 500, 40, 74, skin, rx=16))
    p.append(circle(x, 450, 76, skin))
    p.append(path(
        f"M{x - 76} 456 C{x - 86} 370 {x - 20} 358 {x + 8} 360 C{x + 66} 360 {x + 84} 410 {x + 76} 452 "
        f"C{x + 58} 416 {x + 24} 402 {x - 12} 410 C{x - 40} 416 {x - 58} 430 {x - 76} 456Z", hair))  # fmt: skip
    for dx in (-18, 36):
        p.append(el("ellipse", cx=x + dx, cy=458, rx=10, ry=7.5, fill="#fff"))
        p.append(circle(x + dx + 2, 458, 6, INK))
    p.append(path(f"M{x - 31} 440 q13 -8 25 -2 M{x + 24} 438 q13 -6 25 3", stroke="#000", stroke_opacity=.5, stroke_width=4, stroke_linecap="round"))
    p.append(path(f"M{x + 12} 464 q6 12 2 18 q6 4 12 0", stroke="#000", stroke_opacity=.22, stroke_width=4, stroke_linecap="round"))
    p.append(path(f"M{x - 78} 780 C{x - 84} 720 {x - 78} 676 {x - 68} 650 M{x + 90} 780 C{x + 96} 720 {x + 90} 676 {x + 80} 650",
                  stroke="#000", stroke_opacity=.16, stroke_width=5, stroke_linecap="round"))  # fmt: skip
    p.append(path(f"M{x - 8} 490 q20 16 38 0", stroke="#a3483c", stroke_width=5, stroke_linecap="round"))
    p += [circle(x + dx, 482, 12, "#e8866f", opacity=.5) for dx in (-36, 54)]
    return "".join(p)


# ------------------------------------------------------------------ the room and the table

DEFS = (
    "<defs>"
    '<radialGradient id="pool"><stop offset="0" stop-color="#7FA8DE" stop-opacity=".26"/>'
    '<stop offset=".55" stop-color="#3A6DB5" stop-opacity=".1"/><stop offset="1" stop-color="#0E1A2B" stop-opacity="0"/></radialGradient>'
    '<linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1d2a55"/>'
    '<stop offset=".65" stop-color="#6a4a7a"/><stop offset="1" stop-color="#e78f63"/></linearGradient>'
    '<linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffd089" stop-opacity=".5"/>'
    '<stop offset="1" stop-color="#ffd089" stop-opacity="0"/></linearGradient>'
    '<radialGradient id="glow"><stop offset="0" stop-color="#FFD633" stop-opacity=".5"/>'
    '<stop offset="1" stop-color="#FFD633" stop-opacity="0"/></radialGradient>'
    "</defs>"
)


def wall(lines: str = "") -> str:
    x, y, w, h = VIEW
    return rect(x, y, w, h, "#14233a") + lines + el("ellipse", cx=800, cy=430, rx=640, ry=520, fill="url(#pool)")


def table() -> str:
    x, _, w, _ = VIEW
    return rect(x, 770, w, 13, "#516b93") + rect(x, 783, w, 30, "#2a3c5b")


def mug(x, color="#f1eee6") -> str:
    return path(f"M{x} 762 h46 v-34 h-46Z", color) + path(f"M{x + 46} 736 q22 0 22 12 q0 12 -22 10", stroke=color, stroke_width=6)


def slab(x) -> str:
    """The tablet lying on the table, seen from the side."""
    return rect(x, 756, 236, 16, "#d6d4ce", rx=4) + rect(x, 768, 236, 4, "#55575b")


def _svg(body: str, title: str) -> str:
    x, y, w, h = VIEW
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w}" height="{h}">'
        f"<title>{title}</title>{DEFS}{body}</svg>\n"
    )


# ------------------------------------------------------------------ the eight scenes


def kok() -> str:
    """The kitchen of the homework film: Alva with the tablet, her father beside her."""
    panels = "".join(line(x, -20, x, 770, "#1b2f4e", 3) for x in range(290, 1350, 90))
    shelf = rect(300, 230, 330, 14, "#3d5478", rx=3) + "".join(
        rect(x, 230 - h, 28, h, c, rx=2) for x, h, c in [(320, 88, "#d8533f"), (352, 104, "#3f6fd8"), (384, 78, "#e9b949"), (412, 96, "#5fa777")]
    )  # fmt: skip
    plant = path("M520 230 q-6 -56 30 -60 q36 4 30 60Z", "#efe9dc") + path(
        "M550 170 q-24 -40 -44 -36 M550 170 q2 -44 22 -50", stroke="#5fa777", stroke_width=6, stroke_linecap="round")  # fmt: skip
    clock = (
        circle(1235, 190, 62, PAPER, stroke="#3d5478", stroke_width=8)
        + line(1235, 190, 1235, 150, INK, 6) + line(1235, 190, 1262, 208, INK, 6)
    )  # fmt: skip
    lamp = (
        line(960, -20, 960, 190, "#0b1524", 5)
        + path("M860 270 L520 800 L1400 800 L1060 270Z", "url(#cone)", opacity=.3)
        + path("M860 270 C872 200 920 186 960 186 C1000 186 1048 200 1060 270Z", "#e9b949")
        + el("ellipse", cx=960, cy=270, rx=100, ry=12, fill="#fff3cf")
    )
    laptop = rect(1096, 650, 190, 122, "#25262a", rx=8) + rect(1106, 660, 170, 102, "#dfe8ff") + rect(1076, 768, 232, 10, "#35363b", rx=4)
    body = (
        wall(panels) + shelf + plant + clock + lamp
        + person(1140, shirt="#1F4E8C", skin="#e7b48f", hair="#4a3226", glasses=True, beard=True, look=6)
        + child(712) + table() + slab(842) + laptop + mug(640, "#d8533f")
    )  # fmt: skip
    return _svg(body, "Alva gör läxan vid köksbordet")


def stuga() -> str:
    """The cottage of the sauna film: Stefan and the carpenter over the drawing."""
    logs = "".join(
        rect(250, y, 1100, 58, "#1b2d4a" if i % 2 else "#172741", rx=22)
        + path(f"M250 {y + 18} C560 {y + 12} 900 {y + 26} 1350 {y + 16}", stroke="#22375a", stroke_width=2, opacity=.7)
        for i, y in enumerate(range(-20, 770, 62))
    )
    trees = "".join(
        path(f"M{x} {436 - h} L{x + 34} 440 H{x - 34}Z", "#1f3226") for x, h in [(1076, 150), (1124, 200), (1176, 160), (1232, 215), (1284, 170)]
    )  # fmt: skip
    window = (
        rect(1030, 100, 300, 400, "#e7dcc6") + rect(1048, 118, 264, 364, "url(#dusk)") + rect(1048, 424, 264, 58, "#3b4a35")
        + trees + rect(1174, 118, 12, 364, "#e7dcc6") + rect(1048, 294, 264, 12, "#e7dcc6")
    )  # fmt: skip
    wood = "".join(
        circle(x, y, 27, "#b98a5a") + circle(x, y, 14, "none", stroke="#8c6239", stroke_width=3)
        for x, y in [(300, 742), (356, 742), (412, 742), (328, 692), (384, 692), (356, 642)]
    )
    rule = path("M1040 766 l64 -34 l64 34 l52 -28", stroke="#e9b949", stroke_width=11, stroke_linejoin="miter", stroke_linecap="round")
    body = (
        wall(logs) + window + wood
        + person(600, shirt="#4f7a5a", skin="#e7b48f", hair="#6b6a68", look=-8)
        + person(900, shirt="#3b5068", skin="#d9a57f", hair="#3b2a1e", cap="cap", vest=("#e8792b", "#f6e6a6"), look=10)
        + table() + slab(632) + mug(470) + rule
    )  # fmt: skip
    return _svg(body, "Stefan och snickaren i stugan")


def kontor() -> str:
    """Planning the week: a wall calendar, the tablet and the phone."""
    cells = "".join(
        rect(352 + c * 35, 196 + r * 44, 27, 34, GUL if (r, c) == (2, 0) else "#0F2240" if (r, c) in {(1, 3), (3, 4)} else "#C9D8EC", rx=3)
        for r in range(5) for c in range(7)
    )  # fmt: skip
    calendar = rect(330, 110, 280, 320, PAPER, rx=6) + rect(330, 110, 280, 62, "#1F4E8C", rx=6) + rect(330, 150, 280, 22, "#1F4E8C") + cells
    blinds = rect(1040, 80, 290, 410, "#2A3A52", rx=4) + rect(1054, 94, 262, 382, "#24456E") + "".join(
        line(1056, y, 1314, y, "#3A6DB5", 5) for y in range(112, 470, 26)
    )
    phone = rect(1012, 660, 64, 106, "#1b1c1f", rx=11) + rect(1018, 668, 52, 90, "#dfe8ff", rx=5) + "".join(
        rect(1024, y, 40, h, "#2b5fd9", rx=3) for y, h in [(690, 12), (708, 22), (736, 12)]
    )
    body = (
        wall() + calendar + blinds
        + person(820, shirt="#1F4E8C", skin="#d9a57f", hair="#3b2a1e", style="long", collar="#3A6DB5")
        + table() + slab(702) + phone + mug(520)
    )  # fmt: skip
    return _svg(body, "Veckan planeras vid skrivbordet")


def mote() -> str:
    """A consultant and a client over the tablet, a radar on the whiteboard behind them."""
    import math

    cx, cy = 790, 212
    spoke = [(math.sin(i * math.tau / 5), -math.cos(i * math.tau / 5)) for i in range(5)]
    ring = lambda r: "M" + " L".join(f"{cx + r * a:.0f} {cy + r * b:.0f}" for a, b in spoke) + "Z"  # noqa: E731
    radar = (
        "".join(path(ring(r), stroke="#9DAEC4", stroke_width=2) for r in (42, 84, 126))
        + "".join(line(cx, cy, cx + 126 * a, cy + 126 * b, "#9DAEC4", 2) for a, b in spoke)
        + path("M" + " L".join(f"{cx + r * a:.0f} {cy + r * b:.0f}" for r, (a, b) in zip((70, 100, 48, 88, 60), spoke, strict=True)) + "Z",
               "#1F4E8C", fill_opacity=.22, stroke="#1F4E8C", stroke_width=5, stroke_linejoin="round")
    )  # fmt: skip
    board = (
        rect(500, 40, 600, 350, "#EEF2F7", rx=6, stroke="#9DAEC4", stroke_width=6) + radar
        + rect(1004, 70, 62, 62, GUL, transform="rotate(5 1035 101)") + rect(1010, 152, 62, 62, "#C9D8EC", transform="rotate(-4 1041 183)")
    )  # fmt: skip
    body = (
        wall() + board
        + person(540, shirt="#59647a", skin="#f0c3a0", hair="#c58b4e", style="bun", glasses=True, collar="#f1eee6", look=-10)
        + person(1060, shirt="#2f7d7a", skin="#b07d56", hair="#1d1d1b", look=10)
        + table() + slab(682) + mug(404) + mug(1190)
    )  # fmt: skip
    return _svg(body, "Konsult och kund i ett möte")


def karta() -> str:
    """Someone at a wall map, with a route and the places marked on it."""
    water = path("M300 250 C420 230 470 300 600 290 C760 276 820 360 1020 340 L1020 430 L300 430Z", "#C9D8EC")
    roads = "".join(
        path(d, stroke="#aab4c2", stroke_width=w, stroke_linecap="round")
        for d, w in [("M300 120 L1020 180", 10), ("M420 30 L520 300", 8), ("M700 30 L660 330", 8), ("M860 30 L900 340", 8),
                     ("M300 210 L700 236 L1020 262", 6), ("M560 70 L960 100", 6)]
    )  # fmt: skip
    blocks = "".join(
        rect(x, y, w, h, "#cdd5df", rx=2) for x, y, w, h in [(340, 60, 54, 40), (552, 108, 96, 56), (730, 54, 100, 44), (740, 196, 110, 46),
                                                             (914, 66, 80, 40), (332, 150, 70, 44), (930, 204, 70, 40)]
    )  # fmt: skip
    route = path("M470 196 L560 200 L590 156 L700 162 L716 104 L870 112", stroke="#0F2240", stroke_width=8, stroke_linejoin="round", stroke_linecap="round")
    marks = (
        circle(470, 196, 17, "#0F2240") + circle(870, 112, 19, GUL, stroke="#0F2240", stroke_width=5)
        + "".join(rect(x, y, 22, 22, "#0F2240", rx=2) for x, y in [(604, 232), (790, 150), (640, 80)])
    )  # fmt: skip
    wallmap = rect(300, 30, 720, 400, "#E4EAF1", rx=4) + water + roads + blocks + route + marks + circle(326, 52, 8, "#d8533f") + circle(994, 52, 8, "#d8533f")
    thermos = rect(430, 668, 50, 104, "#2f7d7a", rx=9) + rect(436, 650, 38, 26, "#c9d0d8", rx=6)
    body = (
        wall() + wallmap
        + person(1140, shirt="#3f5f45", skin="#e7b48f", hair="#6a4a2f", cap="beanie", collar="#2c4433", look=14)
        + table() + slab(700) + thermos + mug(540)
    )  # fmt: skip
    return _svg(body, "Vid kartan, med en väg och platser utmärkta")


def atelje() -> str:
    """The studio: a head on the easel, a plaster bust on the shelf, pencils in a jar."""
    easel = (
        line(480, 40, 380, 790, "#8a6a45", 14) + line(480, 40, 580, 790, "#8a6a45", 14) + rect(300, 506, 360, 16, "#8a6a45", rx=4)
        + rect(322, 96, 316, 410, "#f4f1ea", rx=3)
        + path("M410 250 C404 170 470 136 520 150 C580 166 590 240 572 300 C562 346 530 384 494 386 C454 386 418 330 410 250Z",
               stroke=INK, stroke_width=5)  # fmt: skip
        + path("M470 380 L466 440 M528 372 L540 440", stroke=INK, stroke_width=5, stroke_linecap="round")
        + path("M520 152 C580 166 590 240 572 300 C562 346 530 384 494 386 C536 330 548 230 520 152Z", "#b9b6ad", opacity=.7)
        + path("M436 262 q16 -10 30 0 M500 262 q16 -10 30 0 M470 330 q14 8 28 0", stroke=INK, stroke_width=4, stroke_linecap="round")
    )
    bust = (
        rect(1010, 250, 300, 14, "#3d5478", rx=3)
        + path("M1066 250 L1066 226 L1090 212 L1090 190 C1052 176 1046 96 1104 88 C1166 82 1172 168 1130 190 L1130 212 L1154 226 L1154 250Z", "#e6e2d8")
        + path("M1104 88 C1166 82 1172 168 1130 190 C1150 150 1142 104 1104 88Z", "#c9c5ba")
        + rect(1220, 176, 56, 74, "#59647a", rx=6)
        + "".join(line(x, 178, x2, 104, c, 7) for x, x2, c in [(1236, 1224, "#e6e2d8"), (1248, 1250, "#b98a5a"), (1262, 1278, "#e6e2d8")])
    )  # fmt: skip
    jar = rect(1150, 696, 62, 76, "#3d5478", rx=6) + "".join(
        line(x, 700, x2, 610, c, 9) for x, x2, c in [(1164, 1150, "#e6e2d8"), (1181, 1184, GUL), (1198, 1216, "#b98a5a")]
    )
    body = (
        wall() + easel + bust
        + person(850, shirt="#2b2f3a", skin="#f0c3a0", hair="#8f4a3a", style="bun", collar="#3a3f4d", look=12)
        + table() + slab(712) + jar
    )  # fmt: skip
    return _svg(body, "I ateljén, med ett huvud på staffliet")


def trygg() -> str:
    """A trygghetspunkt: the coordinator and a neighbour in front of the shared stores."""
    shelves = "".join(rect(x, 20, 14, 750, "#3d5478") for x in (296, 960)) + "".join(rect(296, y, 678, 12, "#3d5478") for y in (170, 330, 490))
    boxes = "".join(rect(x, 170 - h, w, h, "#b98a5a", rx=3) + line(x + w / 2, 170 - h, x + w / 2, 170 - h + 26, "#8c6239", 4) for x, w, h in [(326, 110, 84), (448, 96, 62)])
    aid = rect(590, 92, 110, 78, "#3f8f5f", rx=6) + rect(636, 108, 18, 46, "#fff") + rect(622, 122, 46, 18, "#fff")
    rolls = "".join(circle(x, 142, 28, "#59647a") + circle(x, 142, 10, "#3a4354") for x in (780, 842, 904))
    cans = "".join(
        rect(x, 220, 84, 110, "#3A6DB5", rx=10) + rect(x + 52, 206, 22, 18, "#C9D8EC", rx=3) + rect(x + 12, 232, 34, 12, "#24456E", rx=5)
        for x in (330, 434, 538)
    )
    gas = rect(720, 232, 60, 98, "#c9d0d8", rx=24) + rect(738, 214, 24, 22, "#8f98a6", rx=4) + rect(820, 232, 60, 98, "#c9d0d8", rx=24) + rect(838, 214, 24, 22, "#8f98a6", rx=4)
    tins = "".join(rect(x, 436, 44, 54, c, rx=5) for x, c in [(330, "#c9d0d8"), (384, "#d8533f"), (438, "#c9d0d8"), (492, "#e9b949"), (546, "#c9d0d8")])
    lantern = (
        circle(934, 716, 150, "url(#glow)") + rect(908, 690, 52, 82, "#2f3640", rx=6) + rect(915, 704, 38, 46, "#ffe08a", rx=4)
        + path("M916 690 C916 656 952 656 952 690", stroke="#2f3640", stroke_width=6)
    )  # fmt: skip
    body = (
        wall() + shelves + boxes + aid + rolls + cans + gas + tins
        + person(620, shirt="#a8503f", skin="#f0c3a0", hair="#b9b3a8", style="long", look=-10)
        + person(1110, shirt="#3b4a3a", skin="#d9a57f", hair="#3b2a1e", vest=("#5C6B4A", "#e8e2d2"), look=10)
        + table() + slab(646) + lantern
    )  # fmt: skip
    return _svg(body, "Samordnaren och en granne vid trygghetspunktens förråd")


def arkitekt() -> str:
    """An architecture model on the screen: boxes, relations and one of them in focus."""
    nodes = [(350, 160, 150, 58), (540, 160, 150, 58), (730, 160, 150, 58), (392, 290, 150, 58), (632, 290, 150, 58), (500, 414, 170, 58)]
    box = lambda i, fill: rect(*nodes[i], fill, rx=4, stroke="#9DAEC4", stroke_width=3)  # noqa: E731
    mid = lambda i: (nodes[i][0] + nodes[i][2] / 2, nodes[i][1] + nodes[i][3] / 2)  # noqa: E731
    links = "".join(line(*mid(a), *mid(b), "#9DAEC4", 3) for a, b in [(0, 3), (1, 3), (1, 4), (2, 4), (3, 5), (4, 5)])
    screen = (
        rect(300, 110, 640, 420, "#0b1524", rx=14) + rect(318, 128, 604, 384, "#16335f") + links
        + "".join(box(i, "#1F4E8C") for i in (0, 1, 2, 3, 5)) + box(4, GUL)
        + "".join(rect(n[0] + 14, n[1] + 18, n[2] * .5, 8, "#0F2240" if i == 4 else "#C9D8EC", rx=4) for i, n in enumerate(nodes))
        + rect(596, 530, 48, 228, "#0b1524") + rect(520, 754, 200, 16, "#0b1524", rx=5)
    )  # fmt: skip
    body = (
        wall() + screen
        + person(1120, shirt="#24456E", skin="#e7b48f", hair="#b9b3a8", glasses=True, collar="#C9D8EC", look=14)
        + table() + slab(820) + mug(1230)
    )  # fmt: skip
    return _svg(body, "En arkitekturmodell på skärmen")


SCENES = {
    "skola": kok, "bygg": stuga, "kalender": kontor, "konsult": mote,
    "karta": karta, "konst": atelje, "beredskap": trygg, "sigurd": arkitekt,
}  # fmt: skip


# ------------------------------------------------------------------ the table, seen from above

# The drawn hands below are only in shapes.js now: the site and the films show pictures of posed
# hands (HANDS, promo/hander.js). Their origin is the point that touches.
def _pen_hand() -> str:
    """A right hand writing, seen from above, with the pen tip at 0,0. The forearm comes in from
    the lower right; the pen lies back over the hand between the thumb and the forefinger, as it
    does when someone writes. Sleeve, cuff and skin take their colours from the picture."""
    skin = {"style": "stroke:var(--skin)", "stroke_linecap": "round", "stroke_linejoin": "round"}
    shade = {"stroke": "#000", "stroke_linecap": "round"}
    sleeve = (
        path("M196 180 L1100 1084", style="stroke:var(--sleeve)", stroke_width=112, stroke_linecap="butt")
        # the side away from the light, and two folds
        + path("M160 216 L1064 1120", stroke_width=36, stroke_opacity=.2, **shade)
        + path("M300 250 q-34 6 -52 38 M430 372 q-40 4 -62 44", stroke_width=5, stroke_opacity=.22, **shade)
        + path("M157 219 L235 141", style="stroke:var(--cuff)", stroke_width=30, stroke_linecap="butt")
    )
    hand = (
        # wrist and the back of the hand
        path("M176 160 L132 96", stroke_width=84, **skin)
        + el("path", d="M92 66 C96 30 132 -6 168 2 C196 10 204 56 190 96 C178 132 150 150 122 138 C96 126 88 96 92 66Z",
             style="fill:var(--skin)")
        # the three fingers that are curled under: only their knuckles show
        + path("M162 14 L146 -8", stroke_width=24, **skin)
        + path("M142 22 L120 -4", stroke_width=27, **skin)
        + path("M120 36 L94 8", stroke_width=28, **skin)
        + path("M150 2 q-10 8 -8 20 M127 8 q-11 9 -9 22 M103 22 q-11 9 -8 22", stroke_width=3, stroke_opacity=.16, **shade)
        + path("M118 140 C150 150 180 130 192 92", stroke_width=14, stroke_opacity=.1, **shade)
    )
    pen = (
        # a marker: grey barrel with a light edge, darker grip and a short dark tip
        line(20, 8.5, 176, 74.5, "#55585d", 15)
        + line(22, 5.5, 174, 69.8, "#8b8f95", 3, opacity=.8)
        + path("M22 9.3 L46 19.5", stroke="#3a3c40", stroke_width=15)
        + path("M0 0 L21.5 1.5 L15.5 15.5Z", "#2a2b2e")
    )
    fingers = (
        # the thumb, from below
        path("M134 116 C108 96 80 70 54 42", stroke_width=32, **skin)
        + path("M96 92 q10 -4 14 -14", stroke_width=3, stroke_opacity=.16, **shade)
        + el("path", d="M46 36 q10 -8 20 2 q-2 12 -12 12 q-8 -4 -8 -14Z", fill="#fff", opacity=.28)
        # the forefinger, along the pen from above
        + path("M106 48 C88 26 62 6 32 -3", stroke_width=27, **skin)
        + path("M74 4 q-6 10 -2 20", stroke_width=3, stroke_opacity=.16, **shade)
        + el("path", d="M22 -8 q10 -9 22 -2 q0 12 -10 15 q-10 -2 -12 -13Z", fill="#fff", opacity=.28)
    )
    return sleeve + hand + pen + fingers


def _finger_hand() -> str:
    """A right hand pointing, seen from above, with the fingertip at 0,0: the forefinger out,
    the others curled and the thumb tucked in. Drawn as _pen_hand is, for the films, where a
    hand taps and presses."""
    skin = {"style": "stroke:var(--skin)", "stroke_linecap": "round", "stroke_linejoin": "round"}
    shade = {"stroke": "#000", "stroke_linecap": "round"}
    return (
        path("M214 216 L1100 1102", style="stroke:var(--sleeve)", stroke_width=112, stroke_linecap="butt")
        + path("M178 252 L1064 1138", stroke_width=36, stroke_opacity=.2, **shade)
        + path("M318 286 q-34 6 -52 38 M448 408 q-40 4 -62 44", stroke_width=5, stroke_opacity=.22, **shade)
        + path("M175 255 L253 177", style="stroke:var(--cuff)", stroke_width=30, stroke_linecap="butt")
        + path("M194 196 L150 132", stroke_width=84, **skin)
        + el("path", d="M96 108 C100 72 140 40 178 46 C208 54 218 96 206 134 C194 170 166 186 138 176 C110 164 92 138 96 108Z",
             style="fill:var(--skin)")
        + path("M178 54 L164 34", stroke_width=24, **skin)
        + path("M158 58 L138 34", stroke_width=27, **skin)
        + path("M136 70 L112 44", stroke_width=28, **skin)
        + path("M166 42 q-10 8 -8 20 M144 46 q-11 9 -9 22 M120 58 q-11 9 -8 22", stroke_width=3, stroke_opacity=.16, **shade)
        + path("M134 178 C166 188 196 168 208 130", stroke_width=14, stroke_opacity=.1, **shade)
        # the thumb, tucked under
        + path("M146 156 C122 146 104 128 98 108", stroke_width=30, **skin)
        # the forefinger
        + path("M112 98 C84 72 44 34 11 10", stroke_width=27, **skin)
        + path("M70 46 q-10 8 -8 20 M94 70 q-10 8 -8 20", stroke_width=3, stroke_opacity=.16, **shade)
        + el("path", d="M2 6 q6 -12 20 -8 q4 12 -4 20 q-12 0 -16 -12Z", fill="#fff", opacity=.28)
    )  # fmt: skip


def film_shapes() -> str:
    """promo/shapes.js: the hands and the people as the films use them. A film page loads the
    file and calls RminkShapes(group), where group(parent) is its own way to make a <g>."""
    import json
    import re

    var = {k: f"var(--{k})" for k in ("shirt", "skin", "hair", "collar", "vest", "vest2")}
    people = person(0, shirt=var["shirt"], skin=var["skin"], hair=var["hair"], collar=var["collar"],
                    vest=(var["vest"], var["vest2"]), parts=True)  # fmt: skip
    # A colour that comes from a variable has to be a style, not an attribute.
    people = re.sub(r'fill="(var\(--[a-z0-9]+\))"', r'style="fill:\1"', people)
    return f"""// Written by promo/site/build.py from promo/site/scenes.py. Do not edit: change scenes.py and
// run the build. The shapes are the same as on the website.
const RminkShapes = (group) => {{
  const PEN = {json.dumps(_pen_hand())};
  const FINGER = {json.dumps(_finger_hand())};
  const PERSON = {json.dumps(people)};
  const hand = (markup) => (parent, sleeve, cuff, skin) => {{
    const g = group(parent);
    g.setAttribute("style", `--sleeve:${{sleeve}};--cuff:${{cuff}};--skin:${{skin}}`);
    g.innerHTML = markup;
    return g;
  }};
  return {{
    // The origin of a hand is the point that touches: the pen tip or the fingertip.
    penHand: hand(PEN),
    fingerHand: hand(FINGER),
    // o: shirt, skin, hair, style (short, long, bun, bald), cap ("cap", "beanie"), vest ([colour, stripes]),
    // collar (colour), glasses, beard, look. Returns the group, the head, turn(degrees) and blink(closed).
    person(parent, x, o) {{
      const g = group(parent);
      const vest = Array.isArray(o.vest) ? o.vest : ["#e8792b", "#f6e6a6"];
      g.setAttribute("transform", `translate(${{x}} 0)`);
      g.setAttribute("style", `--shirt:${{o.shirt}};--skin:${{o.skin}};--hair:${{o.hair}};--collar:${{o.collar || "none"}};--vest:${{vest[0]}};--vest2:${{vest[1]}}`);
      g.innerHTML = PERSON;
      const style = o.style || "short";
      const on = new Set([style === "bald" ? "" : "hair", style, o.cap === true ? "cap" : o.cap, o.vest && "vest",
        o.collar && "collar", o.glasses && "glasses", o.beard ? "beard" : "nobeard"]);
      for (const e of g.querySelectorAll("[data-opt]")) if (!on.has(e.dataset.opt)) e.remove();
      const head = g.querySelector(".head");
      g.querySelector(".face").setAttribute("transform", `translate(${{-(o.look || 0)}} 0)`);
      const whites = [...g.querySelectorAll(".white")], irises = [...g.querySelectorAll(".iris")];
      return {{
        g, head, x,
        turn: (degrees) => head.setAttribute("transform", `rotate(${{degrees}} 0 460)`),
        blink: (closed) => {{
          for (const e of whites) e.setAttribute("ry", closed ? 1 : 7.5);
          for (const e of irises) e.setAttribute("r", closed ? 1.5 : 6);
        }},
      }};
    }},
  }};
}};
"""


def _symbol(name: str, box: tuple, body: str) -> str:
    return f'<symbol id="{name}" viewBox="{" ".join(map(str, box))}">{body}</symbol>'


# Things on the table: name → (viewBox, shapes).
THINGS = {
    "rule": ((-14, -84, 328, 138), (
        path("M0 0 l150 -70 l150 70 l-60 40", stroke="#e9b949", stroke_width=20, stroke_linejoin="miter")
        + "".join(line(i * 12.5, -i * 5.8 - 8, i * 12.5, -i * 5.8 + 6, "#6e5412", 1.5) for i in range(1, 12))
    )),
    "phone": ((-22, -22, 444, 904), (
        rect(-22, -22, 444, 904, "#1b1c1f", rx=58) + rect(0, 0, 400, 860, "#f4f6f9", rx=40) + rect(150, 10, 100, 26, "#1b1c1f", rx=13)
        + rect(28, 70, 190, 20, "#0F2240", rx=6)
        + "".join(line(28, y, 372, y, "#D3DBE6", 2) for y in range(150, 820, 84))
        + "".join(rect(80, y, 280, h, c, rx=10) for y, h, c in [(160, 60, "#1F4E8C"), (318, 150, "#1F4E8C"), (500, 60, GUL), (590, 70, "#1F4E8C")])
    )),
    "compass": ((-70, -70, 140, 140), (
        circle(0, 0, 64, "#59647a") + circle(0, 0, 52, "#f4f1ea")
        + "".join(line(0, -50, 0, -42, "#59647a", 3, transform=f"rotate({a})") for a in range(0, 360, 30))
        + path("M0 -38 L11 0 H-11Z", "#d8533f", transform="rotate(28)") + path("M0 38 L11 0 H-11Z", "#59647a", transform="rotate(28)")
        + circle(0, 0, 6, "#1d1d1b")
    )),
    "pencil": ((0, -22, 420, 44), (
        rect(40, -16, 290, 32, GUL, rx=3) + rect(40, -5, 290, 10, "#e9b949") + rect(12, -16, 30, 32, "#c9d0d8") + rect(0, -16, 16, 32, "#e8866f", rx=5)
        + path("M330 -16 L396 0 L330 16Z", "#e7c9a0") + path("M380 -4 L414 0 L380 4Z", INK)
    )),
    "torch": ((0, -70, 420, 140), (
        path("M300 -34 L420 -70 V70 L300 34Z", "url(#beam)") + rect(0, -26, 210, 52, "#2f3640", rx=12) + rect(200, -40, 100, 80, "#3d4652", rx=10)
        + rect(286, -40, 16, 80, GUL, rx=4) + rect(60, -8, 70, 16, "#59647a", rx=8)
    )),
}  # fmt: skip

# Put once at the top of a page that shows a table: the things, as symbols.
SPRITE = (
    '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
    '<linearGradient id="beam" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFD633" stop-opacity=".55"/>'
    '<stop offset="1" stop-color="#FFD633" stop-opacity="0"/></linearGradient>'
    + "".join(_symbol(name, box, body) for name, (box, body) in THINGS.items())
    + "</defs></svg>\n"
)

# The tablet as CSS draws it (.tablet in site.css), in parts of its own width:
# the frame to the left of the screen (spine included), the screen, the frame above it.
FRAME_LEFT, SCREEN, FRAME_TOP = .101, .864, .035
# Whose hand is in which sleeve. They are pictures of posed MakeHuman hands (CC0), the same as in
# the films (promo/hander/gor.py); build.py --hands makes /hander/<name>.webp of them.
HANDS = {
    "blue": ("erik", "1f4e8c"),
    "red": ("nils", "d8533f"),
    "orange": ("erik", "e8792b"),
    "green": ("lars", "4f7a5a"),
    "grey": ("anna", "59647a"),
    "forest": ("erik", "3f5f45"),
    "dark": ("anna", "2b2f3a"),
    "olive": ("erik", "5c6b4a"),
    "navy": ("lars", "24456e"),
}
# Where the pen tip lies in the picture (.bord .hand in site.css moves it there), and how wide the
# picture is beside the tablet when a hand has the size 1.
HAND_TIP, HAND_WIDE = (.12, .25), 2.3


def thing(name: str, left: float, top: float, width: float, turn: float = 0, vars: str = "") -> str:
    """A thing on the table: left, top and width in percent of the picture."""
    box = THINGS[name][0]
    style = f"left:{left}%;top:{top}%;width:{width}%;{vars}" + (f"rotate:{turn}deg;" if turn else "")
    return f'<svg class="ting" style="{style}" viewBox="0 0 {box[2]} {box[3]}" aria-hidden="true"><use href="#{name}"/></svg>'


def screen(page: str, *, alt: str = "", lazy: bool = True, ink: str = "") -> str:
    """The tablet with a page of /home on its screen. `ink` is pen strokes on top of the
    page, as path data in the page's own pixels (1404 x 1872)."""
    loading = ' loading="lazy"' if lazy else ""
    strokes = f'<svg class="ink" viewBox="0 0 1404 1872" aria-hidden="true"><path d="{ink}"/></svg>' if ink else ""
    return f'<div class="skarm"><img src="/home/{page}" alt="{alt}" width="800" height="1067"{loading}>{strokes}</div>'


def bord(page: str, *, aspect: float, zoom: float, focus: tuple[float, float] = (.5, .5), at: tuple[float, float] = (.5, .5),
         tip: tuple[float, float] | None = None, hand: str = "blue", size: float = 1.0, things: str = "",
         cls: str = "", alt: str = "", lazy: bool = True, ink: str = "", extra: str = "") -> str:  # fmt: skip
    """The table from above. `page` is a file in /home; the tablet is `zoom` times as wide as
    the picture, and the page point `focus` (parts of the page, from its top left) lies at
    `at` (parts of the picture). The pen tip touches the page point `tip`; without it there
    is no hand. `aspect` is the picture's width over its height."""
    left = at[0] - zoom * (FRAME_LEFT + SCREEN * focus[0])
    top = at[1] - zoom * aspect * (FRAME_TOP + SCREEN * 4 / 3 * focus[1])
    tablet = (
        f'<div class="tablet" style="width:{zoom * 100:.1f}%;left:{left * 100:.1f}%;top:{top * 100:.1f}%">'
        f"{screen(page, alt=alt, lazy=lazy, ink=ink)}</div>"
    )
    pen, loading = "", ' loading="lazy"' if lazy else ""
    if tip:
        x = left + zoom * (FRAME_LEFT + SCREEN * tip[0])
        y = top + zoom * aspect * (FRAME_TOP + SCREEN * 4 / 3 * tip[1])
        pen = (
            f'<img class="hand" src="/hander/{hand}.webp" alt="" width="1120" height="1120"{loading} '
            f'style="left:{x * 100:.1f}%;top:{y * 100:.1f}%;width:{zoom * size * HAND_WIDE * 100:.1f}%">'
        )
    return (
        f'<div class="bord{" " + cls if cls else ""}" style="aspect-ratio:{aspect:.3f}">'
        f"{things}{tablet}{extra}{pen}</div>"
    )


def preview() -> str:
    """The web tool's empty preview: the tablet on the table with a first few strokes, the hand
    that wrote them. One picture that stands alone, since the tool is served from the
    package and has neither the sprite nor the site's page pictures."""
    w, x, y = 430, 150, 46
    h = w * 1.222
    sx, sy, sw = x + FRAME_LEFT * w, y + FRAME_TOP * w, SCREEN * w
    k = 4.6  # the strokes are the squiggle and two lines of the old icon, this many times larger
    tx, ty = sx + 50 - 32 * k, sy + 90 - 30 * k
    wide = 760  # the hand's picture; it is in the SVG itself
    photo = base64.b64encode(Path(__file__).with_name("hand.webp").read_bytes()).decode()
    defs = (
        '<defs><radialGradient id="rk-pool" cx=".5" cy=".45" r=".6"><stop offset="0" stop-color="#7FA8DE" stop-opacity=".26"/>'
        '<stop offset="1" stop-color="#0E1A2B" stop-opacity="0"/></radialGradient>'
        '<clipPath id="rk-edge"><rect width="800" height="500" rx="6"/></clipPath></defs>'
    )
    grain = "".join(line(0, gy, 800, gy - 40, "#22375a", 2, opacity=.5) for gy in range(40, 560, 46))
    tablet = (
        rect(x + 5, y + 16, w, h, "#000", rx=12, opacity=.4)
        + rect(x, y, w, h, "#d6d4ce", rx=10)
        + path(f"M{x + 19} {y} v{h} h-9 a10 10 0 0 1 -10 -10 v{20 - h} a10 10 0 0 1 10 -10z", "#4a4c50")
        + rect(x + 6, y + 4, 4, h, "#6a6c70")
        + rect(sx, sy, sw, sw * 4 / 3, "#ecebe6", stroke="#bdbbb5", stroke_width=1)
    )
    ink = el(
        "g",
        path("M32 30c8-14 14-14 18-2s10 12 18-2 12-6 20 4") + path("M32 52h56M32 66h36"),
        transform=f"translate({tx:.1f} {ty:.1f}) scale({k})", stroke=INK, stroke_width=1.1, stroke_linecap="round",
    )
    hand = el("image", href=f"data:image/webp;base64,{photo}", x=f"{tx + 68 * k - HAND_TIP[0] * wide:.1f}",
              y=f"{ty + 66 * k - HAND_TIP[1] * wide:.1f}", width=wide, height=wide)  # fmt: skip
    body = rect(0, 0, 800, 500, "#0B1F3A") + grain + rect(0, 0, 800, 500, "url(#rk-pool)") + tablet + ink + hand
    return (
        '<svg class="hand-pic" viewBox="0 0 800 500" fill="none" role="img" '
        'aria-label="En platta på ett bord och en hand som skriver med pennan">'
        f'{defs}<g clip-path="url(#rk-edge)">{body}</g></svg>\n'
    )


def tabletop(inner: str, *, aspect: float, cls: str = "") -> str:
    """A piece of the table with something other than the tablet on it."""
    return f'<div class="bord{" " + cls if cls else ""}" style="aspect-ratio:{aspect:.3f}">{inner}</div>'
