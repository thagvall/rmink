"""Lay a planner out as a PDF: year, month, week and day pages that link to each other.

The pages come in the order a swipe forward should take them: the years, the
months, then week by week, each week followed by its days.

Every page has the same two places to navigate from. Along the top: back and
forward among pages of its kind, its title, and buttons up to the week, the
month and the year. Down the right edge: tabs for its neighbours (a day's
week, a week's month), the months, the years and the day the revision was
made. Both keep clear of the tablet's toolbar on the left and its close
button in the top right corner.

The places to write and cross are the same on every page of a kind, so they
are kept once per kind in the layout.
"""

from __future__ import annotations

import datetime as dt
from importlib.metadata import version

import pymupdf

from rmink.devices import DeviceProfile
from rmink.forms import blocks
from rmink.forms.blocks import ANSWER, BLACK, BOX, GREY, LIGHT
from rmink.forms.build import CLOSE, LEFT, _link
from rmink.forms.model import Box, Zone
from rmink.planner import dates
from rmink.planner.dates import DAY, DAYS_LETTER, DAYS_SHORT, MONTHS, MONTHS_SHORT, clock
from rmink.planner.model import (
    EARLY,
    EMBEDDED,
    FIRST_HOUR,
    LAST_HOUR,
    LATE,
    Booking,
    Lane,
    Layout,
    PageRef,
    Planner,
    Shown,
)
from rmink.workbook.build import page_size, plain

STRIP = 24.0  # pt, the width of the tabs down the right edge
BAR = (8.0, 30.0)  # pt, the top and bottom of the buttons along the top
TOP = 45.0  # pt, where a page's content starts
ROW = 24.0  # pt, an hour of a day
TASK = 27.0  # pt, a task's row
WEEK_ROW = 60.0  # pt, a day of a week
NARROWEST = 400.0  # pt: a narrower page has no room for a day
SHADE = (0.92, 0.92, 0.92)
DARK = (0.25, 0.25, 0.25)
WHITE = (1.0, 1.0, 1.0)


def page_plan(first: dt.date, last: dt.date) -> list[PageRef]:
    """The pages of a planner from ``first`` to ``last``, in order."""
    pages = [PageRef(kind="year", key=str(y)) for y in range(first.year, last.year + 1)]
    month = dt.date(first.year, first.month, 1)
    while month <= last:
        pages.append(PageRef(kind="month", key=dates.month_key(month)))
        month = dates.month_ends(dates.month_key(month), last=True) + DAY
    week = dates.monday(first)
    while week <= last:
        pages.append(PageRef(kind="week", key=dates.week_key(week)))
        for n in range(7):
            day = week + n * DAY
            if first <= day <= last:
                pages.append(PageRef(kind="day", key=day.isoformat()))
        week += 7 * DAY
    return pages


def booking_text(b: Booking, short: bool = False) -> str:
    """ "09.00–10.30 Möte", or "09.00 Möte" where room is short."""
    if b.start is None:
        return b.text
    if short or b.end is None:
        return f"{clock(b.start)} {b.text}"
    return f"{clock(b.start)}–{clock(b.end)} {b.text}"


class _Draw:
    """What the pages share while they are drawn."""

    def __init__(self, planner: Planner, doc: pymupdf.Document, width: float, height: float):
        self.p = planner
        self.doc = doc
        self.w, self.h = width, height
        self.x0, self.x1 = LEFT, width - STRIP - 8
        self.index = {ref.key: n for n, ref in enumerate(planner.layout.pages)}
        self.links: list[tuple[int, pymupdf.Rect, str]] = []
        self.special: dict[dt.date, str] = {}
        for year in range(planner.first.year - 1, planner.last.year + 2):
            self.special.update(dates.holidays(year))
        self.months = [r.key for r in planner.layout.pages if r.kind == "month"]
        self.years = [r.key for r in planner.layout.pages if r.kind == "year"]

    def red(self, day: dt.date) -> bool:
        return day.weekday() == 6 or day in self.special

    def link(self, page: pymupdf.Page, rect, key: str | None) -> bool:
        if key not in self.index:
            return False
        self.links.append((page.number, pymupdf.Rect(rect), key))
        return True

    def button(self, page, rect, label: str, key: str | None, here: bool = False, size=9.5):
        """A button to the page ``key``: dark for the page itself, pale where it leads nowhere."""
        rect = pymupdf.Rect(rect)
        if here:
            page.draw_rect(rect, color=DARK, fill=DARK, width=0.6)
            color = WHITE
        elif self.link(page, rect, key):
            page.draw_rect(rect, color=BLACK, width=0.6)
            color = BLACK
        else:
            page.draw_rect(rect, color=LIGHT, width=0.4)
            color = LIGHT
        blocks._label(
            page, (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2 + size * 0.35, label, size,
            color=color, align="center", width=rect.width - 2,
        )  # fmt: skip

    def arrow(self, page, rect, way: int, key: str | None) -> None:
        rect = pymupdf.Rect(rect)
        on = self.link(page, rect, key)
        page.draw_rect(rect, color=BLACK if on else LIGHT, width=0.6 if on else 0.4)
        cx, cy = (rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2
        tip = (cx + way * 5, cy)
        back = cx - way * 4
        page.draw_polyline(
            [tip, (back, cy - 6), (back, cy + 6)], color=None, fill=BLACK if on else LIGHT,
            closePath=True,
        )  # fmt: skip

    def bar(self, page, title: str, note: str, prev, nxt, ups: list[tuple[str, str]]) -> None:
        """Along the top: back, forward, the title, and the pages above this one."""
        y0, y1 = BAR
        self.arrow(page, (self.x0, y0, self.x0 + 26, y1), -1, prev)
        self.arrow(page, (self.x0 + 30, y0, self.x0 + 56, y1), 1, nxt)
        right = self.w - CLOSE
        for label, key in reversed(ups):
            wide = max(30.0, blocks._width(label, 9.5) + 14)
            self.button(page, (right - wide, y0, right, y1), label, key)
            right -= wide + 4
        x = self.x0 + 64
        blocks._label(page, x, y1 - 6, title, 13, bold=True, width=right - x - 4)
        if note:
            blocks._label(page, x, y1 + 8, note, 7.5, color=GREY, width=right - x - 4)
        page.draw_line((self.x0, TOP - 4), (self.x1, TOP - 4), color=LIGHT, width=0.6)

    def strip(self, page, groups: list[list[tuple[str, str | None, bool]]]) -> None:
        """Down the right edge: tabs in groups, each (label, page key, is this page)."""
        groups = [g for g in groups if g]
        tabs = sum(len(g) for g in groups)
        gaps = 8.0 * (len(groups) - 1)
        high = min(28.0, (self.h - 22 - TOP - gaps) / max(1, tabs))
        y = TOP + 6
        for group in groups:
            for label, key, here in group:
                self.button(page, (self.w - STRIP - 2, y, self.w - 2, y + high - 2), label, key,
                            here, size=8)  # fmt: skip
                y += high
            y += 8.0

    def tabs(self, here: str) -> list[list[tuple[str, str | None, bool]]]:
        """The months, the years and the day of the revision, for every strip."""
        months = [(MONTHS_SHORT[int(k[5:]) - 1], k, k == here) for k in self.months]
        years = [(k, k, k == here) for k in self.years]
        now = []
        if self.p.built and self.p.has(self.p.built):
            key = self.p.built.isoformat()
            now = [(f"{self.p.built.day}/{self.p.built.month}", key, key == here)]
        return [months, years, now]

    def typed(self, page, key: str, entry: str, x, y, text, size, width, color=ANSWER) -> None:
        """Print a booking or a task, and note where: a line through it removes it."""
        text = plain(text)
        while blocks._width(text, size) > width and len(text) > 4:
            text = text[:-4] + "..."
        blocks._label(page, x, y, text, size, color=color)
        rect = (x, y - size + 1, x + blocks._width(text, size), y + 2)
        self.p.layout.shown.setdefault(key, []).append(Shown(id=entry, rect=rect))

    def tasks(self, page, key: str, zones: list[Zone], top: float, rows: int, prefix: str) -> None:
        """Two columns of rows to write a task on, each with a box to cross when done."""
        wide = (self.x1 - self.x0 - 10) / 2
        for slot in range(1, 2 * rows + 1):
            column, row = divmod(slot - 1, rows)
            x, y = self.x0 + column * (wide + 10), top + row * TASK
            blocks._label(page, x, y + 17, str(slot), 7, color=GREY)
            box = pymupdf.Rect(x + 9, y + 5, x + 9 + BOX, y + 5 + BOX)
            page.draw_rect(box, color=BLACK, width=0.8)
            page.draw_line((x + 31, y + 22), (x + wide, y + 22), color=LIGHT, width=0.5,
                           dashes="[1 2] 0")  # fmt: skip
            what = f"Uppgift {slot}" if prefix == "t" else f"Veckans uppgift {slot}"
            zones.append(
                Zone(id=f"{prefix}{slot}", what=what, kind="write",
                     rect=(x + 29, y + 1, x + wide, y + TASK - 1))
            )  # fmt: skip
            zones.append(
                Zone(id=f"{prefix}{slot}/klar", what=f"{what}: klar", kind="choice",
                     rect=tuple(box), boxes=[Box(text="klar", rect=tuple(box))])
            )  # fmt: skip
            task = self.p.task(key, slot)
            if task is None:
                continue
            if task.done:
                blocks._cross(page, ((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2), BOX / 2 - 3)
            self.typed(page, key, task.id, x + 31, y + 15, task.text, 9.5, wide - 33,
                       GREY if task.done else ANSWER)  # fmt: skip


# --- a day -------------------------------------------------------------------


def _day(d: _Draw, page: pymupdf.Page, day: dt.date) -> list[Zone]:
    key = day.isoformat()
    week = dates.monday(day)
    title = f"{dates.day_title(day)} · v {day.isocalendar().week}"
    ups = [("Vecka", dates.week_key(day)), ("Månad", dates.month_key(day)), ("År", str(day.year))]
    d.bar(page, title, d.special.get(day, ""), (day - DAY).isoformat(), (day + DAY).isoformat(),
          ups)  # fmt: skip
    days = [
        (
            f"{DAYS_LETTER[n]} {(week + n * DAY).day}",
            (week + n * DAY).isoformat(),
            n == day.weekday(),
        )
        for n in range(7)
    ]
    d.strip(page, [days, *d.tabs(key)])

    x0, x1 = d.x0, d.x1
    text_x = x0 + 50
    zones: list[Zone] = []
    hours = range(FIRST_HOUR, LAST_HOUR + 1)
    # The rows: no time, the early hours as one tall row, an hour each, and the late ones.
    rows = [("hel", "Hela dagen", ["Hela", "dagen"], ROW)]
    rows.append((EARLY, f"00-{FIRST_HOUR:02d}", [f"00-{FIRST_HOUR:02d}"], 2 * ROW))
    rows += [(f"h{h:02d}", f"{h:02d}.00", [f"{h:02d}.00"], ROW) for h in hours]
    rows.append((LATE, f"{LAST_HOUR + 1}-24", [f"{LAST_HOUR + 1}-24"], 2 * ROW))
    tops: dict[str, float] = {}
    y = TOP
    for row, what, labels, high in rows:
        tops[row] = y
        page.draw_line((x0, y), (x1, y), color=LIGHT, width=0.4)
        small = len(labels) > 1
        for i, label in enumerate(labels):
            blocks._label(page, x0, y + (10 if small else 11) + i * 9, label,
                          7.5 if small else 8.5, color=GREY)  # fmt: skip
        zones.append(
            Zone(id=row, what=what, kind="write", rect=(text_x - 2, y + 1, x1, y + high - 1))
        )
        y += high
    bottom = y
    page.draw_line((x0, bottom), (x1, bottom), color=LIGHT, width=0.4)

    lane = Lane(x0=x0 + 32, x1=x0 + 46, y0=tops[f"h{FIRST_HOUR:02d}"], y1=tops[LATE],
                first=FIRST_HOUR * 60, per_hour=ROW)  # fmt: skip
    d.p.layout.lane = lane
    page.draw_rect((lane.x0, lane.y0, lane.x1, lane.y1), color=LIGHT, width=0.4,
                   fill=(0.96, 0.96, 0.96))  # fmt: skip
    for n in range(len(hours)):
        half = lane.y0 + n * ROW + ROW / 2
        page.draw_line((lane.x0, half), (lane.x0 + 4, half), color=LIGHT, width=0.4)
        if n:
            page.draw_line((lane.x0, lane.y0 + n * ROW), (lane.x1, lane.y0 + n * ROW),
                           color=LIGHT, width=0.4)  # fmt: skip

    booked: dict[str, list[Booking]] = {}
    ends = [0, 0]  # where the last bar in each half of the lane stops
    first, after = FIRST_HOUR * 60, (LAST_HOUR + 1) * 60
    for b in d.p.on(day):
        if b.start is None:
            booked.setdefault(b.part or "hel", []).append(b)
            continue
        if not first <= b.start < after:
            booked.setdefault(EARLY if b.start < first else LATE, []).append(b)
            continue
        booked.setdefault(f"h{b.start // 60:02d}", []).append(b)
        end = min(b.end or b.start + 60, after)
        half = 0 if b.start >= ends[0] else 1
        ends[half] = end
        bx = lane.x0 + 2 + half * 6
        page.draw_rect(
            (bx, lane.y0 + (b.start - lane.first) / 60 * ROW + 1, bx + 4,
             lane.y0 + (end - lane.first) / 60 * ROW - 1),
            color=None, fill=ANSWER,
        )  # fmt: skip
    if "hel" in booked:  # the whole day: a line down past every hour
        page.draw_rect((x0 + 26, tops[EARLY] + 1, x0 + 29, bottom - 1), color=None, fill=ANSWER)
    for row, items in booked.items():
        room = 4 if row in (EARLY, LATE) else 2  # lines of print in the row
        for i, b in enumerate(items[:room]):
            more = f"  (+{len(items) - room} till)" if i == room - 1 and len(items) > room else ""
            d.typed(page, key, b.id, text_x, tops[row] + 10 + i * 11, booking_text(b) + more, 9,
                    x1 - text_x)  # fmt: skip

    blocks._label(page, x0, bottom + 14, "Uppgifter", 10, bold=True)
    d.tasks(page, key, zones, bottom + 19, 3, "t")
    return zones


# --- a week ------------------------------------------------------------------


def _week(d: _Draw, page: pymupdf.Page, monday: dt.date) -> list[Zone]:
    key = dates.week_key(monday)
    days = [monday + n * DAY for n in range(7)]
    inside = [day for day in days if d.p.has(day)] or days
    month = dates.month_key(inside[0])
    ups = [("Månad", month), ("År", month[:4])]
    d.bar(page, dates.week_title(monday), "", dates.week_key(monday - 7 * DAY),
          dates.week_key(monday + 7 * DAY), ups)  # fmt: skip
    weeks = []
    first = dates.monday(dates.month_ends(month))
    while first <= dates.month_ends(month, last=True):
        wk = dates.week_key(first)
        weeks.append((f"v {first.isocalendar().week}", wk, wk == key))
        first += 7 * DAY
    d.strip(page, [weeks, *d.tabs(key)])

    x0, x1 = d.x0, d.x1
    text_x = x0 + 50
    zones: list[Zone] = []
    for n, day in enumerate(days):
        top = TOP + n * WEEK_ROW
        within = d.p.has(day)
        page.draw_line((x0, top), (x1, top), color=LIGHT, width=0.4)
        blocks._label(page, x0, top + 11, DAYS_SHORT[n], 8, color=GREY)
        blocks._label(page, x0, top + 29, str(day.day), 15, bold=True,
                      color=BLACK if within else LIGHT)  # fmt: skip
        blocks._label(page, x0, top + 40, d.special.get(day, ""), 6, color=GREY, width=46)
        zones.append(
            Zone(id=f"d{n + 1}", what=f"{dates.DAYS[n].capitalize()}, raden Ny", kind="write",
                 rect=(text_x - 2, top + 34, x1, top + WEEK_ROW - 1))
        )  # fmt: skip
        if not within:
            continue
        d.link(page, (x0, top + 2, x0 + 46, top + WEEK_ROW - 2), day.isoformat())
        booked = d.p.on(day)
        for i, b in enumerate(booked[:3]):
            if i == 2 and len(booked) > 3:
                blocks._label(page, text_x, top + 30, f"+{len(booked) - 2} till", 8.5, color=GREY)
                break
            d.typed(page, key, b.id, text_x, top + 10 + i * 10, booking_text(b, short=True), 8.5,
                    x1 - text_x - 50)  # fmt: skip
        todo = d.p.tasks_on(day.isoformat())
        if todo:
            done = sum(t.done for t in todo)
            blocks._label(page, x1, top + 10, f"{done}/{len(todo)} klara", 7.5, color=GREY,
                          align="right")  # fmt: skip
        blocks._label(page, text_x, top + 52, "Ny:", 7, color=GREY)
        page.draw_line((text_x + 16, top + 55), (x1, top + 55), color=LIGHT, width=0.5,
                       dashes="[1 2] 0")  # fmt: skip
    bottom = TOP + 7 * WEEK_ROW
    page.draw_line((x0, bottom), (x1, bottom), color=LIGHT, width=0.4)
    blocks._label(page, x0, bottom + 14, "Veckans uppgifter", 10, bold=True)
    d.tasks(page, key, zones, bottom + 19, 3, "u")
    return zones


# --- a month -----------------------------------------------------------------


def _month(d: _Draw, page: pymupdf.Page, first: dt.date) -> list[Zone]:
    key = dates.month_key(first)
    last = dates.month_ends(key, last=True)
    title = f"{MONTHS[first.month - 1].capitalize()} {first.year}"
    d.bar(page, title, "", dates.month_key(first - DAY), dates.month_key(last + DAY),
          [("År", str(first.year))])  # fmt: skip
    d.strip(page, d.tabs(key))

    x0, x1 = d.x0, d.x1
    week_w = 24.0
    cell_w = (x1 - x0 - week_w) / 7
    blocks._label(page, x0 + week_w / 2, TOP + 10, "v", 8, color=GREY, align="center")
    for n, name in enumerate(DAYS_SHORT):
        blocks._label(page, x0 + week_w + (n + 0.5) * cell_w, TOP + 10, name, 8, color=GREY,
                      align="center")  # fmt: skip
    weeks = []
    monday = dates.monday(first)
    while monday <= last:
        weeks.append(monday)
        monday += 7 * DAY
    grid = TOP + 16
    cell_h = min(100.0, (d.h - 20 - grid) / len(weeks))
    for r, monday in enumerate(weeks):
        y = grid + r * cell_h
        d.button(page, (x0, y, x0 + week_w - 3, y + cell_h - 3), str(monday.isocalendar().week),
                 dates.week_key(monday), size=9)  # fmt: skip
        for c in range(7):
            day = monday + c * DAY
            x = x0 + week_w + c * cell_w
            rect = pymupdf.Rect(x, y, x + cell_w, y + cell_h)
            mine = day.month == first.month
            page.draw_rect(
                rect, color=LIGHT, width=0.5, fill=SHADE if mine and d.red(day) else None
            )
            linked = d.link(page, rect, day.isoformat())
            blocks._label(page, x + 4, y + 13, str(day.day), 11, bold=True,
                          color=BLACK if mine and linked else LIGHT)  # fmt: skip
            if not mine:
                continue
            blocks._label(page, x + 19, y + 11, d.special.get(day, ""), 5.5, color=GREY,
                          width=cell_w - 21)  # fmt: skip
            booked = d.p.on(day)
            for i, b in enumerate(booked[:4]):
                if i == 3 and len(booked) > 4:
                    blocks._label(page, x + 3, y + 51, f"+{len(booked) - 3} till", 6.5, color=GREY)
                    break
                hour = f"{b.start // 60:02d} " if b.start is not None else ""
                d.typed(page, key, b.id, x + 3, y + 24 + i * 9, hour + b.text, 6.5, cell_w - 6)
            todo = d.p.tasks_on(day.isoformat())
            if todo:
                done = sum(t.done for t in todo)
                blocks._label(page, x + cell_w - 3, y + cell_h - 4, f"{done}/{len(todo)}", 6,
                              color=GREY, align="right")  # fmt: skip
    return []


# --- a year ------------------------------------------------------------------


def _year(d: _Draw, page: pymupdf.Page, year: int) -> list[Zone]:
    key = str(year)
    d.bar(page, key, "", str(year - 1), str(year + 1), [])
    months, years, now = d.tabs(key)
    d.strip(page, [years, months, now])

    top = TOP + 2
    wide = (d.x1 - d.x0) / 3
    high = (d.h - 18 - top) / 4
    cell_w, cell_h = (wide - 12) / 7, (high - 34) / 6
    booked = {b.day for b in d.p.bookings}
    for m in range(1, 13):
        x = d.x0 + (m - 1) % 3 * wide
        y = top + (m - 1) // 3 * high
        month = f"{year}-{m:02d}"
        d.button(page, (x, y + 1, x + wide - 12, y + 16), MONTHS[m - 1].capitalize(), month,
                 size=9.5)  # fmt: skip
        for n, letter in enumerate(DAYS_LETTER):
            blocks._label(page, x + (n + 0.5) * cell_w, y + 26, letter, 6.5, color=GREY,
                          align="center")  # fmt: skip
        day = dt.date(year, m, 1)
        row = 0
        while day.month == m:
            cx, cy = x + day.weekday() * cell_w, y + 30 + row * cell_h
            linked = d.link(page, (cx, cy, cx + cell_w, cy + cell_h), day.isoformat())
            color = BLACK if linked else LIGHT
            blocks._label(page, cx + cell_w / 2, cy + cell_h / 2 + 2.5, str(day.day), 7.5,
                          bold=d.red(day), color=color, align="center")  # fmt: skip
            if day in booked:
                page.draw_circle((cx + cell_w / 2, cy + cell_h - 2.5), 1.0, color=None, fill=ANSWER)
            if day == d.p.built:
                page.draw_circle((cx + cell_w / 2, cy + cell_h / 2), min(cell_w, cell_h) / 2 - 1,
                                 color=BLACK, width=0.6)  # fmt: skip
            if day.weekday() == 6:
                row += 1
            day += DAY
    return []


# --- the whole planner -------------------------------------------------------


def page_title(ref: PageRef) -> str:
    """A page's key in words."""
    if ref.kind == "day":
        return dates.day_title(dt.date.fromisoformat(ref.key))
    if ref.kind == "week":
        return dates.week_title(dates.week_monday(ref.key))
    if ref.kind == "month":
        return f"{MONTHS[int(ref.key[5:]) - 1].capitalize()} {ref.key[:4]}"
    return ref.key


def build_pdf(planner: Planner, device: DeviceProfile) -> bytes:
    """The planner as PDF bytes; sets its layout."""
    width, height = page_size(device)
    if width < NARROWEST:
        raise ValueError(f"The pages of {device.key} are too narrow for a planner")
    planner.layout = Layout(pages=page_plan(planner.first, planner.last))
    planner.layout.nav = [(0.0, 0.0, width, TOP - 4), (width - STRIP - 4, 0.0, width, height)]
    doc = pymupdf.open()
    d = _Draw(planner, doc, width, height)
    for ref in planner.layout.pages:
        page = doc.new_page(width=width, height=height)
        if ref.kind == "day":
            zones = _day(d, page, dt.date.fromisoformat(ref.key))
        elif ref.kind == "week":
            zones = _week(d, page, dates.week_monday(ref.key))
        elif ref.kind == "month":
            zones = _month(d, page, dates.month_ends(ref.key))
        else:
            zones = _year(d, page, int(ref.key))
        planner.layout.zones.setdefault(ref.kind, zones)
        blocks._label(page, d.x1, height - 5, f"{planner.name} r{planner.revision:02d}", 7,
                      color=GREY, align="right")  # fmt: skip
    for number, rect, key in d.links:
        _link(doc[number], rect, d.index[key])
    doc.set_toc(
        [
            [1, page_title(ref), n + 1]
            for n, ref in enumerate(planner.layout.pages)
            if ref.kind in ("year", "month")
        ]
    )
    planner.rmink = version("rmink")
    planner.device = device.key
    doc.embfile_add(EMBEDDED, planner.model_dump_json().encode())
    return doc.tobytes(garbage=3, deflate=True)
