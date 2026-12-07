"""A planner: its span of days, what is booked and to do, and how its pages lie.

The whole planner, with the layout of the revision it was built as, travels in
the notebook's PDF. Reading a notebook needs nothing but the notebook.

Pages have keys: ``2026`` a year, ``2026-12`` a month, ``2026-W50`` a week and
``2026-12-07`` a day. A place to write or cross on a page is its key and the
place: ``2026-12-07/h09`` the row of 09.00, ``2026-12-07/hel`` the row with no
time, ``2026-12-07/tidig`` and ``2026-12-07/sen`` the rows before and after the
hours, ``2026-12-07/t3`` the third task and ``2026-12-07/t3/klar`` its box,
``2026-W50/d3`` the line for a new booking on the week's Wednesday and
``2026-W50/u2`` the week's second task.

A booking is confirmed, tentative or declined. On a day's hours it is a frame
as tall as it is long; those at the same time stand side by side.
"""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel

from rmink.forms.model import Rect, Zone

FORMAT = "rmink/planner"
EMBEDDED = "rmink.planner.json"
AREA = "Kalender"
FIRST_HOUR, LAST_HOUR = 7, 19  # the hour rows of a day
EARLY, LATE = "tidig", "sen"  # the tall rows before and after them

Kind = Literal["year", "month", "week", "day"]
Status = Literal["confirmed", "tentative", "declined"]


class Booking(BaseModel):
    id: str
    day: dt.date
    start: int | None = None  # minutes from midnight; none: it has no time
    end: int | None = None
    text: str
    status: Status = "confirmed"
    part: str = ""  # with no time: "tidig" or "sen" if it was written in that row
    source: str = "platta"  # where it came from; a calendar to sync with later
    external_id: str = ""  # its id there
    unseen: bool = False  # made there from here, and that calendar has not shown it yet


class Task(BaseModel):
    id: str
    key: str  # the day or the week it is on
    slot: int  # its row, from 1
    text: str
    done: bool = False


class PageRef(BaseModel):
    kind: Kind
    key: str


class Shown(BaseModel):
    """Where a booking or a task is printed on a page: a line through it declines
    or removes it. Also the box in a booking's frame: a cross there confirms it."""

    id: str
    rect: Rect


class Lane(BaseModel):
    """The narrow column beside the hours of a day, where a line gives a booking's length."""

    x0: float
    x1: float
    y0: float  # the top of the first hour
    y1: float
    first: int  # the minute at y0
    per_hour: float  # pt


class Layout(BaseModel):
    """Set by :func:`rmink.planner.build.build_pdf`."""

    pages: list[PageRef] = []
    zones: dict[str, list[Zone]] = {}  # by kind of page: the same on every page of it
    nav: list[Rect] = []  # the buttons along the top and the right edge: ink there is a tap
    lane: Lane | None = None
    shown: dict[str, list[Shown]] = {}  # by page key
    confirm: dict[str, list[Shown]] = {}  # by page key: the boxes in the frames


class Planner(BaseModel):
    format: str = FORMAT
    version: int = 1
    rmink: str = ""
    name: str = "Kalender"
    first: dt.date
    last: dt.date
    bookings: list[Booking] = []
    tasks: list[Task] = []
    counter: int = 0  # the last number given to a booking or a task
    revision: int = 1
    built: dt.date | None = None  # the day this revision was made: the "now" to jump to
    device: str = "rm2"
    log: list[str] = []
    layout: Layout = Layout()

    def has(self, day: dt.date) -> bool:
        return self.first <= day <= self.last

    def on(self, day: dt.date) -> list[Booking]:
        """The day's bookings: those with no time first, then by start."""
        mine = [b for b in self.bookings if b.day == day]
        return sorted(mine, key=lambda b: (b.start is not None, b.start or 0, b.id))

    def task(self, key: str, slot: int) -> Task | None:
        return next((t for t in self.tasks if t.key == key and t.slot == slot), None)

    def tasks_on(self, key: str) -> list[Task]:
        return sorted((t for t in self.tasks if t.key == key), key=lambda t: t.slot)
