"""Pieces for a linked binder: pages with a bar along the top and tabs down the edge.

A binder is many pages that lead to each other. Each page is drawn through a
:class:`Canvas`, which gathers the page's lines and text in one content stream:
a thousand pages then take seconds to write, where a stream per call takes
minutes. A link is noted by the key of the page it leads to and written when
all pages exist, so a page can link to one that comes later.

The bar and the tabs keep clear of the tablet's toolbar on the left and its
close button in the top right corner.
"""

from __future__ import annotations

from dataclasses import dataclass

import pymupdf

from rmink import brand
from rmink.forms.blocks import BLACK, GREY, LIGHT
from rmink.forms.build import CLOSE, LEFT, _link
from rmink.workbook.build import plain

STRIP = 30.0  # pt, the width of the tabs down the right edge
BAR = (8.0, 30.0)  # pt, the top and bottom of the buttons along the top
TOP = 45.0  # pt, where a page's content starts
FOOT = 24.0  # pt at the bottom: a line of help, the name and the shield
NARROWEST = 400.0
SHADE = (0.93, 0.93, 0.93)
DARK = (0.25, 0.25, 0.25)
WHITE = (1.0, 1.0, 1.0)

_FONTS: dict[bool, pymupdf.Font] = {}
_ADVANCE: dict[tuple[bool, str], float] = {}


def W(text: str, size: float, bold: bool = False) -> float:
    """The width of ``text``, from each character's advance: measured once per character,
    which a binder of a thousand pages needs."""
    total = 0.0
    for ch in plain(text):
        step = _ADVANCE.get((bold, ch))
        if step is None:
            font = _FONTS.get(bold) or _FONTS.setdefault(
                bold, pymupdf.Font("hebo" if bold else "helv")
            )
            step = _ADVANCE[(bold, ch)] = font.glyph_advance(ord(ch))
        total += step
    return total * size


def label(c, x, y, text, size=10.0, *, bold=False, color=BLACK, align="left", width=0.0) -> None:
    """One line of text with its baseline at ``y``; shrunk, then cut, to ``width``."""
    text = plain(text)
    if not text:
        return
    while width and W(text, size, bold) > width and size > 6.5:
        size -= 0.5
    while width and W(text, size, bold) > width and len(text) > 4:
        text = text[:-4] + "..."
    w = W(text, size, bold) if align != "left" else 0.0
    x -= w / 2 if align == "center" else w if align == "right" else 0
    c.insert_text((x, y), text, fontsize=size, fontname="hebo" if bold else "helv", color=color)


_ORDER = str.maketrans({"å": "{", "ä": "|", "ö": "}"})


def sort_key(text: str) -> str:
    """Swedish order: å, ä and ö after z."""
    return text.casefold().translate(_ORDER)


def wrap(text: str, width: float, size: float, bold: bool = False) -> list[str]:
    """``text`` as lines no wider than ``width``; a word that is too long is cut."""
    out: list[str] = []
    for paragraph in plain(text).replace("\t", " ").splitlines() or [""]:
        line = ""
        for word in paragraph.split():
            while W(word, size, bold) > width and len(word) > 1:
                n = len(word)
                while n > 1 and W(word[:n], size, bold) > width:
                    n -= 1
                if line:
                    out.append(line)
                    line = ""
                out.append(word[:n])
                word = word[n:]
            trial = f"{line} {word}" if line else word
            if W(trial, size, bold) <= width:
                line = trial
            else:
                out.append(line)
                line = word
        out.append(line)
    while len(out) > 1 and not out[-1]:
        out.pop()
    return out


class Canvas:
    """A page's drawing calls, gathered and written as one content stream."""

    def __init__(self, page: pymupdf.Page):
        self.page = page
        self.number = page.number
        self.shape = page.new_shape()

    def draw_rect(self, rect, color=BLACK, fill=None, width=1.0, dashes=None, radius=None):
        self.shape.draw_rect(pymupdf.Rect(rect), radius=radius)
        self.shape.finish(color=color, fill=fill, width=width, dashes=dashes)

    def draw_line(self, a, b, color=BLACK, width=1.0, dashes=None):
        self.shape.draw_line(pymupdf.Point(a), pymupdf.Point(b))
        self.shape.finish(color=color, width=width, dashes=dashes, closePath=False)

    def draw_polyline(
        self, points, color=BLACK, fill=None, width=1.0, closePath=False, dashes=None
    ):
        self.shape.draw_polyline([pymupdf.Point(p) for p in points])
        self.shape.finish(color=color, fill=fill, width=width, dashes=dashes, closePath=closePath)

    def draw_circle(self, center, radius, color=BLACK, fill=None, width=1.0, dashes=None):
        self.shape.draw_circle(pymupdf.Point(center), radius)
        self.shape.finish(color=color, fill=fill, width=width, dashes=dashes)

    def insert_text(self, point, text, fontsize=10.0, fontname="helv", color=BLACK):
        return self.shape.insert_text(
            pymupdf.Point(point), text, fontsize=fontsize, fontname=fontname, color=color
        )

    def commit(self) -> None:
        self.shape.commit()


def hatch(c: Canvas, rect, color=GREY, step: float = 2.5, width: float = 0.4) -> None:
    """Slanting lines over ``rect``, as one path."""
    x0, y0, x1, y1 = rect
    k = x0 + y0 + step
    while k < x1 + y1:
        a = (k - y1, y1) if k - y1 >= x0 else (x0, k - x0)
        b = (k - y0, y0) if k - y0 <= x1 else (x1, k - x1)
        c.shape.draw_line(pymupdf.Point(a), pymupdf.Point(b))
        k += step
    c.shape.finish(color=color, width=width, closePath=False)


@dataclass
class Tab:
    label: str
    name: str  # pages whose ``tab`` is this belong under it
    key: str  # the page the tab leads to


class Pages:
    """What the pages of a binder share while they are drawn.

    ``layout`` holds ``pages`` (each with ``kind``, ``key``, ``title`` and
    ``tab``) and, by page key, ``links`` and ``shown``.
    """

    def __init__(
        self,
        doc: pymupdf.Document,
        layout,
        width: float,
        height: float,
        tabs: list[Tab],
        name: str,
    ):
        self.doc = doc
        self.layout = layout
        self.w, self.h = width, height
        self.x0, self.x1 = LEFT, width - STRIP - 8
        self.bottom = height - FOOT
        self.name = name
        self.index = {ref.key: n for n, ref in enumerate(layout.pages)}
        self.tabs = [t for t in tabs if t.key in self.index]
        self.links: list[tuple[int, pymupdf.Rect, str]] = []
        self.page: Canvas = None
        self.ref = None
        self._kin: dict[str, list[str]] = {}
        for ref in layout.pages:
            self._kin.setdefault(ref.kind, []).append(ref.key)
        self._at = {key: n for keys in self._kin.values() for n, key in enumerate(keys)}

    # --- pages and links -------------------------------------------------------

    def start(self, ref) -> Canvas:
        self.page = Canvas(self.doc.new_page(width=self.w, height=self.h))
        self.ref = ref
        return self.page

    def end(self, legend: str = "") -> None:
        """The tabs and the foot, and the page's drawing written to it."""
        self.strip()
        self.foot(legend)
        self.page.commit()
        brand.stamp(self.page.page, brand.LEFT, self.h - 3 - brand.MINI, brand.MINI)

    def link(self, rect, key: str | None, body: bool = True) -> bool:
        """Note a link from ``rect`` to the page ``key``; False if there is no such page."""
        if key not in self.index:
            return False
        rect = pymupdf.Rect(rect)
        self.links.append((self.page.number, rect, key))
        if body:
            self.layout.links.setdefault(self.ref.key, []).append(tuple(rect))
        return True

    def finish_links(self) -> None:
        for number, rect, key in self.links:
            _link(self.doc[number], rect, self.index[key])

    def neighbours(self) -> tuple[str | None, str | None]:
        """The pages of the same kind before and after this one."""
        same = self._kin[self.ref.kind]
        i = self._at[self.ref.key]
        return (same[i - 1] if i else None, same[i + 1] if i + 1 < len(same) else None)

    # --- the bar, the tabs and the foot ----------------------------------------

    def text(self, x, y, text, size=10.0, **kw) -> None:
        label(self.page, x, y, text, size, **kw)

    def button(
        self, rect, label: str, key: str | None, here: bool = False, size=9.5, body: bool = False
    ) -> None:
        """A button to the page ``key``: dark for the page itself, pale where it leads nowhere."""
        rect = pymupdf.Rect(rect)
        if here:
            self.page.draw_rect(rect, color=DARK, fill=DARK, width=0.6)
            color = WHITE
        elif self.link(rect, key, body):
            self.page.draw_rect(rect, color=BLACK, width=0.6)
            color = BLACK
        else:
            self.page.draw_rect(rect, color=LIGHT, width=0.4)
            color = LIGHT
        self.text(
            (rect.x0 + rect.x1) / 2,
            (rect.y0 + rect.y1) / 2 + size * 0.35,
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
            wide = min(110.0, max(30.0, W(up[0], 9.5) + 14))
            self.button((right - wide, y0, right, y1), up[0], up[1])
            right -= wide + 4
        x = self.x0 + 64
        self.text(x, y1 - (8 if note else 4), title, 13, bold=True, width=right - x - 4)
        if note:
            self.text(x, y1 + 5, note, 7.5, color=GREY, width=right - x - 4)
        self.page.draw_line((self.x0, TOP - 4), (self.x1, TOP - 4), color=LIGHT, width=0.6)

    def strip(self) -> None:
        """Down the right edge: a tab per part of the binder."""
        if not self.tabs:
            return
        high = min(46.0, (self.h - 22 - TOP) / len(self.tabs))
        y = TOP + 6
        for tab in self.tabs:
            here = self.ref.tab == tab.name
            rect = (self.w - STRIP - 2, y, self.w - 2, y + high - 3)
            self.button(rect, tab.label, tab.key, here and self.ref.key == tab.key, size=7)
            if here and self.ref.key != tab.key:
                self.page.draw_line(
                    (self.w - STRIP - 2, y + high - 2),
                    (self.w - 2, y + high - 2),
                    color=BLACK,
                    width=2,
                )
            y += high

    def foot(self, legend: str = "") -> None:
        self.text(self.x1, self.h - 5, self.name, 7, color=GREY, align="right")
        if legend:
            room = self.x1 - self.x0 - 26 - W(self.name, 7) - 8
            self.text(self.x0 + 22, self.h - 9, legend, 7.5, color=GREY, width=room)

    # --- pieces ----------------------------------------------------------------

    def head(self, y: float, title: str, hint: str = "") -> float:
        """A heading with a pale rule under it; returns where the content goes on."""
        self.text(self.x0, y + 10, title, 10.5, bold=True)
        if hint:
            x = self.x0 + W(title, 10.5, True) + 8
            self.text(x, y + 10, hint, 7.5, color=GREY, width=self.x1 - x)
        self.page.draw_line((self.x0, y + 14), (self.x1, y + 14), color=LIGHT, width=0.5)
        return y + 19

    def nav(self) -> list[tuple[float, float, float, float]]:
        """Where ink is a tap and nothing else: the bar and the tabs."""
        return [(0.0, 0.0, self.w, TOP - 4), (self.w - STRIP - 4, 0.0, self.w, self.h)]
