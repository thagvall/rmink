"""Read a planner notebook from the tablet.

Without a model: a cross in a task's box or in the box of a booking's frame
(it is confirmed), a line down the lane beside the hours (a booking's length)
and a straight line through a booking or a task (decline or remove it). What
is written by hand comes out as one image per page with new ink, with the
places on it that were written in; a reader gives the texts back by id and
:func:`apply` makes them bookings and tasks.

Ink on the buttons is a tap on a link and is dropped. Other ink that is not
read stays on its page in the next revision.
"""

from __future__ import annotations

import datetime as dt
import io
import re
import zipfile
from dataclasses import dataclass, field

import pymupdf

from rmink.bridge.ink_pdf import ERASERS
from rmink.bridge.takeoff import _straight
from rmink.devices import DeviceProfile, get_device
from rmink.forms.model import Zone
from rmink.forms.read import Unclear, _field, _inside
from rmink.model import Stroke
from rmink.planner import dates
from rmink.planner.build import page_title
from rmink.planner.dates import DAY, clock
from rmink.planner.model import (
    EARLY,
    EMBEDDED,
    FORMAT,
    LATE,
    Booking,
    PageRef,
    Planner,
    Task,
)
from rmink.planner.sync import Taken
from rmink.workbook.read import DOT, FILLED, _bounds_pt, coverage, read_choices, read_ink

SNAP = 30  # minutes a length is rounded to
MIN_LINE = 10.0  # pt: a shorter stroke in the lane is no length
STRIKE_HIGH = 8.0  # pt: a line through printed text is flatter than this,
SLANT = 0.12  # or, when it is long, than this share of its length
SMALL = 6.0  # pt: a smaller stroke is a dot or an accent of the writing beside it


@dataclass
class Field:
    id: str
    label: str


@dataclass
class PageImage:
    """A page with new handwriting, and the places on it that were written in."""

    key: str
    title: str
    png: bytes
    fields: list[Field]


@dataclass
class Reading:
    planner: Planner  # as it was sent
    name: str = ""  # the notebook's name on the tablet
    boxes: dict[str, bool] = field(default_factory=dict)  # a task's place: done or taken back
    spans: dict[str, tuple[int, int]] = field(default_factory=dict)  # an hour row: start, end
    struck: list[str] = field(default_factory=list)  # ids of bookings and tasks with a line through
    confirmed: list[str] = field(default_factory=list)  # ids of bookings crossed in their frame
    pages: list[PageImage] = field(default_factory=list)
    unclear: list[Unclear] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    added_pages: int = 0
    taken: Taken | None = None  # what came from another calendar, when the reading was finished
    taken_all: list[Taken] = field(default_factory=list)  # and from each, when there are several
    # The ink, by what it is. Marks and writing that become print leave the page.
    written: dict[str, list[Stroke]] = field(default_factory=dict)  # by place written in
    # "<place>/klar", "<row>/span", "<page>/<booking>/ok"
    marks: dict[str, list[Stroke]] = field(default_factory=dict)
    loose: dict[str, list[Stroke]] = field(default_factory=dict)  # by page key: it stays

    def fields(self) -> list[Field]:
        return [f for page in self.pages for f in page.fields]


def embedded(notebook: bytes) -> Planner:
    try:
        with zipfile.ZipFile(io.BytesIO(notebook)) as zf:
            name = next((n for n in zf.namelist() if n.endswith(".pdf")), None)
            doc = pymupdf.open(stream=zf.read(name), filetype="pdf") if name else None
    except zipfile.BadZipFile:
        doc = None
    if doc is None or EMBEDDED not in doc.embfile_names():
        raise ValueError("Den här anteckningsboken är ingen kalender från rmink")
    planner = Planner.model_validate_json(doc.embfile_get(EMBEDDED))
    if planner.format != FORMAT:
        raise ValueError("Den här anteckningsboken är ingen kalender från rmink")
    return planner


def _centre(s: Stroke, device: DeviceProfile) -> tuple[float, float]:
    x0, y0, x1, y1 = _bounds_pt(s, device)
    return (x0 + x1) / 2, (y0 + y1) / 2


def _size(s: Stroke, device: DeviceProfile) -> float:
    x0, y0, x1, y1 = _bounds_pt(s, device)
    return max(x1 - x0, y1 - y0)


def _zone_day(ref: PageRef, zone: Zone) -> dt.date | None:
    """The day a week's line for a new booking is for."""
    if ref.kind == "week" and zone.id.startswith("d"):
        return dates.week_monday(ref.key) + (int(zone.id[1:]) - 1) * DAY
    return None


def _label(ref: PageRef, zone: Zone) -> str:
    """What a place is called on its own page: a week's line names its day."""
    day = _zone_day(ref, zone)
    return f"{dates.day_title(day)}, raden Ny" if day else zone.what


def _strikes(r: Reading, key: str, strokes: list[Stroke], device) -> list[Stroke]:
    """A straight line through printed text removes it; returns the other strokes."""
    rest = []
    for s in strokes:
        x0, y0, x1, y1 = _bounds_pt(s, device)
        hit = None
        if y1 - y0 <= max(STRIKE_HIGH, SLANT * (x1 - x0)) and _straight(s) is not None:
            for shown in r.planner.layout.shown.get(key, []):
                wide = shown.rect[2] - shown.rect[0]
                through = _inside(((x0 + x1) / 2, (y0 + y1) / 2), shown.rect, 3.0)
                if through and x1 - x0 >= max(20.0, 0.5 * wide):
                    hit = shown
                    break
        if hit is None:
            rest.append(s)
        elif hit.id not in r.struck:
            r.struck.append(hit.id)
    return rest


def _confirms(r: Reading, key: str, strokes: list[Stroke], device) -> list[Stroke]:
    """Crosses in the boxes of the bookings' frames; returns the other strokes."""
    rest = list(strokes)
    for box in r.planner.layout.confirm.get(key, []):
        ink = [s for s in rest if _inside(_centre(s, device), box.rect, 2.0)]
        if not ink or all(_size(s, device) < DOT for s in ink):
            continue
        # The box is small, so a cross covers much of it: any mark that does not fill it counts.
        if coverage(ink, box.rect, device) >= FILLED:
            r.unclear.append(Unclear(f"{key}/{box.id}", key, "rutan i ramen är ifylld"))
            continue
        if box.id not in r.confirmed:
            r.confirmed.append(box.id)
        r.marks[f"{key}/{box.id}/ok"] = ink
        rest = [s for s in rest if not any(s is i for i in ink)]
    return rest


def _lengths(r: Reading, key: str, strokes: list[Stroke], device) -> list[Stroke]:
    """Lines down the lane beside the hours; returns the other strokes."""
    lane = r.planner.layout.lane
    if lane is None:
        return strokes
    rest, found = [], {}
    for s in strokes:
        x0, y0, x1, y1 = _bounds_pt(s, device)
        # Not past its right edge: a "1" that starts the writing beside it is no length.
        beside = lane.x0 - 4 <= (x0 + x1) / 2 <= lane.x1 + 1
        if not (beside and y1 - y0 >= MIN_LINE and x1 - x0 <= 18 and y1 > lane.y0 and y0 < lane.y1):
            rest.append(s)
            continue
        ends = [lane.first + (y - lane.y0) / lane.per_hour * 60 for y in (y0, y1)]
        last = lane.first + round((lane.y1 - lane.y0) / lane.per_hour) * 60  # where the lane ends
        start = min(max(round(ends[0] / SNAP) * SNAP, lane.first), last - SNAP)
        end = min(max(round(ends[1] / SNAP) * SNAP, start + SNAP), last)
        found.setdefault(f"{key}/h{start // 60:02d}", []).append((start, end, s))
    for row, lines in found.items():
        if len(lines) > 1:
            r.unclear.append(Unclear(row, f"{key} {row[-2:]}.00", "flera streck från samma timme"))
            rest.extend(s for _, _, s in lines)
            continue
        start, end, s = lines[0]
        r.spans[row] = (start, end)
        r.marks[f"{row}/span"] = [s]
    return rest


def _boxes(r: Reading, ref: PageRef, n: int, zones, strokes: list[Stroke], device) -> list[Stroke]:
    """Crosses in the tasks' boxes; returns the other strokes."""
    rest = list(strokes)
    for zone in zones:
        if zone.kind != "choice":
            continue
        ink = [s for s in rest if _inside(_centre(s, device), zone.rect, 2.0)]
        if not ink or all(_size(s, device) < DOT for s in ink):
            continue
        place = f"{ref.key}/{zone.id}"
        chosen = read_choices(_field(zone, n), ink, device)
        if chosen is None:
            r.unclear.append(Unclear(place, zone.what, "bläcket i rutan gick inte att läsa"))
            continue
        r.boxes[place.removesuffix("/klar")] = bool(chosen)
        r.marks[place] = ink
        rest = [s for s in rest if not any(s is i for i in ink)]
    return rest


def _writing(r: Reading, ref: PageRef, zones, strokes: list[Stroke], device) -> list[Stroke]:
    """What was written in the places to write; returns the other strokes."""
    places = [
        z for z in zones
        if z.kind == "write" and ((day := _zone_day(ref, z)) is None or r.planner.has(day))
    ]  # fmt: skip
    taken: dict[str, list[Stroke]] = {}
    small = []
    for s in strokes:
        if _size(s, device) < SMALL:
            small.append(s)
            continue
        zone = next((z for z in places if _inside(_centre(s, device), z.rect, 1.0)), None)
        if zone is not None:
            taken.setdefault(zone.id, []).append(s)
    rest = [s for s in strokes if _size(s, device) >= SMALL and not any(
        s is t for ink in taken.values() for t in ink
    )]  # fmt: skip
    for s in small:  # a dot belongs to the writing it is beside
        at = _centre(s, device)
        home = None
        for zone_id, ink in taken.items():
            bounds = [_bounds_pt(t, device) for t in ink]
            box = (
                min(b[0] for b in bounds), min(b[1] for b in bounds),
                max(b[2] for b in bounds), max(b[3] for b in bounds),
            )  # fmt: skip
            if _inside(at, box, SMALL):
                home = zone_id
                break
        if home is not None:
            taken[home].append(s)
        elif _size(s, device) >= DOT:
            rest.append(s)
    for zone in places:
        if zone.id in taken:
            r.written[f"{ref.key}/{zone.id}"] = taken[zone.id]
    return rest


def _image(pdf: pymupdf.Document, n: int, strokes: list[Stroke], device, nav) -> bytes:
    """The page with its new handwriting drawn on, without the buttons."""
    page = pdf[n]
    k = 72 / device.dpi
    for s in strokes:
        pts = [(float(x) * k, float(y) * k) for x, y in s.points]
        if len(pts) == 1:
            pts.append((pts[0][0] + 0.3, pts[0][1]))
        page.draw_polyline(pts, color=(0, 0, 0), width=max(s.width * k, 0.8))
    clip = pymupdf.Rect(0, nav[0][3] - 34, nav[1][0], page.rect.height)
    return page.get_pixmap(clip=clip, dpi=130).tobytes("png")


def read_planner(notebook: bytes) -> Reading:
    """What was marked and written on a planner notebook from the tablet."""
    planner = embedded(notebook)
    device = get_device(planner.device)
    ink = read_ink(notebook, device)
    r = Reading(planner, ink.name, added_pages=ink.added_pages)
    layout = planner.layout
    pdf = pymupdf.open(stream=ink.pdf, filetype="pdf")
    for n, ref in enumerate(layout.pages):
        strokes = [s for s in ink.pages.get(n, []) if s.pen not in ERASERS]
        strokes = [
            s
            for s in strokes
            if not any(_inside(_centre(s, device), nav, 0.0) for nav in layout.nav)
        ]
        if not strokes:
            continue
        zones = layout.zones.get(ref.kind, [])
        strokes = _strikes(r, ref.key, strokes, device)
        if ref.kind == "day":
            strokes = _confirms(r, ref.key, strokes, device)
            strokes = _lengths(r, ref.key, strokes, device)
        strokes = _boxes(r, ref, n, zones, strokes, device)
        before = set(r.written)
        strokes = _writing(r, ref, zones, strokes, device)
        loose = [s for s in strokes if _size(s, device) >= DOT]
        if loose:
            r.loose[ref.key] = loose
        new = [place for place in r.written if place not in before]
        if new:
            by_id = {z.id: z for z in zones}
            fields = [Field(place, _label(ref, by_id[place.partition("/")[2]])) for place in new]
            hand = [s for place in new for s in r.written[place]]
            png = _image(pdf, n, hand, device, layout.nav)
            r.pages.append(PageImage(ref.key, page_title(ref), png, fields))
    return r


# --- from what was read to bookings and tasks --------------------------------

_TIME = re.compile(
    r"^\s*(?:kl\.?\s*)?(\d{1,2})(?:[.:](\d{2}))?(?:\s*[-–]\s*(\d{1,2})(?:[.:](\d{2}))?)?\s+(\S.*)$"
)


def parse_entry(text: str) -> tuple[int | None, int | None, str]:
    """ "15-16.30 Tandläkare" as (900, 990, "Tandläkare"); no time first gives (None, None, text).
    A start alone lasts an hour."""
    text = text.strip()
    m = _TIME.match(text)
    if not m:
        return None, None, text
    h1, m1, h2, m2, rest = m.groups()
    start = int(h1) * 60 + int(m1 or 0)
    if int(h1) > 23 or int(m1 or 0) > 59:
        return None, None, text
    end = int(h2) * 60 + int(m2 or 0) if h2 else start + 60
    if end <= start or end > 24 * 60:
        end = start + 60
    return start, end, rest.strip().lstrip("-–").strip()  # "06.00 - Flyg" is "Flyg"


def apply(
    reading: Reading, texts: dict[str, str] | None = None, today: dt.date | None = None
) -> tuple[Planner, set[str]]:
    """The planner as its next revision, and the ink that became print: places
    written in (``texts`` gives what they say) and marks."""
    p = reading.planner.model_copy(deep=True)
    texts = {k: " ".join(v.split()) for k, v in (texts or {}).items() if v and v.strip()}
    if unknown := sorted(set(texts) - set(reading.written)):
        raise ValueError(f"Inget är skrivet i: {', '.join(unknown)}")
    used: set[str] = set()
    notes = reading.notes

    def number(prefix: str) -> str:
        p.counter += 1
        return f"{prefix}{p.counter}"

    def in_row(key: str, hour: int) -> list[Booking]:
        return [
            b for b in p.bookings
            if b.day.isoformat() == key and b.start is not None and b.start // 60 == hour
        ]  # fmt: skip

    def book(day: dt.date, start: int | None, end: int | None, text: str, part: str = "") -> None:
        tentative = text.startswith("?")  # "? Kundmöte" is not settled yet
        p.bookings.append(
            Booking(id=number("b"), day=day, start=start, end=end, text=text.lstrip("? "),
                    part=part, status="tentative" if tentative else "confirmed")
        )  # fmt: skip

    def entry(text: str) -> tuple[int | None, int | None, str]:
        """:func:`parse_entry`, with a "?" first kept first: "? 10 Möte" is 10.00 "? Möte"."""
        mark = "? " if text.startswith("?") else ""
        start, end, body = parse_entry(text.lstrip("? "))
        return start, end, mark + body

    # A line through a booking declines it; through a declined one, or a task, removes it.
    gone = {b.id for b in p.bookings if b.id in reading.struck and b.status == "declined"}
    for b in p.bookings:
        if b.id in reading.struck:
            b.status = "declined"
        elif b.id in reading.confirmed:
            b.status = "confirmed"
            used.update(m for m in reading.marks if m.endswith(f"/{b.id}/ok"))
    p.bookings = [b for b in p.bookings if b.id not in gone]
    p.tasks = [t for t in p.tasks if t.id not in reading.struck]

    for place, text in texts.items():
        key, _, row = place.partition("/")
        used.add(place)
        if text == "-":  # read, and part of what is written in the row above
            continue
        if row in ("hel", EARLY, LATE):
            start, end, body = entry(text)
            part = row if start is None and row != "hel" else ""
            book(dt.date.fromisoformat(key), start, end, body, part)
        elif row.startswith("h"):
            hour = int(row[1:])
            # What is written is a booking of its own, also beside those already there.
            # A start and an end written first in the text are the booking's own: digits
            # say more than a line drawn by eye. Else a line in the lane gives them.
            span = reading.spans.get(place)
            start, end, body = entry(text)
            whole = (m := _TIME.match(text.lstrip("? "))) is not None and m.group(3) is not None
            if start is None:
                start, end = span or (hour * 60, hour * 60 + 60)
            elif span and not whole:  # a start alone: it stands, and the line ends it
                end = span[1] if span[1] > start else start + span[1] - span[0]
            book(dt.date.fromisoformat(key), start, end, body)
            if span:
                used.add(f"{place}/span")
        elif row.startswith("d"):
            day = dates.week_monday(key) + (int(row[1:]) - 1) * DAY
            for part in filter(None, (t.strip() for t in text.split(";"))):
                book(day, *entry(part))
        else:
            task = p.task(key, int(row[1:]))
            if task:
                task.text = f"{task.text} {text}"
            else:
                p.tasks.append(Task(id=number("t"), key=key, slot=int(row[1:]), text=text))

    for row, (start, end) in reading.spans.items():  # a line alone: the length of the one there
        key = row.partition("/")[0]
        if row in reading.written:  # it is the length of what was written, read or not
            continue
        there = [b for b in in_row(key, int(row[-2:])) if b.status != "declined"]
        if len(there) == 1:
            there[0].start, there[0].end = start, end
            used.add(f"{row}/span")
        elif there:
            notes.append(f"{key} {clock(start)}: ett streck vid flera bokningar ändrar inget")
        else:
            notes.append(f"{key} {clock(start)}: ett streck utan bokning ändrar inget")
    for place, done in reading.boxes.items():
        key, _, row = place.partition("/")
        task = p.task(key, int(row[1:]))
        if task:
            task.done = done
            used.add(f"{place}/klar")
        elif place not in reading.written:
            notes.append(f"{key}, uppgift {row[1:]}: ett kryss utan uppgift ändrar inget")

    p.log.append(
        f"r{p.revision:02d}: {len(texts)} texter, {len(reading.boxes)} rutor, "
        f"{len(reading.spans)} längder, {len(reading.struck)} strukna, "
        f"{len(reading.confirmed)} bekräftade, "
        f"{len(reading.unclear)} otydliga"
    )
    p.revision += 1
    p.built = today or dt.date.today()
    return p, used


def kept_ink(reading: Reading, used: set[str]) -> dict[str, list[Stroke]]:
    """The ink that stays on its page in the next revision, by page key: what
    is outside the places to write, and writing and marks that were not read."""
    ink = {key: list(strokes) for key, strokes in reading.loose.items()}
    for place, strokes in {**reading.written, **reading.marks}.items():
        if place not in used:
            ink.setdefault(place.partition("/")[0], []).extend(strokes)
    return ink
