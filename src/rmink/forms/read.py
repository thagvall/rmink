"""Read the ink on a form the tablet synced: where the marks are, as values.

Nothing here needs a model. A cross, or a single short stroke, is where things
stand today; a ring is where they should be. On a scale or a radar axis the
mark's place along the axis is the value. In the matrix a line from a thing's
dot ends where the thing belongs. On the time line a line runs from start to
end. Boxes are read by the workbooks' cross reading.

Handwriting is cut out as images for someone to read (:class:`Written`); the
texts come back through :func:`apply`. A thing's name can be written beside
its letter on any page, so the same id may come more than once. Ink that cannot be read for certain
changes nothing and is reported, because a wrong value is worse than asking.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pymupdf

from rmink.bridge.ink_pdf import ERASERS
from rmink.bridge.takeoff import CROSS_ANGLE, MARK_MAX, _crosses, _straight
from rmink.devices import DeviceProfile, get_device
from rmink.drawing.fit import classify
from rmink.forms.model import EMBEDDED, FORMAT, GOAL, NOW, Block, Form, Zone
from rmink.model import Stroke
from rmink.workbook.model import AnswerField, Choice
from rmink.workbook.read import DOT, _bounds_pt, field_png, read_choices, read_ink

SLACK = 5.0  # pt a stroke's middle may lie outside its zone
BAND = 12.0  # pt a mark may lie from its axis
BEYOND = 8.0  # pt a mark may lie past the end of its axis
ANCHOR = 13.0  # pt a line may start from a thing's dot
MIN_LINE = 10.0  # pt: a shorter stroke is no line
SEAM = 12.0  # pt two strokes in a lane may be apart and still be one line


@dataclass
class Written:
    id: str
    what: str
    png: bytes


@dataclass
class Unclear:
    id: str
    what: str
    why: str


@dataclass
class Reading:
    form: Form  # as it was sent
    name: str = ""  # the notebook's name on the tablet
    values: dict[str, Any] = field(default_factory=dict)
    written: list[Written] = field(default_factory=list)
    unclear: list[Unclear] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    added_pages: int = 0


def embedded_form(notebook: bytes) -> Form:
    with zipfile.ZipFile(io.BytesIO(notebook)) as zf:
        name = next((n for n in zf.namelist() if n.endswith(".pdf")), None)
        doc = pymupdf.open(stream=zf.read(name), filetype="pdf") if name else None
    if doc is None or EMBEDDED not in doc.embfile_names():
        raise ValueError("Den här anteckningsboken är inget formulär från rmink")
    form = Form.model_validate_json(doc.embfile_get(EMBEDDED))
    if form.format != FORMAT:
        raise ValueError("Den här anteckningsboken är inget formulär från rmink")
    return form


# --- what the strokes are ----------------------------------------------------


@dataclass
class Mark:
    kind: str  # "cross", "tick" (one short straight stroke) or "ring"
    at: tuple[float, float]  # PDF pt


def _centre(s: Stroke, k: float) -> tuple[float, float]:
    p = (s.points.min(axis=0) + s.points.max(axis=0)) / 2 * k
    return float(p[0]), float(p[1])


def _size(s: Stroke, k: float) -> float:
    return float((s.points.max(axis=0) - s.points.min(axis=0)).max() * k)


def _goes_round(s: Stroke) -> bool:
    """A hand-drawn ring: it runs about its own size several times over and
    ends near where it began. It need not close or be round (measured on an
    rm2: a ring 12 pt wide whose ends were 5 pt apart)."""
    p = s.points.astype(float)
    size = float((p.max(axis=0) - p.min(axis=0)).max())
    run = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
    return run >= 2.2 * size and float(np.linalg.norm(p[0] - p[-1])) <= 0.5 * size


def find_marks(strokes: list[Stroke], device: DeviceProfile) -> tuple[list[Mark], list[Stroke]]:
    """The crosses, single strokes and rings among ``strokes``, and the
    strokes that were something else."""
    k = 72 / device.dpi
    largest = MARK_MAX / 25.4 * 72
    small = [i for i, s in enumerate(strokes) if DOT <= _size(s, k) <= largest]
    chords = {i: _straight(strokes[i]) for i in small}
    marks: list[Mark] = []
    used: set[int] = set()
    for n, i in enumerate(small):
        if i in used or chords[i] is None:
            continue
        for j in small[n + 1 :]:
            if j in used or chords[j] is None:
                continue
            angle = _crosses(chords[i], chords[j])
            if angle is not None and angle >= CROSS_ANGLE:
                pts = np.vstack([strokes[i].points, strokes[j].points])
                c = (pts.min(axis=0) + pts.max(axis=0)) / 2 * k
                marks.append(Mark("cross", (float(c[0]), float(c[1]))))
                used |= {i, j}
                break
    for i in small:
        if i in used:
            continue
        if chords[i] is not None:
            marks.append(Mark("tick", _centre(strokes[i], k)))
        elif classify(strokes[i].points)[0] in ("circle", "closed") or _goes_round(strokes[i]):
            marks.append(Mark("ring", _centre(strokes[i], k)))
        else:
            continue
        used.add(i)
    rest = [s for i, s in enumerate(strokes) if i not in used and _size(s, k) >= DOT]
    return marks, rest


def _along(zone: Zone, at: tuple[float, float]) -> tuple[float, float] | None:
    """How far along the axis (0 to 1) and how far from it a point is, when it
    is on the axis at all."""
    a, b = np.array(zone.a), np.array(zone.b)
    d = b - a
    length = float(np.linalg.norm(d))
    d /= length
    p = np.array(at) - a
    run, off = float(p @ d), abs(float(p[0] * d[1] - p[1] * d[0]))
    if off > BAND or run < -BEYOND or run > length + BEYOND:
        return None
    return min(max(run / length, 0.0), 1.0), off


# --- the blocks --------------------------------------------------------------


def _inside(at: tuple[float, float], rect, slack: float = SLACK) -> bool:
    return (
        rect[0] - slack <= at[0] <= rect[2] + slack and rect[1] - slack <= at[1] <= rect[3] + slack
    )


def _in(strokes: list[Stroke], rect, device: DeviceProfile, slack: float = SLACK) -> list[Stroke]:
    out = []
    for s in strokes:
        x0, y0, x1, y1 = _bounds_pt(s, device)
        if _inside(((x0 + x1) / 2, (y0 + y1) / 2), rect, slack):
            out.append(s)
    return out


def _field(zone: Zone, page: int) -> AnswerField:
    choices = [Choice(text=b.text, rect=b.rect) for b in zone.boxes]
    return AnswerField(id=zone.id, prompt="", choices=choices, page=page, rect=zone.rect)


def _read_written(block: Block, strokes: list[Stroke], r: Reading, pdf: bytes, device) -> list:
    """Cut out what was written in the block's fields; returns the other strokes."""
    taken: set[int] = set()
    for zone in block.zones:
        if zone.kind != "write":
            continue
        ink = [s for s in _in(strokes, zone.rect, device, 3.0) if id(s) not in taken]
        if ink:
            png = field_png(pdf, _field(zone, block.page), ink, device)
            r.written.append(Written(zone.id, zone.what, png))
            taken |= {id(s) for s in ink}
    return [s for s in strokes if id(s) not in taken]


def _read_boxes(block: Block, strokes: list[Stroke], r: Reading, device) -> None:
    each = block.geometry.get("each")
    for zone in block.zones:
        if zone.kind != "choice":
            continue
        ink = _in(strokes, zone.rect, device)
        if not ink:
            continue
        f = _field(zone, block.page)
        chosen = read_choices(f, ink, device)
        if chosen is None:
            r.unclear.append(Unclear(zone.id, zone.what, "bläcket i rutorna gick inte att läsa"))
        elif each:
            r.values[zone.id] = len(chosen) * each
        elif zone.multi:
            r.values[zone.id] = [zone.boxes[i].text for i in chosen]
        elif len(chosen) > 1:
            r.unclear.append(Unclear(zone.id, zone.what, "flera kryss där ett ska väljas"))
        elif chosen:
            r.values[zone.id] = zone.boxes[chosen[0]].text
    rows = [z.id for z in block.zones if z.kind == "choice"]
    if each and any(i in r.values for i in rows):
        if block.geometry.get("again"):
            # The points were shared out afresh: a row left empty gets none.
            unclear = {u.id for u in r.unclear}
            r.values.update({i: 0 for i in rows if i not in r.values and i not in unclear})
        known = {**r.form.values, **r.values}
        total = sum(known.get(i) or 0 for i in rows)
        if total != block.total:
            r.notes.append(f"{block.title or block.id}: summan är {total}, inte {block.total}")


def _read_axes(block: Block, strokes: list[Stroke], r: Reading, device) -> None:
    marks, rest = find_marks(strokes, device)
    by_zone: dict[str, list[tuple[Mark, float]]] = {}
    k = 72 / device.dpi
    # A line drawn along a scale, from the cross to the ring, shows the gap: it is no mark.
    loose = sum(
        1
        for s in rest
        if not any(
            all(_along(z, tuple(float(v) * k for v in end)) for end in (s.points[0], s.points[-1]))
            for z in block.zones
        )
    )
    for mark in marks:
        best = None
        for zone in block.zones:
            hit = _along(zone, mark.at)
            if hit is not None and (best is None or hit[1] < best[2]):
                best = (zone, hit[0], hit[1])
        if best is None:
            loose += 1
        else:
            by_zone.setdefault(best[0].id, []).append((mark, best[1]))
    for zone in block.zones:
        got = by_zone.get(zone.id, [])
        if not got:
            continue
        if not block.dual:
            if len(got) == 1:
                r.values[zone.id] = zone.scale.value(got[0][1])
            else:
                r.unclear.append(Unclear(zone.id, zone.what, "flera märken på samma skala"))
            continue
        for key, kinds, word in ((NOW, ("cross", "tick"), "kryss"), (GOAL, ("ring",), "ringar")):
            of_kind = [t for m, t in got if m.kind in kinds]
            if len(of_kind) == 1:
                r.values[f"{zone.id}:{key}"] = zone.scale.value(of_kind[0])
            elif of_kind:
                r.unclear.append(Unclear(f"{zone.id}:{key}", zone.what, f"flera {word}"))
    if loose:
        r.notes.append(f"{block.title or block.id}: {loose} streck hör inte till någon skala")


def _read_matrix(block: Block, strokes: list[Stroke], r: Reading, device) -> None:
    k = 72 / device.dpi
    area = block.geometry["area"]
    top = block.geometry["max"]
    placed: dict[str, list[tuple[float, float]]] = {}
    loose = 0
    for s in strokes:
        if _size(s, k) < MIN_LINE:
            continue
        ends = [tuple(float(v) * k for v in s.points[0]), tuple(float(v) * k for v in s.points[-1])]
        hit = None
        for start, end in (ends, ends[::-1]):
            for zone in block.zones:
                near = np.hypot(start[0] - zone.a[0], start[1] - zone.a[1]) <= ANCHOR
                if near and _inside(end, area, 3.0):
                    hit = (zone, end)
            if hit:
                break
        if hit is None:
            loose += 1
            continue
        placed.setdefault(hit[0].id, []).append(hit[1])
    for zone in block.zones:
        ends = placed.get(zone.id, [])
        if len(ends) > 1:
            r.unclear.append(Unclear(zone.id, zone.what, "flera streck från samma prick"))
        elif ends:
            x = (ends[0][0] - area[0]) / (area[2] - area[0]) * top
            y = (area[3] - ends[0][1]) / (area[3] - area[1]) * top
            r.values[zone.id] = [round(min(max(v, 0.0), top), 1) for v in (x, y)]
    if loose:
        r.notes.append(f"{block.title or block.id}: {loose} streck går inte från en prick")


def _read_lanes(block: Block, strokes: list[Stroke], r: Reading, device) -> None:
    for zone in block.zones:
        height = zone.rect[3] - zone.rect[1]
        spans = []
        for s in _in(strokes, zone.rect, device, 0.0):
            x0, y0, x1, y1 = _bounds_pt(s, device)
            if x1 - x0 >= MIN_LINE and y1 - y0 <= 1.5 * height:
                spans.append((x0, x1))
        if not spans:
            continue
        spans.sort()
        if any(b[0] - a[1] > SEAM for a, b in zip(spans, spans[1:], strict=False)):
            r.unclear.append(Unclear(zone.id, zone.what, "flera streck på samma rad"))
            continue
        length = zone.b[0] - zone.a[0]
        start = zone.scale.value((spans[0][0] - zone.a[0]) / length)
        end = zone.scale.value((max(b for _, b in spans) - zone.a[0]) / length)
        if end <= start:
            r.unclear.append(Unclear(zone.id, zone.what, "strecket är för kort"))
        else:
            r.values[zone.id] = [start, end]


def _read_stairs(block: Block, strokes: list[Stroke], r: Reading, device) -> None:
    """A cross on the step for today and a ring on the step to reach, anywhere on the step."""
    marks, rest = find_marks(strokes, device)
    loose = len(rest)
    got: dict[tuple[str, str], list[int]] = {}
    for mark in marks:
        hit = next(
            (
                (zone, int(box.text))
                for zone in block.zones
                for box in zone.boxes
                if _inside(mark.at, box.rect, 0.0)
            ),
            None,
        )
        if hit is None:
            loose += 1
            continue
        key = GOAL if mark.kind == "ring" else NOW
        got.setdefault((hit[0].id, key), []).append(hit[1])
    what = {z.id: z.what for z in block.zones}
    for (zone_id, key), steps in got.items():
        if len(steps) == 1:
            r.values[f"{zone_id}:{key}"] = steps[0]
        else:
            word = "ringar" if key == GOAL else "kryss"
            r.unclear.append(Unclear(f"{zone_id}:{key}", what[zone_id], f"flera {word}"))
    if loose:
        r.notes.append(f"{block.title or block.id}: {loose} streck hör inte till något trappsteg")


_READ = {
    "slider": _read_axes,
    "radar": _read_axes,
    "matrix": _read_matrix,
    "timeline": _read_lanes,
    "stairs": _read_stairs,
}


def read_form(notebook: bytes) -> Reading:
    """What was marked and written on a form notebook from the tablet."""
    form = embedded_form(notebook)
    device = get_device(form.device)
    ink = read_ink(notebook, device)
    r = Reading(form, ink.name, added_pages=ink.added_pages)
    for block in form.blocks():
        if block.rect is None or block.kind == "text" or block.example:
            continue
        on_page = [s for s in ink.pages.get(block.page, []) if s.pen not in ERASERS]
        strokes = _in(on_page, block.rect, device)
        strokes = _read_written(block, strokes, r, ink.pdf, device)
        if strokes:
            _READ.get(block.kind, _read_boxes)(block, strokes, r, device)
    return r


def apply(reading: Reading, texts: dict[str, str] | None = None) -> Form:
    """The form as its next revision: what was read, and ``texts`` (by id) for
    the handwriting, on top of the values it had."""
    form = reading.form.model_copy(deep=True)
    texts = {k: v.strip() for k, v in (texts or {}).items() if v and v.strip()}
    known = {z.id for z in form.zones() if z.kind == "write"}
    if unknown := sorted(set(texts) - known):
        raise ValueError(f"Det finns inget sådant fält att skriva i: {', '.join(unknown)}")
    form.values.update(reading.values)
    form.values.update(texts)
    form.log.append(
        f"r{form.revision:02d}: {len(reading.values)} värden lästa, {len(texts)} texter, "
        f"{len(reading.unclear)} otydliga"
    )
    form.revision += 1
    return form
