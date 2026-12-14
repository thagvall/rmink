"""Lay the binder out as a PDF: one view per page, linked to each other.

Every page has the same two places to navigate from. Along the top: back and
forward among pages of its kind, its title, and a button up to the list it
belongs to. Down the right edge: a tab per view, each with its symbol. Both keep
clear of the tablet's toolbar on the left and its close button in the top right
corner.

Each view starts with a row filled in in grey that shows how to mark it, and
ends with a line that says the same in words. What is known is printed; what
the pen can change has a zone in the layout, by page.
"""

from __future__ import annotations

import datetime as dt
import math
from importlib.metadata import version

import pymupdf

from rmink import brand
from rmink.beredskap import calc, symbols
from rmink.beredskap.model import (
    BEHOV_STATUS,
    DYGN_OMRADEN,
    EMBEDDED,
    HUSHALL_STATUS,
    KATEGORIER,
    KOMPETENSER,
    NAR,
    OMRADEN,
    PRODUKTOMRADEN,
    RESURSER,
    Behov,
    Hushall,
    Lagerplats,
    Layout,
    MapView,
    PageRef,
    Parm,
    Shown,
    Vara,
)
from rmink.devices import DeviceProfile
from rmink.forms import blocks
from rmink.forms.blocks import ANSWER, BLACK, BOX, GREY, LIGHT
from rmink.forms.build import CLOSE, LEFT, _link
from rmink.forms.model import Box, Zone
from rmink.forms.scale import Scale, number
from rmink.planner.build import _hatch
from rmink.workbook.build import page_size

STRIP = 30.0  # pt, the width of the tabs down the right edge
BAR = (8.0, 30.0)  # pt, the top and bottom of the buttons along the top
TOP = 45.0  # pt, where a page's content starts
FOOT = 24.0  # pt at the bottom: the legend, the name and the shield
NARROWEST = 400.0
SHADE = (0.94, 0.94, 0.94)
DARK = (0.25, 0.25, 0.25)
WHITE = (1.0, 1.0, 1.0)
NUMBER = 58.0  # pt, the width of a box to write a number in
MONTHS = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]

ROW_HUSHALL = 32.0
ROW_BEHOV = 76.0
ROW_MATCH = 22.0
ROW_LAGER = 42.0
ROW_INVENT = 60.0
SPARE_HUSHALL, SPARE_BEHOV, SPARE_VAROR = 3, 3, 2

TABS = [
    ("Läget", "laget", "laget"),
    ("Hushåll", "hushall", "hushall"),
    ("Behov", "behov", "behov"),
    ("Match", "matchning", "matchning"),
    ("Lager", "lager", "lager"),
    ("Invent.", "inventering", "inventering"),
    ("Karta", "karta", "karta"),
    ("Kvitto", "kvitto", "kvitto"),
]
TITLES = {
    "laget": "Läget",
    "hushall": "Hushåll",
    "behov": "Behov",
    "matchning": "Matchning",
    "karta": "Karta",
    "kvitto": "Kvitto",
}
LEGENDS = {
    "laget": "Tryck på en rad eller en ruta för att gå till vyn.",
    "hushall": "Kryss = välj läge. Skriv på en tom rad = nytt hushåll. "
    "Streck genom namnet = ta bort.",
    "kort": "Kryss = har eller kan. Fyll rutan = ångra. Kryss på linjen = så mycket finns hemma.",
    "behov": "Kryss = välj. Streck på linjen = hur länge. "
    "Skriv vem och hur på de prickade raderna.",
    "matchning": "Kryss vid den som tar det: då blir det en insats.",
    "lager": "Skriv antalet i Ut eller In. Saldot räknas om i nästa varv.",
    "inventering": "Kryss i Stämmer, eller kryss på linjen = räknat antal, eller skriv siffran.",
    "karta": "Tryck på en symbol = gå till kortet. Kryss + text = ny markör. "
    "Streck från symbol = flytta.",
    "kvitto": "Otydligt bläck ändrar inget. Det står här tills det är rättat.",
}

T = blocks._label
W = blocks._width


def days(value: float | None) -> str:
    """'4,7 dygn'; a dash where nothing is known."""
    return "–" if value is None else f"{number(round(value, 1))} dygn"


def amount(value: float, unit: str) -> str:
    return f"{number(round(value, 1))} {unit}"


def day(d: dt.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def chunks(items: list, first: int, rest: int) -> list[list]:
    """``items`` over pages that hold ``first`` and then ``rest`` each; always one page."""
    out = [items[:first]]
    at = first
    while at < len(items):
        out.append(items[at : at + rest])
        at += rest
    return out


def nice(value: float) -> float:
    """The next round number at or above ``value``: 1, 2, 2.5, 5 times a power of ten."""
    if value <= 0:
        return 1.0
    k = 10 ** math.floor(math.log10(value))
    return next(m * k for m in (1, 2, 2.5, 5, 10) if m * k >= value - 1e-9)


class _Draw:
    """What the pages share while they are drawn."""

    def __init__(self, parm: Parm, doc: pymupdf.Document, width: float, height: float):
        self.p = parm
        self.doc = doc
        self.w, self.h = width, height
        self.x0, self.x1 = LEFT, width - STRIP - 8
        self.bottom = height - FOOT
        self.index = {ref.key: n for n, ref in enumerate(parm.layout.pages)}
        self.first = {}  # the first page of each kind
        for ref in parm.layout.pages:
            self.first.setdefault(ref.kind, ref.key)
        self.links: list[tuple[int, pymupdf.Rect, str]] = []
        self.page: pymupdf.Page = None
        self.ref: PageRef = None
        self.today = parm.built or dt.date.today()

    # --- pages, links and zones ------------------------------------------------

    def start(self, ref: PageRef) -> pymupdf.Page:
        self.page = self.doc.new_page(width=self.w, height=self.h)
        self.ref = ref
        self.p.layout.zones[ref.key] = []
        return self.page

    def zone(self, **kw) -> None:
        self.p.layout.zones[self.ref.key].append(Zone(**kw))

    def shown(self, id: str, rect) -> None:
        self.p.layout.shown.setdefault(self.ref.key, []).append(Shown(id=id, rect=tuple(rect)))

    def link(self, rect, key: str | None, body: bool = True) -> bool:
        if key not in self.index:
            return False
        rect = pymupdf.Rect(rect)
        self.links.append((self.page.number, rect, key))
        if body:
            self.p.layout.links.setdefault(self.ref.key, []).append(tuple(rect))
        return True

    def neighbours(self) -> tuple[str | None, str | None]:
        same = [r.key for r in self.p.layout.pages if r.kind == self.ref.kind]
        i = same.index(self.ref.key)
        return (same[i - 1] if i else None, same[i + 1] if i + 1 < len(same) else None)

    # --- the bar, the tabs and the foot ----------------------------------------

    def button(
        self,
        rect,
        label: str,
        key: str | None,
        here: bool = False,
        size=9.5,
        icon: str = "",
        body: bool = False,
    ):
        """A button to the page ``key``: dark for the page itself, pale where it leads nowhere."""
        rect = pymupdf.Rect(rect)
        page = self.page
        if here:
            page.draw_rect(rect, color=DARK, fill=DARK, width=0.6)
            color = WHITE
        elif self.link(rect, key, body):
            page.draw_rect(rect, color=BLACK, width=0.6)
            color = BLACK
        else:
            page.draw_rect(rect, color=LIGHT, width=0.4)
            color = LIGHT
        cx, cy = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
        if icon and rect.height >= 30:
            symbols.draw(page, icon, cx, rect.y0 + 12, 7, color=color)
            T(page, cx, rect.y1 - 5, label, size, color=color, align="center", width=rect.width - 2)
        elif icon:
            symbols.draw(page, icon, rect.x0 + 14, cy, 7, color=color)
            T(page, rect.x0 + 26, cy + size * 0.35, label, size, color=color, width=rect.width - 28)
        else:
            T(
                page,
                cx,
                cy + size * 0.35,
                label,
                size,
                color=color,
                align="center",
                width=rect.width - 2,
            )

    def arrow(self, rect, way: int, key: str | None) -> None:
        rect = pymupdf.Rect(rect)
        on = self.link(rect, key, body=False)
        self.page.draw_rect(rect, color=BLACK if on else LIGHT, width=0.6 if on else 0.4)
        cx, cy = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
        back = cx - way * 4
        self.page.draw_polyline(
            [(cx + way * 5, cy), (back, cy - 6), (back, cy + 6)],
            color=None,
            fill=BLACK if on else LIGHT,
            closePath=True,
        )

    def bar(self, title: str, note: str = "", up: tuple[str, str] | None = None) -> None:
        """Along the top: back, forward, the title, and the list this page belongs to."""
        y0, y1 = BAR
        prev, nxt = self.neighbours()
        self.arrow((self.x0, y0, self.x0 + 26, y1), -1, prev)
        self.arrow((self.x0 + 30, y0, self.x0 + 56, y1), 1, nxt)
        right = self.w - CLOSE
        if up:
            wide = max(30.0, W(up[0], 9.5) + 14)
            self.button((right - wide, y0, right, y1), up[0], up[1])
            right -= wide + 4
        x = self.x0 + 64
        T(self.page, x, y1 - 8, title, 13, bold=True, width=right - x - 4)
        if note:
            T(self.page, x, y1 + 5, note, 7.5, color=GREY, width=right - x - 4)
        self.page.draw_line((self.x0, TOP - 4), (self.x1, TOP - 4), color=LIGHT, width=0.6)

    def strip(self) -> None:
        """Down the right edge: a tab per view."""
        high = min(46.0, (self.h - 22 - TOP) / len(TABS))
        y = TOP + 6
        for label, kind, icon in TABS:
            here = self.ref.kind == kind or (self.ref.kind == "kort" and kind == "hushall")
            self.button(
                (self.w - STRIP - 2, y, self.w - 2, y + high - 3),
                label,
                self.first.get(kind),
                here and self.ref.key == self.first.get(kind),
                size=7,
                icon=icon,
            )
            if here and self.ref.key != self.first.get(kind):
                self.page.draw_line(
                    (self.w - STRIP - 2, y + high - 2),
                    (self.w - 2, y + high - 2),
                    color=BLACK,
                    width=2,
                )
            y += high

    def foot(self) -> None:
        page = self.page
        name = f"{self.p.tp.namn} r{self.p.revision:02d}"
        T(page, self.x1, self.h - 5, name, 7, color=GREY, align="right")
        legend = LEGENDS.get(self.ref.kind, "")
        T(
            page,
            self.x0 + 22,
            self.h - 9,
            legend,
            7.5,
            color=GREY,
            width=self.x1 - self.x0 - 26 - W(name, 7) - 8,
        )
        brand.stamp(page, brand.LEFT, self.h - 3 - brand.MINI, brand.MINI)

    # --- pieces ----------------------------------------------------------------

    def head(self, y: float, title: str, hint: str = "") -> float:
        T(self.page, self.x0, y + 10, title, 10.5, bold=True)
        if hint:
            x = self.x0 + W(title, 10.5, True) + 8
            T(self.page, x, y + 10, hint, 7.5, color=GREY, width=self.x1 - x)
        return y + 16

    def example(self, y0: float, y1: float, label: bool = True) -> None:
        """The ground of a row that only shows how: nothing in it is read."""
        self.page.draw_rect((self.x0 - 2, y0, self.x1, y1), color=None, fill=SHADE)
        if label:
            T(self.page, self.x1 - 4, y0 + 9, "Exempel", 7, color=GREY, align="right")

    def box(self, x: float, y: float, crossed: bool = False, ex: bool = False) -> pymupdf.Rect:
        rect = pymupdf.Rect(x, y, x + BOX, y + BOX)
        self.page.draw_rect(rect, color=GREY if ex else BLACK, width=0.8, fill=WHITE)
        if crossed:
            blocks._cross(
                self.page,
                ((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2),
                color=GREY if ex else ANSWER,
            )
        return rect

    def choice(
        self,
        zid: str,
        what: str,
        at: list[tuple[str, float, float]],
        chosen=(),
        multi: bool = False,
        ex: bool = False,
    ) -> list[pymupdf.Rect]:
        """Boxes to cross, each (its value, x, y); those in ``chosen`` are crossed."""
        rects = [self.box(x, y, value in chosen, ex) for value, x, y in at]
        if not ex:
            self.zone(
                id=zid,
                what=what,
                kind="choice",
                multi=multi,
                boxes=[Box(text=v, rect=tuple(r)) for (v, _, _), r in zip(at, rects, strict=True)],
            )
        return rects

    def write(
        self, zid: str, what: str, rect, hint: str = "", ex: bool = False, text: str = ""
    ) -> None:
        """A dotted line to write on; what is known already is printed on it."""
        x0, y0, x1, y1 = rect
        self.page.draw_line(
            (x0 + 1, y1 - 3),
            (x1 - 1, y1 - 3),
            color=GREY if ex else LIGHT,
            width=0.6,
            dashes="[1 2] 0",
        )
        if text:
            T(self.page, x0 + 2, y1 - 6, text, 9, color=GREY if ex else ANSWER, width=x1 - x0 - 4)
        elif hint:
            T(self.page, x0 + 2, y1 - 6, hint, 7, color=LIGHT, width=x1 - x0 - 4)
        if not ex:
            self.zone(id=zid, what=what, kind="write", rect=(x0, y0, x1, y1))

    def level(
        self,
        rect,
        have: float,
        top: float,
        tone: str,
        marks: list[tuple[float, bool]] = (),
        ex: bool = False,
    ) -> None:
        """A bar of what there is against the room up to ``top``. Its pattern is the
        level: filled over the target, hatched under it, an empty frame under the
        minimum. ``marks`` are ticks at values: long for the target, short for the minimum."""
        page = self.page
        x0, y0, x1, y1 = rect
        ink = GREY if ex else BLACK
        page.draw_rect(rect, color=LIGHT, width=0.5, fill=WHITE)
        xv = x0 + (x1 - x0) * min(max(have / top, 0.0), 1.0) if top else x0
        if xv - x0 > 0.8:
            part = pymupdf.Rect(x0, y0, xv, y1)
            if tone == "over":
                page.draw_rect(part, color=ink, fill=GREY if ex else DARK, width=0.5)
            elif tone == "under_mal":
                _hatch(page, part, ink, 2.6)
                page.draw_rect(part, color=ink, width=0.6)
            else:
                page.draw_rect(part, color=ink, width=1.3)
        for value, long in marks:
            if top and 0 < value <= top:
                x = x0 + (x1 - x0) * value / top
                page.draw_line(
                    (x, y0 - (3 if long else 1)),
                    (x, y1 + (3 if long else 1)),
                    color=ink,
                    width=1.2 if long else 0.7,
                )

    def axis(
        self,
        zid: str,
        what: str,
        a,
        b,
        scale: Scale,
        value: float | None = None,
        strong: tuple[float, ...] = (),
        ex: bool = False,
    ) -> None:
        """A scale to put a cross on; a known value is printed as one."""
        page = self.page
        ink = GREY if ex else BLACK
        page.draw_line(a, b, color=ink, width=1.0)
        for t, text in scale.tick_positions():
            x = a[0] + t * (b[0] - a[0])
            page.draw_line((x, a[1] - 3.5), (x, a[1] + 3.5), color=ink, width=0.8)
            T(page, x, a[1] + 12, text, 7, color=GREY, align="center")
        for v in strong:
            x = a[0] + scale.position(v) * (b[0] - a[0])
            page.draw_line((x, a[1] - 6), (x, a[1] + 6), color=ink, width=1.6)
        if value is not None:
            x = a[0] + scale.position(value) * (b[0] - a[0])
            blocks._cross(page, (x, a[1]), color=GREY if ex else ANSWER)
        if not ex:
            self.zone(id=zid, what=what, kind="axis", a=tuple(a), b=tuple(b), scale=scale)


TONES = {"over": "klarar målet", "under_mal": "under målet", "under_min": "bråttom"}


def _people(p: Parm) -> int:
    return sum(h.personer() for h in p.hushall)


def _stock(p: Parm) -> list[tuple[Lagerplats, Vara, float]]:
    return [(plats, v, calc.saldo(p, plats, v)) for plats in p.lager for v in plats.varor]


def _tile(d: _Draw, rect, count: int, label: str, key: str | None, alarm: bool = False) -> None:
    rect = pymupdf.Rect(rect)
    d.page.draw_rect(rect, color=BLACK, width=1.8 if alarm and count else 0.6)
    T(d.page, rect.x0 + 7, rect.y1 - 9, str(count), 17, bold=True)
    T(
        d.page,
        rect.x0 + 8 + W(str(count), 17, True) + 5,
        rect.y1 - 10,
        label,
        8.5,
        width=rect.x1 - rect.x0 - W(str(count), 17, True) - 18,
    )
    d.link(rect, key)


# --- Läget ------------------------------------------------------------------


def _laget(d: _Draw) -> None:
    p, page = d.p, d.page
    d.bar(
        "Läget",
        f"{p.tp.namn} · {len(p.hushall)} hushåll · {_people(p)} personer · "
        f"{day(d.today)} {d.today.year}",
    )
    y = d.head(TOP + 2, "Så länge räcker det", "Dygn om allt delas lika. Mål 7, bråttom under 3.")
    total = calc.tp_dygn(p)
    bx0, bx1, top = d.x0 + 84, d.x1 - 76, 14.0
    for v, text in ((0, "0"), (3, "3"), (7, "mål 7"), (14, "14 dygn")):
        T(page, bx0 + (bx1 - bx0) * v / top, y + 7, text, 7, color=GREY, align="center")
    y += 11
    for area in DYGN_OMRADEN:
        value = total[area]
        tone = calc.tone(value) if value is not None else "under_min"
        symbols.draw(page, area, d.x0 + 9, y + 13, 8)
        T(page, d.x0 + 24, y + 17, OMRADEN[area], 10.5, bold=True)
        d.level((bx0, y + 6, bx1, y + 20), value or 0.0, top, tone)
        for mark in (3, 7):
            x = bx0 + (bx1 - bx0) * mark / top
            page.draw_line((x, y + 2), (x, y + 23), color=BLACK, width=0.7, dashes="[2 2] 0")
        T(page, d.x1, y + 15, days(value), 10, bold=True, align="right")
        T(page, d.x1, y + 25, TONES[tone], 7, color=GREY, align="right")
        homes = [(calc.hushall_dygn(h)[area], h) for h in p.hushall if h.status != "inaktiv"]
        homes = [(v, h) for v, h in homes if v is not None]
        if homes:
            v, h = min(homes, key=lambda x: (x[0], x[1].id))
            T(
                page,
                bx0,
                y + 30,
                f"Lägst hemma: {h.namn}, {days(v)}",
                7,
                color=GREY,
                width=bx1 - bx0,
            )
        key = f"inventering/{area}"
        d.link((d.x0, y, d.x1, y + 34), key if key in d.index else "hushall")
        page.draw_line((d.x0, y + 35), (d.x1, y + 35), color=LIGHT, width=0.4)
        y += 36
    low = calc.lowest(total)
    y += 4
    if low:
        page.draw_rect((d.x0, y, d.x1, y + 22), color=BLACK, width=1.2)
        symbols.draw(page, low[0], d.x0 + 12, y + 11, 7)
        T(page, d.x0 + 26, y + 15, f"Flaskhals: {OMRADEN[low[0]]}, {days(low[1])}", 10.5, bold=True)
        T(page, d.x1 - 6, y + 15, "det som tar slut först", 7.5, color=GREY, align="right")
        y += 28

    y = d.head(y + 2, "Behov just nu", "Öppna behov efter hur bråttom det är.")
    live = calc.oppna(p)
    gap = 6.0
    wide = (d.x1 - d.x0 - 3 * gap) / 4
    for i, (key, label) in enumerate(NAR.items()):
        x = d.x0 + i * (wide + gap)
        _tile(
            d,
            (x, y, x + wide, y + 32),
            sum(b.nar == key for b in live),
            label,
            "behov",
            alarm=key == "akut",
        )
    y += 40

    y = d.head(y, "Lager och hushåll", "Det som behöver ses över.")
    stock = _stock(p)
    under_min = sum(calc.niva(have, v) == "under_min" for _, v, have in stock)
    under_mal = sum(calc.niva(have, v) == "under_mal" for _, v, have in stock)
    old = sum(calc.utgangen(v, d.today) for _, v, _ in stock)
    help_ = sum(h.status == "hjalp" for h in p.hushall)
    tiles = [
        (under_min, "under minimum", d.first.get("lager"), True),
        (under_mal, "under målet", d.first.get("lager"), False),
        (old, "utgånget", d.first.get("inventering"), True),
        (help_, "behöver hjälp", "hushall", True),
    ]
    for i, (count, label, key, alarm) in enumerate(tiles):
        x = d.x0 + i * (wide + gap)
        _tile(d, (x, y, x + wide, y + 32), count, label, key, alarm)
    y += 40

    y = d.head(y, "Vyer", "Samma som flikarna till höger.")
    for i, (_, kind, icon) in enumerate(TABS):
        x = d.x0 + (i % 4) * (wide + gap)
        yy = y + (i // 4) * 32
        label = TITLES.get(kind, kind.capitalize())
        d.button(
            (x, yy, x + wide, yy + 26),
            label,
            d.first.get(kind),
            here=kind == "laget",
            size=8.5,
            icon=icon,
            body=True,
        )


# --- Hushåll ----------------------------------------------------------------


def _hushall_row(d: _Draw, y: float, h: Hushall | None, n: int = 0, ex: bool = False) -> None:
    p, page = d.p, d.page
    cols = [d.x0 + 178 + i * 40 for i in range(3)]
    badge = pymupdf.Rect(d.x0, y + 6, d.x0 + 22, y + 26)
    name = (d.x0 + 26, y + 3, d.x0 + 172, y + ROW_HUSHALL - 3)
    ink = GREY if ex else BLACK
    at = [(k, x, y + 8) for k, x in zip(HUSHALL_STATUS, cols, strict=True)]
    if ex:
        d.example(y, y + ROW_HUSHALL - 1)
        page.draw_rect(badge, color=GREY, width=0.6)
        T(page, d.x0 + 28, y + 14, "Familjen Exempel", 10, bold=True, color=GREY)
        T(page, d.x0 + 28, y + 25, "2 vuxna · 1 barn", 7.5, color=GREY)
        d.choice("", "", at, chosen=("hjalp",), ex=True)
        T(page, cols[2] + 24, y + 25, "kryss = nytt läge", 7.5, color=GREY)
    elif h is None:
        page.draw_rect(badge, color=LIGHT, width=0.4)
        d.write(f"ny{n}/namn", f"Nytt hushåll {n}: namn", name, hint="nytt hushåll")
        d.choice(f"ny{n}/status", f"Nytt hushåll {n}: läge", at)
    else:
        page.draw_rect(badge, color=BLACK, width=0.9)
        T(page, badge.x0 + 11, y + 19, h.id, 8.5, bold=True, align="center")
        d.link(badge, f"kort/{h.id}")
        T(page, d.x0 + 28, y + 14, h.namn, 10, bold=True, width=142)
        T(page, d.x0 + 28, y + 25, h.antal(), 7.5, color=GREY, width=142)
        d.shown(h.id, name)
        d.choice(f"{h.id}/status", f"{h.namn}: läge", at, chosen=(h.status,))
        low = calc.lowest(calc.hushall_dygn(h))
        if low:
            x = cols[2] + 24
            symbols.draw(page, low[0], x + 5, y + 12, 5, color=ink, width=0.8)
            T(page, x + 14, y + 15, days(low[1]), 8.5, bold=True)
            T(page, x + 14, y + 25, TONES[calc.tone(low[1])], 7, color=GREY)
        mine = [b for b in calc.oppna(p) if b.hushall == h.id]
        if mine:
            rect = (d.x1 - 26, y + 7, d.x1, y + 25)
            d.button(rect, f"{len(mine)} >", "behov", size=8.5, body=True)
    page.draw_line((d.x0, y + ROW_HUSHALL - 1), (d.x1, y + ROW_HUSHALL - 1), color=LIGHT, width=0.4)


def _hushall(d: _Draw, rows: list, first: bool) -> None:
    p, page = d.p, d.page
    d.bar(
        "Hushåll", f"{len(p.hushall)} hushåll · {_people(p)} personer · tryck på numret för kortet"
    )
    y = TOP + 2
    for i, label in enumerate(HUSHALL_STATUS.values()):
        T(page, d.x0 + 186 + i * 40, y + 9, label, 7.5, color=GREY, align="center")
    T(page, d.x0 + 284, y + 9, "Räcker", 7.5, color=GREY)
    T(page, d.x1, y + 9, "Behov", 7.5, color=GREY, align="right")
    y += 13
    if first:
        _hushall_row(d, y, None, ex=True)
        y += ROW_HUSHALL
    for row in rows:
        if isinstance(row, int):
            _hushall_row(d, y, None, n=row)
        else:
            _hushall_row(d, y, row)
        y += ROW_HUSHALL


# --- Hushållskort -----------------------------------------------------------


def _kort(d: _Draw, h: Hushall) -> None:
    page = d.page
    d.bar(h.namn, f"{h.id} · {h.adress} · {h.antal()}", up=("Hushåll", "hushall"))
    y = TOP + 2
    T(page, d.x0, y + 12, "Läge", 10.5, bold=True)
    x = d.x0 + 40
    at = []
    for key, label in HUSHALL_STATUS.items():
        at.append((key, x, y))
        T(page, x + BOX + 4, y + 12, label, 9)
        x += BOX + 4 + W(label, 9) + 14
    d.choice(f"{h.id}/status", f"{h.namn}: läge", at, chosen=(h.status,))
    y += 24

    y = d.head(y, "Medlemmar", "Ett kryss per person. Skriv en ny på tom rad. Streck = ta bort.")
    cols = [d.x0 + 178 + i * 40 for i in range(5)]
    for label, cx in zip(["Vuxen", "Barn", "Äldre", "Särskilda", "Djur"], cols, strict=True):
        T(page, cx + 8, y + 7, label, 7, color=GREY, align="center")
    y += 10
    pitch = 19.0

    def row(y, zid, what, chosen, ex=False):
        d.choice(
            zid,
            what,
            [(k, cx, y + 1.5) for k, cx in zip(KATEGORIER, cols, strict=True)],
            chosen=chosen,
            ex=ex,
        )

    d.example(y, y + pitch - 1, label=False)
    T(page, d.x0 + 2, y + 13, "Exempel: Kim, ett barn", 9.5, color=GREY)
    row(y, "", "", ("barn",), ex=True)
    y += pitch
    for m in h.medlemmar:
        T(page, d.x0 + 2, y + 13, m.namn, 9.5, width=168)
        d.shown(f"{h.id}/{m.id}", (d.x0, y + 1, d.x0 + 172, y + pitch - 1))
        row(y, f"{h.id}/{m.id}/kategori", f"{m.namn}: kategori", (m.kategori,))
        y += pitch
    for n in range(1, (2 if len(h.medlemmar) <= 4 else 1) + 1):
        d.write(
            f"{h.id}/ny{n}/namn",
            f"{h.namn}: ny medlem {n}",
            (d.x0, y + 1, d.x0 + 172, y + pitch),
            hint="ny medlem",
        )
        row(y, f"{h.id}/ny{n}/kategori", f"{h.namn}: ny medlem {n}, kategori", ())
        y += pitch
    y += 5

    for title, hint, names, have, zid, per in (
        (
            "Kompetenser",
            "Kryssa det någon i hushållet kan.",
            KOMPETENSER,
            h.kompetenser,
            "kompetenser",
            4,
        ),
        ("Resurser", "Kryssa det hushållet har och kan dela.", RESURSER, h.resurser, "resurser", 3),
    ):
        y = d.head(y, title, hint)
        wide = (d.x1 - d.x0) / per
        at = []
        for i, name in enumerate(names):
            bx, by = d.x0 + (i % per) * wide, y + (i // per) * pitch
            at.append((name, bx, by))
            T(page, bx + BOX + 4, by + 12, name, 8.5, width=wide - BOX - 8)
        d.choice(f"{h.id}/{zid}", f"{h.namn}: {title.lower()}", at, chosen=tuple(have), multi=True)
        y += math.ceil(len(names) / per) * pitch + 4

    y = d.head(
        y, "Förråd hemma", "Kryss på linjen = så mycket finns nu. Tjocka streck: 3 och 7 dygn."
    )
    known = calc.hushall_dygn(h)
    per_day = calc.water_per_day(h)
    for area in DYGN_OMRADEN:
        have = h.forrad.get(area)
        symbols.draw(page, area, d.x0 + 8, y + 9, 6)
        T(page, d.x0 + 20, y + 12, OMRADEN[area], 9.5)
        a, b = (d.x0 + 74, y + 9), (d.x1 - 96, y + 9)
        if area == "vatten" and per_day:
            top = nice(max((have or 0) * 1.2, per_day * 10))
            ticks = [0, round(per_day * 3), round(per_day * 7), top]
            scale = Scale(
                ticks=ticks,
                unit="l",
                snap=1,
                labels=[*(number(t) for t in ticks[:-1]), f"{number(top)} l"],
            )
            strong = (ticks[1], ticks[2])
            text = f"{amount(have, 'l')} = {days(known[area])}" if have is not None else "–"
        else:
            scale = Scale(ticks=[0, 3, 7, 14], unit="l" if area == "vatten" else "dygn", snap=0.5)
            strong = (3, 7)
            text = days(have)
        d.axis(
            f"{h.id}/forrad/{area}",
            f"{h.namn}: {OMRADEN[area].lower()} hemma",
            a,
            b,
            scale,
            have,
            strong,
        )
        T(page, d.x1, y + 12, text, 8.5, bold=True, align="right", width=90)
        y += 26


# --- Behov ------------------------------------------------------------------

LANE = Scale(ticks=[0, 3, 7, 14], unit="dygn", snap=1, labels=["0", "3", "7", "14 d"])


def _behov_card(d: _Draw, y: float, b: Behov | None, n: int = 0, ex: bool = False) -> None:
    p, page = d.p, d.page
    ink = GREY if ex else BLACK
    mark = GREY if ex else ANSWER
    if ex:
        d.example(y, y + ROW_BEHOV - 2)
        b = Behov(
            id="B0",
            hushall="",
            omrade="vatten",
            nar="idag",
            dygn=3,
            status="oppen",
            hur="20 liter dricksvatten",
        )
    pre = b.id if b and not ex else f"ny{n}"
    who = (d.x0 + 24, y + 1, d.x0 + 168, y + 17)
    how = (d.x0 + 174, y + 1, d.x1 - (40 if ex else 0), y + 17)
    if b is None:
        T(page, d.x0, y + 13, "ny", 8, color=LIGHT)
        d.write(f"{pre}/vem", f"Nytt behov {n}: vem", who, hint="vem")
        d.write(f"{pre}/hur", f"Nytt behov {n}: hur", how, hint="hur ser behovet ut")
    else:
        T(page, d.x0, y + 13, "B" if ex else b.id, 10, bold=True, color=ink)
        h = p.hus(b.hushall)
        name = "Familjen Exempel" if ex else f"{h.id} {h.namn}" if h else b.hushall
        T(page, d.x0 + 26, y + 13, name, 9.5, color=ink, width=140)
        if h and not ex:
            d.link((d.x0, y + 1, d.x0 + 168, y + 17), f"kort/{h.id}")
        d.write(f"{pre}/hur", f"{b.id}: hur", how, ex=ex, text=b.hur)
    # what
    T(page, d.x0, y + 32, "Vad", 7.5, color=GREY)
    at = []
    for i, key in enumerate(OMRADEN):
        x = d.x0 + 24 + i * 43
        symbols.draw(page, key, x + 7, y + 28, 6, color=ink, width=0.8)
        at.append((key, x + 17, y + 20))
    d.choice(f"{pre}/omrade", f"{pre}: vad", at, chosen=(b.omrade,) if b else (), ex=ex)
    # when
    T(page, d.x0, y + 51, "När", 7.5, color=GREY)
    x = d.x0 + 24
    at = []
    for key, label in NAR.items():
        at.append((key, x, y + 39))
        T(page, x + BOX + 3, y + 51, label, 8.5, color=ink)
        x += BOX + 3 + W(label, 8.5) + 9
    d.choice(f"{pre}/nar", f"{pre}: när", at, chosen=(b.nar,) if b else (), ex=ex)
    # how long
    T(page, x + 2, y + 51, "Hur länge", 7.5, color=GREY)
    a, e = (x + 44, y + 50), (d.x1 - 8, y + 50)
    page.draw_line(a, e, color=ink, width=0.9)
    for t, text in LANE.tick_positions():
        tx = a[0] + t * (e[0] - a[0])
        page.draw_line((tx, a[1] - 3), (tx, a[1] + 3), color=ink, width=0.8)
        T(page, tx, a[1] - 6, text, 7, color=GREY, align="center")
    if b and b.dygn:
        page.draw_line(a, (a[0] + LANE.position(b.dygn) * (e[0] - a[0]), a[1]), color=mark, width=4)
    if not ex:
        d.zone(
            id=f"{pre}/dygn",
            what=f"{pre}: hur länge",
            kind="lane",
            rect=(a[0] - 6, y + 41, e[0] + 6, y + 57),
            a=a,
            b=e,
            scale=LANE,
        )
    # status
    T(page, d.x0, y + 70, "Läge", 7.5, color=GREY)
    x = d.x0 + 24
    at = []
    for key, label in BEHOV_STATUS.items():
        at.append((key, x, y + 58))
        T(page, x + BOX + 3, y + 70, label, 8.5, color=ink)
        x += BOX + 3 + W(label, 8.5) + 9
    d.choice(f"{pre}/status", f"{pre}: läge", at, chosen=(b.status,) if b else (), ex=ex)
    if b and b.hjalpare and not ex:
        names = ", ".join(p.hus(i).namn if p.hus(i) else i for i in b.hjalpare)
        T(page, x + 4, y + 70, f"tar det: {names}", 8, color=ANSWER, width=d.x1 - x - 4)
    if ex:
        T(page, x + 4, y + 70, "ett kryss per rad, ett streck för dygn", 7.5, color=GREY)
    page.draw_line((d.x0, y + ROW_BEHOV - 2), (d.x1, y + ROW_BEHOV - 2), color=LIGHT, width=0.5)


def _behov(d: _Draw, rows: list, first: bool) -> None:
    live = calc.oppna(d.p)
    d.bar(
        "Behov",
        f"{len(live)} öppna av {len(d.p.behov)} · tomma rader längst ner för nya",
        up=("Matchning", "matchning"),
    )
    y = TOP + 2
    if first:
        _behov_card(d, y, None, ex=True)
        y += ROW_BEHOV
    for row in rows:
        if isinstance(row, int):
            _behov_card(d, y, None, n=row)
        else:
            _behov_card(d, y, row)
        y += ROW_BEHOV


# --- Matchning --------------------------------------------------------------


def _match_height(p: Parm, b: Behov) -> float:
    return (
        20
        + ROW_MATCH * max(1, len(calc.matcha(p, b)))
        + (13 if calc.i_lager(p, b.omrade) else 0)
        + 9
    )


def _match_block(d: _Draw, y: float, b: Behov) -> float:
    p, page = d.p, d.page
    h = p.hus(b.hushall)
    symbols.draw(page, b.omrade, d.x0 + 8, y + 10, 7)
    head = f"{b.id} {OMRADEN[b.omrade]} · {NAR[b.nar].lower()}"
    T(page, d.x0 + 22, y + 14, head, 10.5, bold=True)
    x = d.x0 + 22 + W(head, 10.5, True) + 8
    T(page, x, y + 14, f"{h.namn if h else b.hushall}: {b.hur}", 8.5, color=GREY, width=d.x1 - x)
    d.link((d.x0, y, d.x1, y + 18), "behov")
    y += 20
    found = calc.matcha(p, b)
    at = []
    for helper, fits, km in found:
        at.append((helper.id, d.x0 + 22, y + 2))
        T(page, d.x0 + 44, y + 14, f"{helper.id} {helper.namn}", 9, bold=True, width=112)
        T(page, d.x0 + 160, y + 14, ", ".join(fits), 8, color=GREY, width=d.x1 - d.x0 - 160 - 44)
        T(page, d.x1, y + 14, f"{number(round(km, 1))} km", 8, align="right")
        y += ROW_MATCH
    if found:
        d.choice(
            f"{b.id}/hjalpare", f"{b.id}: vem tar det", at, chosen=tuple(b.hjalpare), multi=True
        )
    else:
        T(
            page,
            d.x0 + 22,
            y + 14,
            "Ingen i trygghetspunkten har rätt kompetens eller resurs.",
            8.5,
            color=GREY,
        )
        y += ROW_MATCH
    stock = calc.i_lager(p, b.omrade)
    if stock:
        symbols.draw(page, "lager", d.x0 + 28, y + 6, 4.5, color=GREY, width=0.7)
        text = "I lager: " + " · ".join(
            f"{plats.id} {v.namn} {amount(have, v.enhet)}" for plats, v, have in stock
        )
        T(page, d.x0 + 38, y + 9, text, 7.5, color=GREY, width=d.x1 - d.x0 - 40)
        d.link((d.x0 + 20, y, d.x1, y + 12), f"lager/{stock[0][0].id}")
        y += 13
    page.draw_line((d.x0, y + 4), (d.x1, y + 4), color=LIGHT, width=0.5)
    return y + 9


def _matchning(d: _Draw, rows: list[Behov], first: bool) -> None:
    page = d.page
    d.bar(
        "Matchning",
        "Varje öppet behov och de som kan hjälpa: mest att bidra med först, sedan närmast",
        up=("Behov", "behov"),
    )
    y = TOP + 2
    if first:
        d.example(y, y + 44)
        symbols.draw(page, "vatten", d.x0 + 8, y + 10, 7, color=GREY)
        T(page, d.x0 + 22, y + 14, "B Vatten · i dag", 10.5, bold=True, color=GREY)
        d.box(d.x0 + 22, y + 22, True, ex=True)
        T(page, d.x0 + 44, y + 34, "H Familjen Exempel", 9, bold=True, color=GREY)
        T(page, d.x0 + 160, y + 34, "Vattenförråd, Bil", 8, color=GREY)
        T(page, d.x1 - 4, y + 34, "kryss = tar det", 7.5, color=GREY, align="right")
        y += 50
    if not rows:
        T(page, d.x0, y + 14, "Inga öppna behov just nu.", 10, color=GREY)
    for b in rows:
        y = _match_block(d, y, b)


# --- Lager ------------------------------------------------------------------


def _steps(
    d: _Draw,
    zid: str,
    what: str,
    x: float,
    y: float,
    v: Vara,
    label: str,
    done: int = 0,
    ex: bool = False,
) -> float:
    """A box to write a number in, in the item's unit; returns where it ends."""
    ink = GREY if ex else BLACK
    T(d.page, x, y + 8, label, 8.5, bold=True, color=ink)
    T(d.page, x, y + 16, v.enhet, 7, color=GREY)
    rect = (x + 22, y, x + 22 + NUMBER, y + 18)
    d.page.draw_rect(rect, color=ink, width=0.8, fill=(1, 1, 1))
    if done:
        T(d.page, x + 22 + NUMBER / 2, y + 13.5, number(done), 11, bold=True, color=GREY,
          align="center")  # fmt: skip
    if not ex:
        d.zone(id=zid, what=what, kind="write", rect=rect)
    return x + 22 + NUMBER


def _lager_row(
    d: _Draw, y: float, plats: Lagerplats, v: Vara | None, n: int = 0, ex: bool = False
) -> None:
    p, page = d.p, d.page
    ink = GREY if ex else BLACK
    if ex:
        d.example(y, y + ROW_LAGER - 2)
        v = Vara(
            id="v0", namn="Exempelvara", omrade="vatten", saldo=120, enhet="l", mal=200, minimum=80
        )
    if v is None:
        d.write(
            f"{plats.id}/ny{n}/namn",
            f"{plats.namn}: ny vara {n}",
            (d.x0 + 18, y + 4, d.x0 + 204, y + 24),
            hint="ny vara: namn och produktområde",
        )
        d.write(
            f"{plats.id}/ny{n}/antal",
            f"{plats.namn}: ny vara {n}, antal",
            (d.x0 + 214, y + 4, d.x1, y + 24),
            hint="antal, enhet, mål och minimum",
        )
        page.draw_line((d.x0, y + ROW_LAGER - 2), (d.x1, y + ROW_LAGER - 2), color=LIGHT, width=0.4)
        return
    have = v.saldo if ex else calc.saldo(p, plats, v)
    tone = calc.niva(have, v)
    old = not ex and calc.utgangen(v, d.today)
    symbols.draw(page, v.omrade, d.x0 + 7, y + 9, 6, color=ink, width=0.8)
    T(page, d.x0 + 18, y + 13, v.namn, 9.5, bold=True, color=ink, width=96 if old else 138)
    if old:
        tag = pymupdf.Rect(d.x0 + 116, y + 3, d.x0 + 158, y + 15)
        page.draw_rect(tag, color=BLACK, width=1.2)
        T(page, tag.x0 + 21, y + 12, "utgånget", 7, bold=True, align="center")
    T(page, d.x0 + 206, y + 13, amount(have, v.enhet), 9.5, bold=True, color=ink, align="right")
    top = nice(max(v.mal * 1.25, have, 1))
    d.level(
        (d.x0 + 214, y + 5, d.x0 + 292, y + 14),
        have,
        top,
        tone,
        [(v.mal, True), (v.minimum, False)],
        ex=ex,
    )
    T(page, d.x0 + 300, y + 9, f"mål {number(v.mal)}", 7, color=GREY)
    T(page, d.x0 + 300, y + 17, f"min {number(v.minimum)}", 7, color=GREY)
    if not ex:
        d.shown(f"{plats.id}/{v.id}", (d.x0 + 16, y + 2, d.x0 + 160, y + 17))
    pre = f"{plats.id}/{v.id}"
    x = _steps(d, f"{pre}/ut", f"{v.namn}: ut", d.x0 + 18, y + 21, v, "Ut", 20 if ex else 0, ex)
    x = _steps(d, f"{pre}/in", f"{v.namn}: in", x + 14, y + 21, v, "In", 0, ex)
    if ex:
        T(page, x + 8, y + 33, "20 i Ut = 20 liter tas ut", 7.5, color=GREY)
    else:
        d.write(
            f"{pre}/not",
            f"{v.namn}: vem och varför",
            (x + 8, y + 21, d.x1, y + 39),
            hint="vem och varför",
        )
    page.draw_line((d.x0, y + ROW_LAGER - 2), (d.x1, y + ROW_LAGER - 2), color=LIGHT, width=0.4)


def _lager(d: _Draw, plats: Lagerplats, rows: list, first: bool, part: int) -> None:
    kind = "Gemensamt lager" if plats.gemensam else "Lager"
    title = f"Lager {plats.id}: {plats.namn}" + (f" ({part})" if part > 1 else "")
    d.bar(title, f"{kind} · {plats.beskrivning}", up=("Inventering", d.first.get("inventering")))
    y = TOP + 2
    if first:
        _lager_row(d, y, plats, None, ex=True)
        y += ROW_LAGER
    for row in rows:
        if isinstance(row, int):
            _lager_row(d, y, plats, None, n=row)
        else:
            _lager_row(d, y, plats, row)
        y += ROW_LAGER


# --- Inventering ------------------------------------------------------------


def _invent_row(d: _Draw, y: float, area: str, item, n: int = 0, ex: bool = False) -> None:
    p, page = d.p, d.page
    ink = GREY if ex else BLACK
    if ex:
        d.example(y, y + ROW_INVENT - 2)
        plats = Lagerplats(id="A", namn="")
        v = Vara(id="v0", namn="Exempelvara", omrade=area, saldo=12, enhet="st", mal=20, minimum=8)
        item = (plats, v)
    if item is None:
        d.write(
            f"{area}/ny{n}/namn",
            f"{PRODUKTOMRADEN[area]}: ny vara {n}",
            (d.x0 + 20, y + 4, d.x0 + 206, y + 24),
            hint="ny vara: namn och lager",
        )
        d.write(
            f"{area}/ny{n}/antal",
            f"{PRODUKTOMRADEN[area]}: ny vara {n}, antal",
            (d.x0 + 216, y + 4, d.x1, y + 24),
            hint="antal, enhet, mål och minimum",
        )
        page.draw_line(
            (d.x0, y + ROW_INVENT - 2), (d.x1, y + ROW_INVENT - 2), color=LIGHT, width=0.4
        )
        return
    plats, v = item
    have = v.saldo if ex else calc.saldo(p, plats, v)
    pre = f"{plats.id}/{v.id}"
    badge = pymupdf.Rect(d.x0, y + 3, d.x0 + 15, y + 18)
    page.draw_rect(badge, color=ink, fill=GREY if ex else DARK, width=0.5)
    T(page, badge.x0 + 7.5, y + 14, plats.id, 9, bold=True, color=WHITE, align="center")
    if not ex:
        d.link(badge, f"lager/{plats.id}")
    T(page, d.x0 + 21, y + 14, v.namn, 9.5, bold=True, color=ink, width=132)
    T(page, d.x0 + 212, y + 14, amount(have, v.enhet), 9.5, bold=True, color=ink, align="right")
    T(page, d.x0 + 218, y + 14, f"min {number(v.minimum)} · mål {number(v.mal)}", 7, color=GREY)
    if v.bast_fore and calc.utgangen(v, d.today) and not ex:
        text = f"UTGÅNGET {day(v.bast_fore)}"
        tw = W(text, 7.5, True)
        page.draw_rect((d.x1 - tw - 8, y + 3, d.x1, y + 18), color=BLACK, width=1.2)
        T(page, d.x1 - 4, y + 14, text, 7.5, bold=True, align="right")
    elif v.bast_fore:
        T(
            page,
            d.x1,
            y + 14,
            f"bäst före {MONTHS[v.bast_fore.month - 1]} {v.bast_fore.year}",
            7,
            color=GREY,
            align="right",
        )
    # counted
    d.choice(f"{pre}/stammer", f"{v.namn}: stämmer", [("stämmer", d.x0 + 20, y + 24)], ex=ex)
    T(page, d.x0 + 20 + BOX + 4, y + 36, "Stämmer", 8.5, color=ink)
    top = nice(max(v.mal * 1.25, have * 1.1, 1))
    ticks = sorted({0.0, float(v.minimum), float(v.mal), float(top)})
    scale = Scale(ticks=ticks, unit=v.enhet, snap=v.step() if top > 20 else 1)
    a, b = (d.x0 + 102, y + 32), (d.x1 - 118, y + 32)
    d.axis(
        f"{pre}/raknat",
        f"{v.namn}: räknat antal",
        a,
        b,
        scale,
        9 if ex else None,
        tuple(t for t in (v.minimum, v.mal) if t),
        ex=ex,
    )
    x = a[0] + scale.position(have) * (b[0] - a[0])
    page.draw_polyline(
        [(x - 3.5, a[1] - 11), (x + 3.5, a[1] - 11), (x, a[1] - 5)],
        color=GREY,
        fill=GREY,
        closePath=True,
        width=0.4,
    )
    d.choice(f"{pre}/byt", f"{v.namn}: byt ut", [("byt ut", d.x1 - 104, y + 24)], ex=ex)
    T(page, d.x1 - 104 + BOX + 4, y + 36, "Byt ut", 8.5, color=ink)
    if ex:
        T(page, d.x1 - 4, y + 36, "kryss = 9 st", 7.5, color=GREY, align="right")
    else:
        d.write(
            f"{pre}/antal",
            f"{v.namn}: räknat, skrivet",
            (d.x1 - 50, y + 22, d.x1, y + 41),
            hint="antal",
        )
    page.draw_line((d.x0, y + ROW_INVENT - 2), (d.x1, y + ROW_INVENT - 2), color=LIGHT, width=0.4)


def _inventering(d: _Draw, area: str, rows: list, first: bool, part: int) -> None:
    title = f"Inventering: {PRODUKTOMRADEN[area]}" + (f" ({part})" if part > 1 else "")
    d.bar(
        title,
        "Grå pil = saldot i pärmen. Tjocka streck = minimum och mål.",
        up=("Lager", d.first.get("lager")),
    )
    y = TOP + 2
    if first:
        _invent_row(d, y, area, None, ex=True)
        y += ROW_INVENT
    for row in rows:
        if isinstance(row, int):
            _invent_row(d, y, area, None, n=row)
        else:
            _invent_row(d, y, area, row)
        y += ROW_INVENT


# --- Karta ------------------------------------------------------------------


class _Labels:
    """Keeps the map's symbols and labels off each other."""

    def __init__(self, bounds: pymupdf.Rect):
        self.bounds = bounds
        self.taken: list[pymupdf.Rect] = []

    def free(self, rect: pymupdf.Rect) -> bool:
        inside = self.bounds.contains(rect)
        return inside and not any(rect.intersects(t) for t in self.taken)

    def place(self, x: float, y: float, s: float, wide: float, high: float) -> tuple[float, str]:
        """Where a label ``wide`` by ``high`` goes beside a symbol: (its left edge
        or its right edge, and which)."""
        g = s + 2
        tries = [
            (pymupdf.Rect(x + s + 3, y - high / 2, x + s + 3 + wide, y + high / 2), "left"),
            (pymupdf.Rect(x - s - 3 - wide, y - high / 2, x - s - 3, y + high / 2), "right"),
            (pymupdf.Rect(x - wide / 2, y + s + 2, x + wide / 2, y + s + 2 + high), "below"),
            (pymupdf.Rect(x - wide / 2, y - s - 2 - high, x + wide / 2, y - s - 2), "above"),
            (pymupdf.Rect(x + g, y + g, x + g + wide, y + g + high), "left"),
            (pymupdf.Rect(x + g, y - g - high, x + g + wide, y - g), "left"),
            (pymupdf.Rect(x - g - wide, y + g, x - g, y + g + high), "right"),
            (pymupdf.Rect(x - g - wide, y - g - high, x - g, y - g), "right"),
        ]
        for rect, side in tries:
            if self.free(rect):
                self.taken.append(rect)
                return rect, side
        self.taken.append(tries[0][0])
        return tries[0]


def _karta(d: _Draw) -> None:
    p, page = d.p, d.page
    tp = p.tp
    d.bar(
        "Karta", f"{tp.namn} · radie {number(tp.radie_km)} km · var resurserna finns och hur mycket"
    )
    side = min(d.x1 - d.x0, d.bottom - TOP - 62)
    box = pymupdf.Rect(d.x0, TOP + 2, d.x0 + side, TOP + 2 + side)
    view = MapView(
        rect=tuple(box),
        centre=((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2),
        radius=side / 2 - 12,
        radie_km=tp.radie_km,
    )
    p.layout.karta = view
    cx, cy = view.centre
    page.draw_rect(box, color=LIGHT, width=0.6)
    page.draw_circle((cx, cy), view.radius, color=BLACK, width=0.8, dashes="[4 3] 0")
    page.draw_circle((cx, cy), view.radius / 2, color=LIGHT, width=0.5)
    page.draw_line((box.x0 + 4, cy), (box.x1 - 4, cy), color=LIGHT, width=0.4)
    page.draw_line((cx, box.y0 + 4), (cx, box.y1 - 4), color=LIGHT, width=0.4)
    half = f"{number(round(tp.radie_km / 2, 2))} km"
    T(page, cx + 3, cy - view.radius / 2 - 2, half, 7, color=GREY)
    T(page, cx + 3, cy - view.radius - 2, f"{number(tp.radie_km)} km", 7, color=GREY)
    # north and scale
    nx, ny = box.x1 - 14, box.y0 + 26
    page.draw_line((nx, ny + 12), (nx, ny - 8), color=BLACK, width=0.9)
    page.draw_polyline(
        [(nx - 4, ny - 4), (nx, ny - 12), (nx + 4, ny - 4)], color=None, fill=BLACK, closePath=True
    )
    T(page, nx, ny - 14, "N", 8, bold=True, align="center")
    metres = 500 if tp.radie_km >= 1 else 100
    bar = metres / 1000 / tp.radie_km * view.radius
    sx, sy = box.x0 + 8, box.y1 - 8
    page.draw_line((sx, sy), (sx + bar, sy), color=BLACK, width=1.4)
    for x in (sx, sx + bar):
        page.draw_line((x, sy - 3), (x, sy + 3), color=BLACK, width=0.9)
    T(page, sx + bar + 4, sy + 3, f"{metres} m", 7.5)

    labels = _Labels(pymupdf.Rect(box.x0 + 1, box.y0 + 1, box.x1 - 1, box.y1 - 1))
    labels.taken += [
        pymupdf.Rect(nx - 8, ny - 22, nx + 8, ny + 14),
        pymupdf.Rect(sx - 2, sy - 8, sx + bar + 34, sy + 6),
    ]
    things = []  # (id, x, y, half size, title, under, link, draw)

    def at(gx: float, gy: float) -> tuple[float, float]:
        return view.page(gx, gy)

    # the trygghetspunkt itself
    def centre_mark(x, y):
        page.draw_circle((x, y), 8, color=BLACK, width=1.4, fill=WHITE)
        page.draw_circle((x, y), 4.5, color=BLACK, width=0.9)
        page.draw_circle((x, y), 1.4, color=BLACK, fill=BLACK)

    things.append(("tp", cx, cy, 8, tp.namn, "trygghetspunkt", None, centre_mark, True))
    if tp.samlingsplats:
        x, y = at(tp.samlingsplats.x, tp.samlingsplats.y)
        things.append(
            (
                "samling",
                x,
                y,
                7,
                tp.samlingsplats.namn,
                "samlingsplats",
                None,
                lambda x, y: symbols.draw(page, "samling", x, y, 7, width=1.1),
                False,
            )
        )
    for plats in p.lager:
        x, y = at(plats.x, plats.y)

        def draw(x, y, plats=plats):
            page.draw_rect((x - 8, y - 8, x + 8, y + 8), color=BLACK, fill=DARK, width=0.6)
            T(page, x, y + 4, plats.id, 11, bold=True, color=WHITE, align="center")

        things.append(
            (
                f"lager/{plats.id}",
                x,
                y,
                8,
                plats.namn,
                f"{len(plats.varor)} varor",
                f"lager/{plats.id}",
                draw,
                True,
            )
        )
    for h in p.hushall:
        x, y = at(h.x, h.y)

        def draw(x, y, h=h):
            if h.status == "hjalp":
                page.draw_circle((x, y), 11, color=BLACK, width=1.6)
            page.draw_circle((x, y), 8.5, color=None, fill=WHITE)
            symbols.draw(
                page,
                "hushall",
                x,
                y,
                6.5,
                width=1.0,
                color=LIGHT if h.status == "inaktiv" else BLACK,
            )

        need = sum(b.hushall == h.id for b in calc.oppna(p))
        under = f"{h.personer()} pers" + (f" · {need} behov" if need else "")
        things.append(
            (
                h.id,
                x,
                y,
                11 if h.status == "hjalp" else 7,
                f"{h.id} {h.namn}",
                under,
                f"kort/{h.id}",
                draw,
                False,
            )
        )
    for m in p.markorer:
        x, y = at(m.x, m.y)

        def draw(x, y, m=m):
            page.draw_circle((x, y), 8, color=BLACK, width=0.6, fill=WHITE)
            symbols.draw(page, m.kind, x, y, 5, width=0.9)

        things.append((m.id, x, y, 8, m.namn, m.mangd, None, draw, False))

    for _, x, y, s, *_ in things:
        labels.taken.append(pymupdf.Rect(x - s - 1, y - s - 1, x + s + 1, y + s + 1))
    for id, x, y, s, title, under, key, draw, _ in things:
        draw(x, y)
        symbol = pymupdf.Rect(x - s - 2, y - s - 2, x + s + 2, y + s + 2)
        d.shown(id, symbol)
        if key:
            d.link(symbol, key)
        wide = max(W(title, 7.5, True), W(under, 7) if under else 0) + 2
        high = 17.0 if under else 9.0
        rect, side = labels.place(x, y, s, wide, high)
        align = "right" if side == "right" else "center" if side in ("below", "above") else "left"
        lx = (
            rect.x1
            if align == "right"
            else (rect.x0 + rect.x1) / 2
            if align == "center"
            else rect.x0
        )
        page.draw_rect(rect, color=None, fill=WHITE)
        T(page, lx, rect.y0 + 7.5, title, 7.5, bold=True, align=align)
        if under:
            T(page, lx, rect.y0 + 15.5, under, 7, color=GREY, align=align)
    d.zone(
        id="karta/ny",
        what="Kartan: kryss och text är en ny markör, ett streck från en symbol flyttar den",
        kind="write",
        rect=tuple(box),
    )

    # the key
    y = box.y1 + 6
    key = [
        ("vatten", "Vatten"),
        ("skydd", "Skydd"),
        ("sjukvard", "Sjukvård"),
        ("el", "El"),
        ("verktyg", "Verktyg"),
        ("nod", "Radionod"),
        ("varning", "Varning"),
        ("hushall", "Hushåll"),
        ("samling", "Samlingsplats"),
    ]
    wide = (d.x1 - d.x0) / 5
    for i, (kind, label) in enumerate(key):
        x, yy = d.x0 + (i % 5) * wide, y + (i // 5) * 17
        symbols.draw(page, kind, x + 7, yy + 8, 5.5, width=0.9)
        T(page, x + 17, yy + 11, label, 7.5, width=wide - 19)
    x, yy = d.x0 + 4 * wide, y + 17
    page.draw_rect((x + 1.5, yy + 2.5, x + 12.5, yy + 13.5), color=BLACK, fill=DARK, width=0.5)
    T(page, x + 7, yy + 11, "A", 7.5, bold=True, color=WHITE, align="center")
    T(page, x + 17, yy + 11, "Lagerplats", 7.5, width=wide - 19)
    T(
        page,
        d.x0,
        y + 46,
        "Ring runt ett hus = behöver hjälp. Streckad ring = trygghetspunktens radie.",
        7.5,
        color=GREY,
        width=d.x1 - d.x0,
    )


# --- Kvitto -----------------------------------------------------------------


def _how(d: _Draw, y: float, n: int) -> tuple[str, str]:
    """One of the ways to mark, drawn as a hand would; its name and what it does."""
    page = d.page
    x, mid = d.x0 + 4, y + 13
    if n == 0:
        d.box(x + 14, y + 5, True)
        return "Kryss i en ruta", "Väljer, bockar av eller bekräftar."
    if n == 1:
        r = d.box(x + 14, y + 5)
        for i in range(7):
            page.draw_line(
                (r.x0 + 1.5, r.y0 + 2 + i * 2),
                (r.x1 - 1.5, r.y0 + 3 + i * 2),
                color=ANSWER,
                width=1.5,
            )
        return "Fyll rutan", "Tar tillbaka krysset."
    if n == 2:
        page.draw_rect((x, y + 4, x + 44, y + 22), color=BLACK, width=0.8)
        T(page, x + 22, y + 17.5, "20", 11, bold=True, color=ANSWER, align="center")
        return "Skriv ett antal", "I Ut och In på lagret, och i Har och Vill ha i katalogen."
    if n == 3:
        page.draw_line((x, mid), (x + 52, mid), color=BLACK, width=1)
        for t in (0, 0.3, 0.6, 1):
            page.draw_line((x + 52 * t, mid - 3.5), (x + 52 * t, mid + 3.5), color=BLACK, width=0.8)
        blocks._cross(page, (x + 24, mid))
        return "Kryss på en linje", "Så mycket finns hemma, eller så många du räknade."
    if n == 4:
        page.draw_line((x, mid), (x + 52, mid), color=BLACK, width=1)
        for t in (0, 0.3, 0.6, 1):
            page.draw_line((x + 52 * t, mid - 3.5), (x + 52 * t, mid + 3.5), color=BLACK, width=0.8)
        page.draw_line((x, mid - 1), (x + 30, mid + 1), color=ANSWER, width=2.2)
        return "Streck längs en linje", "Hur länge behovet gäller, från noll."
    if n == 5:
        T(page, x, mid + 4, "Exempelvara", 9, bold=True)
        page.draw_line((x - 2, mid + 2), (x + 54, mid - 1), color=ANSWER, width=1.6)
        return "Streck genom ett namn", "Tar bort raden."
    if n == 6:
        page.draw_line((x, mid + 6), (x + 52, mid + 6), color=LIGHT, width=0.6, dashes="[1 2] 0")
        pts = [(x + 4 + i * 4, mid + (2 if i % 2 else -4) + (i % 3)) for i in range(11)]
        page.draw_polyline(pts, color=ANSWER, width=1.1)
        return "Skriv på en prickad rad", "Ny rad eller en förklaring. Texten skrivs in vid datorn."
    page.draw_rect((x + 8, y + 4, x + 44, y + 22), color=BLACK, width=0.6)
    T(page, x + 26, y + 16, "H3", 8.5, bold=True, align="center")
    return "Tryck på en knapp eller symbol", "Går till en annan vy. Läses inte som bläck."


def _kvitto(d: _Draw) -> None:
    p, page = d.p, d.page
    d.bar("Kvitto", f"Varv r{p.revision:02d} · gjord {day(d.today)} {d.today.year}")
    y = d.head(TOP + 2, "Läst förra varvet")
    lines = p.log or ["Inget är läst än: det här är första varvet."]
    for text in lines[:8]:
        T(page, d.x0 + 4, y + 10, text, 9, width=d.x1 - d.x0 - 8)
        y += 14
    y = d.head(y + 4, "Otydligt", "Bläck som inte gick att tolka ligger kvar och ändrar inget.")
    T(page, d.x0 + 4, y + 10, "Inget.", 9)
    y += 18
    y = d.head(y + 2, "In och ut", "De senaste händelserna i lagren.")
    events = sorted(p.handelser, key=lambda e: (e.dag, e.id), reverse=True)[:8]
    if not events:
        T(page, d.x0 + 4, y + 10, "Inga händelser än.", 9, color=GREY)
        y += 14
    for e in events:
        plats = p.plats(e.lager)
        v = next((v for v in plats.varor if v.id == e.vara), None) if plats else None
        T(page, d.x0 + 4, y + 10, day(e.dag), 8.5, color=GREY)
        T(page, d.x0 + 44, y + 10, "In" if e.typ == "in" else "Ut", 8.5, bold=True)
        T(
            page,
            d.x0 + 96,
            y + 10,
            amount(e.antal, v.enhet if v else ""),
            8.5,
            bold=True,
            align="right",
        )
        T(page, d.x0 + 104, y + 10, f"{e.lager} {v.namn if v else e.vara}", 8.5, width=120)
        T(
            page,
            d.x0 + 230,
            y + 10,
            ", ".join(t for t in (e.vem, e.varfor) if t),
            8,
            color=GREY,
            width=d.x1 - d.x0 - 232,
        )
        d.link((d.x0, y, d.x1, y + 13), f"lager/{e.lager}")
        y += 14
    y = d.head(y + 8, "Så gör du", "Åtta sätt att märka. Allt utom handstil läses utan AI.")
    for n in range(8):
        title, text = _how(d, y, n)
        T(page, d.x0 + 72, y + 12, title, 9.5, bold=True)
        T(page, d.x0 + 72, y + 23, text, 8, color=GREY, width=d.x1 - d.x0 - 74)
        page.draw_line((d.x0, y + 29), (d.x1, y + 29), color=LIGHT, width=0.4)
        y += 31


# --- the pages --------------------------------------------------------------


def _areas(p: Parm) -> dict[str, list[tuple[Lagerplats, Vara]]]:
    """The product areas that have products, in their order, with what is in them."""
    return {
        area: found
        for area in PRODUKTOMRADEN
        if (found := [(plats, v) for plats in p.lager for v in plats.varor if v.omrade == area])
    }


def page_plan(parm: Parm, height: float) -> list[tuple[PageRef, tuple]]:
    """The pages in the order a swipe forward should take them, each with what it shows."""
    room = height - FOOT - TOP - 2
    out: list[tuple[PageRef, tuple]] = [(PageRef(kind="laget", key="laget", title="Läget"), ())]

    def paged(kind: str, key: str, title: str, items: list, per: float, head: float = 0.0):
        cap = int((room - head) // per)
        for n, rows in enumerate(chunks(items, cap - 1, cap)):
            ref = PageRef(
                kind=kind,
                key=key if not n else f"{key}-{n + 1}",
                title=title if not n else f"{title} ({n + 1})",
            )
            yield ref, rows, n

    rows = [*parm.hushall, *range(1, SPARE_HUSHALL + 1)]
    for ref, part, n in paged("hushall", "hushall", "Hushåll", rows, ROW_HUSHALL, 13):
        out.append((ref, (part, n == 0)))
    for h in parm.hushall:
        out.append((PageRef(kind="kort", key=f"kort/{h.id}", title=h.namn), (h,)))
    rows = [*parm.behov, *range(1, SPARE_BEHOV + 1)]
    for ref, part, n in paged("behov", "behov", "Behov", rows, ROW_BEHOV):
        out.append((ref, (part, n == 0)))
    # matching: blocks of different heights
    pages: list[list] = [[]]
    used = 50.0
    for b in calc.oppna(parm):
        high = _match_height(parm, b)
        if used + high > room and pages[-1]:
            pages.append([])
            used = 0.0
        pages[-1].append(b)
        used += high
    for n, part in enumerate(pages):
        ref = PageRef(
            kind="matchning",
            key="matchning" if not n else f"matchning-{n + 1}",
            title="Matchning" if not n else f"Matchning ({n + 1})",
        )
        out.append((ref, (part, n == 0)))
    for plats in parm.lager:
        rows = [*plats.varor, *range(1, SPARE_VAROR + 1)]
        title = f"Lager {plats.id}: {plats.namn}"
        for ref, part, n in paged("lager", f"lager/{plats.id}", title, rows, ROW_LAGER):
            out.append((ref, (plats, part, n == 0, n + 1)))
    for area, found in _areas(parm).items():
        rows = [*found, *range(1, SPARE_VAROR + 1)]
        title = f"Inventering: {PRODUKTOMRADEN[area]}"
        for ref, part, n in paged("inventering", f"inventering/{area}", title, rows, ROW_INVENT):
            out.append((ref, (area, part, n == 0, n + 1)))
    out.append((PageRef(kind="karta", key="karta", title="Karta"), ()))
    out.append((PageRef(kind="kvitto", key="kvitto", title="Kvitto"), ()))
    return out


_VIEWS = {
    "laget": _laget,
    "hushall": _hushall,
    "kort": _kort,
    "behov": _behov,
    "matchning": _matchning,
    "lager": _lager,
    "inventering": _inventering,
    "karta": _karta,
    "kvitto": _kvitto,
}


def build_pdf(parm: Parm, device: DeviceProfile) -> bytes:
    """The binder as PDF bytes; sets its layout."""
    width, height = page_size(device)
    if width < NARROWEST:
        raise ValueError(f"Sidorna på {device.key} är för smala för pärmen")
    plan = page_plan(parm, height)
    parm.layout = Layout(pages=[ref for ref, _ in plan])
    parm.layout.nav = [(0.0, 0.0, width, TOP - 4), (width - STRIP - 4, 0.0, width, height)]
    doc = pymupdf.open()
    d = _Draw(parm, doc, width, height)
    for ref, args in plan:
        d.start(ref)
        _VIEWS[ref.kind](d, *args)
        d.strip()
        d.foot()
    for number_, rect, key in d.links:
        _link(doc[number_], rect, d.index[key])
    doc.set_toc([[1, ref.title, n + 1] for n, ref in enumerate(parm.layout.pages)])
    parm.rmink = version("rmink")
    parm.device = device.key
    doc.embfile_add(EMBEDDED, parm.model_dump_json().encode())
    return doc.tobytes(garbage=3, deflate=True)


def embedded(pdf: bytes) -> Parm:
    """The binder a PDF carries."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return Parm.model_validate_json(doc.embfile_get(EMBEDDED))
