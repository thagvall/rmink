"""Draw the building blocks of a form and record the zones ink is read against.

Each ``_draw_<kind>`` draws one block from ``y`` down between ``x0`` and ``x1``,
appends its zones to the block and returns where it ends. With values, the
answers are drawn in: a cross for today, a ring for where to be, the gap
between them as a thick line, the chosen boxes crossed. So the revision after
a reading shows what was read, to confirm or correct with the pen.
"""

from __future__ import annotations

import math
from typing import Any

import pymupdf

from rmink.forms.model import GOAL, NOW, Block, Box, Zone
from rmink.forms.scale import Scale, number
from rmink.workbook.build import plain

BLACK = (0.0, 0.0, 0.0)
GREY = (0.45, 0.45, 0.45)
LIGHT = (0.78, 0.78, 0.78)
ANSWER = (0.0, 0.0, 0.45)
BOX = 16.0  # pt, a box to cross: the size the status lists use
PITCH = 22.0  # pt from one row of boxes to the next
WRITE_LINE = 28.0  # pt per line to write on
MARK = 4.5  # pt, half the size of a drawn cross or ring
NAME_ROOM = 60.0  # pt: a narrower place beside a letter is no place to write a name
LEVELS = Scale(ticks=[1, 2, 3, 4, 5], snap=0.5)

Values = dict[str, Any]


_FONTS: dict[str, pymupdf.Font] = {}


def _width(text: str, size: float, bold: bool = False) -> float:
    # pymupdf.get_text_length counts å, ä and ö too narrow; the font itself does not.
    name = "hebo" if bold else "helv"
    if name not in _FONTS:
        _FONTS[name] = pymupdf.Font(name)
    return _FONTS[name].text_length(plain(text), size)


def _label(
    page: pymupdf.Page,
    x: float,
    y: float,
    text: str,
    size: float = 10.0,
    *,
    bold: bool = False,
    color=BLACK,
    align: str = "left",
    width: float = 0.0,
) -> None:
    """One line of text with its baseline at ``y``; shrunk, then cut, to ``width``."""
    text = plain(text)
    if not text:
        return
    while width and _width(text, size, bold) > width and size > 6.5:
        size -= 0.5
    while width and _width(text, size, bold) > width and len(text) > 4:
        text = text[:-4] + "..."
    w = _width(text, size, bold)
    x -= w / 2 if align == "center" else w if align == "right" else 0
    page.insert_text((x, y), text, fontsize=size, fontname="hebo" if bold else "helv", color=color)


def _wrap(
    page: pymupdf.Page, rect: pymupdf.Rect, text: str, size: float, color=BLACK, align: int = 0
) -> float:
    """Wrapped text in ``rect``; returns the height used."""
    text = plain(text)
    if not text.strip():
        return 0.0
    while True:
        rest = page.insert_textbox(rect, text, fontsize=size, color=color, align=align)
        if rest >= 0 or size <= 6.5:
            return rect.height - max(rest, 0)
        size -= 0.5


def _cross(page: pymupdf.Page, at, r: float = MARK, color=ANSWER, width: float = 1.6) -> None:
    x, y = at
    page.draw_line((x - r, y - r), (x + r, y + r), color=color, width=width)
    page.draw_line((x + r, y - r), (x - r, y + r), color=color, width=width)


def _ring(page: pymupdf.Page, at, r: float = MARK + 1, color=ANSWER, width: float = 1.4) -> None:
    page.draw_circle(at, r, color=color, width=width)


def _head(page: pymupdf.Page, block: Block, x0: float, x1: float, y: float) -> float:
    if block.title:
        _label(page, x0, y + 11, block.title, 11, bold=True, width=x1 - x0)
        y += 16
    if block.help:
        y += _wrap(page, pymupdf.Rect(x0, y, x1, y + 60), block.help, 8.5, GREY) + 4
    return y


def _name(page: pymupdf.Page, block: Block, row, rect, values: Values) -> None:
    """Room to write a thing's name beside its letter, wherever the letter stands.
    A dotted line shows it while the name is not known."""
    if not row.name_from or block.example or rect[2] - rect[0] < NAME_ROOM:
        return
    if not values.get(row.name_from):
        y = rect[3] - 5
        page.draw_line((rect[0] + 2, y), (rect[2] - 2, y), color=LIGHT, width=0.6, dashes="[1 2] 0")
    block.zones.append(
        Zone(id=row.name_from, what=f"Namn på {row.id}", kind="write", rect=tuple(rect))
    )


def _boxes(
    page: pymupdf.Page, options: list[str], x0: float, x1: float, y: float
) -> tuple[list[Box], float]:
    """Boxes with their texts beside them, in as many columns as fit."""
    widest = max(_width(o, 9.5) for o in options)
    column = min(BOX + 5 + widest + 16, x1 - x0)
    columns = max(1, min(len(options), int((x1 - x0) // column)))
    boxes = []
    for i, option in enumerate(options):
        bx = x0 + (i % columns) * column
        by = y + (i // columns) * PITCH
        rect = pymupdf.Rect(bx, by, bx + BOX, by + BOX)
        page.draw_rect(rect, color=BLACK, width=0.8)
        _label(page, rect.x1 + 5, rect.y1 - 4, option, 9.5, width=column - BOX - 8)
        boxes.append(Box(text=option, rect=tuple(rect)))
    rows = (len(options) + columns - 1) // columns
    return boxes, y + (rows - 1) * PITCH + BOX


def _crossed(page: pymupdf.Page, boxes: list[Box], value: Any) -> None:
    chosen = value if isinstance(value, list) else [value]
    for box in boxes:
        if box.text in chosen:
            r = pymupdf.Rect(box.rect)
            _cross(page, ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), BOX / 2 - 3)


def _bounds(boxes: list[Box]) -> tuple[float, float, float, float]:
    return (
        min(b.rect[0] for b in boxes),
        min(b.rect[1] for b in boxes),
        max(b.rect[2] for b in boxes),
        max(b.rect[3] for b in boxes),
    )


# --- card: a row to write on, or boxes to cross, one under the other ---------


def _draw_card(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    for row in block.rows:
        zid = f"{block.id}:{row.id}"
        _label(page, x0, y + 9, row.label, 9, color=GREY, width=x1 - x0)
        y += 13
        if row.kind == "choice":
            boxes, end = _boxes(page, row.options, x0, x1, y)
            block.zones.append(
                Zone(
                    id=zid, what=row.label, kind="choice", rect=_bounds(boxes),
                    boxes=boxes, multi=row.multi,
                )
            )  # fmt: skip
            if zid in values:
                _crossed(page, boxes, values[zid])
            y = end + 9
            continue
        rect = pymupdf.Rect(x0, y, x1, y + row.lines * WRITE_LINE)
        page.draw_rect(rect, color=LIGHT, width=0.6)
        for n in range(1, row.lines):
            ly = rect.y0 + n * WRITE_LINE
            page.draw_line((rect.x0 + 3, ly), (rect.x1 - 3, ly), color=LIGHT, width=0.4)
        if values.get(zid):
            _wrap(page, rect + (5, 5, -5, -2), str(values[zid]), 13, ANSWER)
        block.zones.append(Zone(id=zid, what=row.label, kind="write", rect=tuple(rect)))
        y = rect.y1 + 7
    return y


# --- grid: the same columns for every row ------------------------------------


def _column_width(options: list[str], width: float) -> tuple[float, float]:
    """The pitch of a column's boxes and the column's width."""
    if not options:
        return 0.0, width or 70.0
    pitch = max(BOX + 5, max(_width(o, 8) for o in options) + 7)
    return pitch, pitch * len(options)


AMOUNTS = {"¼": 0.25, "½": 0.5, "¾": 0.75}


def amount(text: Any) -> float:
    """What a box of a summed grid is worth: "½" is 0.5, "1,5" is 1.5, no cross is 0."""
    if not isinstance(text, str) or not text:
        return 0.0
    if text in AMOUNTS:
        return AMOUNTS[text]
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return 0.0


def _tone(step: int, steps: int) -> float:
    """The grey of a heat map's cell: light for the first box, dark for the last."""
    return 0.9 - 0.45 * step / max(1, steps - 1)


def _draw_grid(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    gap = 12.0
    heat: dict[str, int] = {}  # the sum of each row of a heat map
    sizes = [_column_width(c.options, c.width) for c in block.columns]
    label_w = x1 - x0 - sum(w for _, w in sizes) - gap * len(sizes)
    # Too little room beside the boxes: the label goes on a line of its own above them.
    widest = max((_width(r.label, 10) for r in block.rows), default=0.0)
    over = 13.0 if label_w < min(widest, 70.0) else 0.0
    starts = []
    x = x1 - sum(w + gap for _, w in sizes) + gap if over else x0 + label_w + gap
    for (pitch, w), column in zip(sizes, block.columns, strict=True):
        starts.append(x)
        _label(page, x + w / 2, y + 9, column.label, 9, bold=True, align="center", width=w + gap)
        for i, option in enumerate(column.options):
            _label(page, x + i * pitch + pitch / 2, y + 20, option, 8, color=GREY, align="center")
        x += w + gap
    y += 25
    for row in block.rows:
        page.draw_line((x0, y), (x1, y), color=LIGHT, width=0.4)
        if over:
            _label(page, x0, y + 12, row.label, 10, width=x1 - x0)
            y += over
        else:
            _wrap(page, pymupdf.Rect(x0, y + 4, x0 + label_w, y + 27), row.label, 10)
        for (pitch, w), start, column in zip(sizes, starts, block.columns, strict=True):
            zid = f"{block.id}:{row.id}:{column.id}"
            what = f"{row.label}: {column.label}".strip(": ")
            if not column.options:
                rect = pymupdf.Rect(start, y + 3, start + w, y + 25)
                page.draw_rect(rect, color=LIGHT, width=0.6)
                if values.get(zid):
                    _label(page, rect.x0 + 3, rect.y1 - 6, str(values[zid]), 11, color=ANSWER,
                           width=w - 6)  # fmt: skip
                block.zones.append(Zone(id=zid, what=what, kind="write", rect=tuple(rect)))
                continue
            boxes = []
            if block.heat and values.get(zid) in column.options:
                tone = _tone(column.options.index(values[zid]), len(column.options))
                page.draw_rect(pymupdf.Rect(start - 4, y + 1, start + w + 4, y + 27), color=None,
                               fill=(tone,) * 3)  # fmt: skip
                heat[row.label] = heat.get(row.label, 0) + column.options.index(values[zid]) + 1
            for i, option in enumerate(column.options):
                bx = start + i * pitch + (pitch - BOX) / 2
                rect = pymupdf.Rect(bx, y + 6, bx + BOX, y + 6 + BOX)
                page.draw_rect(rect, color=BLACK, width=0.8, fill=(1, 1, 1) if block.heat else None)
                boxes.append(Box(text=option, rect=tuple(rect)))
            block.zones.append(
                Zone(id=zid, what=what, kind="choice", rect=_bounds(boxes), boxes=boxes)
            )
            if zid in values:
                _crossed(page, boxes, values[zid])
        y += 28
    page.draw_line((x0, y), (x1, y), color=LIGHT, width=0.4)
    if block.sums:
        totals = [
            sum(
                amount(values.get(f"{block.id}:{r.id}:{c.id}"))
                for r in block.rows
            )
            for c in block.columns
        ]  # fmt: skip
        if any(totals):
            room = x1 - x0 if over else max(40.0, starts[0] - x0 - 4)
            _label(page, x0, y + 13, block.total_label, 9.5, bold=True, color=ANSWER, width=room)
            y += 13 if over else 0
            for (_, w), start, total in zip(sizes, starts, totals, strict=True):
                _label(page, start + w / 2, y + 13, number(total), 10, bold=True, color=ANSWER,
                       align="center")  # fmt: skip
            y += 16
    if block.sorted and block.columns:
        column = block.columns[0]
        for option in column.options:
            names = [
                r.label for r in block.rows
                if values.get(f"{block.id}:{r.id}:{column.id}") == option
            ]  # fmt: skip
            if names:
                text = f"{option}: {', '.join(names)}"
                y += _wrap(page, pymupdf.Rect(x0, y + 4, x1, y + 60), text, 9.5, ANSWER) + 2
    if heat:
        top = max(heat.values())
        hottest = ", ".join(label for label, n in heat.items() if n == top)
        _label(page, x0, y + 13, f"Varmast: {hottest} ({top})", 9.5, color=ANSWER, width=x1 - x0)
        y += 14
    return y + 6


# --- slider: a mark anywhere along a scale -----------------------------------


def _draw_slider(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    for row in block.rows:
        scale = row.scale or block.scale or LEVELS
        zid = f"{block.id}:{row.id}"
        now = values.get(f"{zid}:{NOW}" if block.dual else zid)
        goal = values.get(f"{zid}:{GOAL}") if block.dual else None
        _label(page, x0, y + 10, row.label, 10, width=(x1 - x0) * 0.62)
        read = _read_line(scale, now, goal)
        _label(page, x1, y + 10, read, 9, color=ANSWER, align="right", width=(x1 - x0) * 0.36)
        if row.note:
            _label(page, x0, y + 20, row.note, 7.5, color=GREY, width=x1 - x0)
        ay = y + (46 if row.references else 34)
        a, b = (x0 + 16, ay), (x1 - 16, ay)
        page.draw_line(a, b, color=BLACK, width=1.0)
        for t, text in scale.tick_positions():
            tx = a[0] + t * (b[0] - a[0])
            page.draw_line((tx, ay - 4), (tx, ay + 4), color=BLACK, width=0.8)
            half = _width(text, 8) / 2
            lx = min(max(tx, x0 + half), x1 - half)
            _label(page, lx, ay + 14, text, 8, color=GREY, align="center")
        for ref in row.references:
            rx = a[0] + scale.position(ref.value) * (b[0] - a[0])
            page.draw_polyline(
                [(rx - 3.5, ay - 13), (rx + 3.5, ay - 13), (rx, ay - 6)],
                color=GREY, fill=GREY, closePath=True, width=0.5,
            )  # fmt: skip
            _label(page, rx, ay - 15, ref.label, 7, color=GREY, align="center")
        _marks(page, a, b, scale, now, goal)
        block.zones.append(Zone(id=zid, what=row.label, kind="axis", a=a, b=b, scale=scale))
        y = ay + 24
    return y


def _read_line(scale: Scale, now, goal) -> str:
    parts = []
    if now is not None:
        parts.append(f"nu {scale.text(now)}")
    if goal is not None:
        parts.append(f"mål {scale.text(goal)}")
    if now is not None and goal is not None and scale.kind != "log":
        parts.append(f"gap {number(round(goal - now, 2))}")
    return " · ".join(parts)


def _marks(page, a, b, scale: Scale, now, goal) -> None:
    def at(value: float):
        t = scale.position(value)
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))

    if now is not None and goal is not None:
        page.draw_line(at(now), at(goal), color=ANSWER, width=3.0)
    if now is not None:
        _cross(page, at(now))
    if goal is not None:
        _ring(page, at(goal))


# --- alloc: share a number of points among the rows --------------------------


def _alloc_rows(
    page, block: Block, x0: float, x1: float, y: float, values: Values, shown: bool, read: bool
) -> tuple[float, float]:
    """The rows of boxes from ``y``: with the points so far crossed in (``shown``)
    and as places to cross (``read``). Returns where they end and the sum shown."""
    count = 10
    each = block.total // count
    pitch = BOX + 5
    bx0 = x1 - 34 - count * pitch
    total = 0.0
    edge = BLACK if read else GREY
    for i in range(count):
        _label(page, bx0 + i * pitch + BOX / 2, y + 8, str((i + 1) * each), 7, color=GREY,
               align="center")  # fmt: skip
    y += 12
    for row in block.rows:
        zid = f"{block.id}:{row.id}"
        _wrap(page, pymupdf.Rect(x0, y + 2, bx0 - 8, y + 24), row.label, 10)
        boxes = []
        for i in range(count):
            rect = pymupdf.Rect(bx0 + i * pitch, y + 3, bx0 + i * pitch + BOX, y + 3 + BOX)
            page.draw_rect(rect, color=edge, width=0.8 if read else 0.5)
            boxes.append(Box(text=str(i), rect=tuple(rect)))
        got = values.get(zid) if shown else None
        if got is not None:
            total += got
            for box in boxes[: round(got / each)]:
                r = pymupdf.Rect(box.rect)
                _cross(page, ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), BOX / 2 - 3)
            _label(page, x1, y + 15, number(got), 10, color=ANSWER, align="right")
        if read:
            _name(page, block, row, (x0 + 14, y, bx0 - 10, y + 23), values)
            block.zones.append(
                Zone(
                    id=zid, what=row.label, kind="choice", rect=_bounds(boxes),
                    boxes=boxes, multi=True,
                )
            )  # fmt: skip
        y += 24
    return y, total


def _draw_alloc(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    """Empty, the rows are there to cross. Once there are points, they are
    shown as they stand, and under them the rows come again, empty: a new
    thing means sharing the points out afresh, not adding to them."""
    each = block.total // 10
    block.geometry = {"each": each}
    rule = f"Varje ruta är {each} poäng. Summan ska bli {block.total}."
    has = any(values.get(f"{block.id}:{r.id}") is not None for r in block.rows)
    if not has or block.example:
        y, total = _alloc_rows(page, block, x0, x1, y, values, shown=has, read=not block.example)
        note = rule + (f" Läst summa: {number(total)}." if has else "")
        _label(page, x0, y + 11, note, 8.5, color=GREY if total in (0, block.total) else ANSWER)
        return y + 18
    _label(page, x0, y + 10, "Fördelningen i dag", 10, bold=True)
    y, total = _alloc_rows(page, block, x0, x1, y + 12, values, shown=True, read=False)
    note = f"Summa: {number(total)}."
    _label(page, x0, y + 11, note, 8.5, color=GREY if total == block.total else ANSWER)
    y += 24
    _label(page, x0, y + 10, "Ny fördelning", 10, bold=True)
    y, _ = _alloc_rows(page, block, x0, x1, y + 12, values, shown=False, read=True)
    block.geometry["again"] = True
    hint = f"Kryssa om alla rader här för att ändra. Lämna tomt för att behålla. {rule}"
    _label(page, x0, y + 11, hint, 8.5, color=GREY, width=x1 - x0)
    return y + 18


# --- matrix: a line from a thing's dot to its place --------------------------


def _draw_matrix(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    side = min(x1 - x0 - 122, 290.0)
    area = pymupdf.Rect(x0 + 20, y + 4, x0 + 20 + side, y + 4 + side)
    page.draw_rect(area, color=BLACK, width=1.0)
    mx, my = (area.x0 + area.x1) / 2, (area.y0 + area.y1) / 2
    page.draw_line((mx, area.y0), (mx, area.y1), color=LIGHT, width=0.6, dashes="[3 3] 0")
    page.draw_line((area.x0, my), (area.x1, my), color=LIGHT, width=0.6, dashes="[3 3] 0")
    spots = [
        (area.x0 + 5, area.y0 + 11, "left"),
        (area.x1 - 5, area.y0 + 11, "right"),
        (area.x0 + 5, area.y1 - 5, "left"),
        (area.x1 - 5, area.y1 - 5, "right"),
    ]
    for (cx, cy, align), text in zip(spots, block.corners, strict=False):
        _label(page, cx, cy, text, 8, color=GREY, align=align, width=side / 2 - 10)
    _label(page, mx, area.y1 + 12, block.x, 9, bold=True, align="center")
    _label(page, area.x0, area.y1 + 12, "låg", 8, color=GREY)
    _label(page, area.x1, area.y1 + 12, "hög", 8, color=GREY, align="right")
    page.insert_text(
        (x0 + 10, my + _width(block.y, 9, True) / 2), plain(block.y), fontsize=9,
        fontname="hebo", rotate=90,
    )  # fmt: skip
    n = max(len(block.rows), 1)
    step = min(side / n, 40.0)
    ax = area.x1 + 24
    for i, row in enumerate(block.rows):
        zid = f"{block.id}:{row.id}"
        at = (ax, area.y0 + (i + 0.5) * step)
        page.draw_circle(at, 5, color=BLACK, width=0.9)
        _label(page, ax + 10, at[1] + 3.5, row.label, 10, width=x1 - ax - 10)
        _name(page, block, row, (ax + 22, at[1] - step / 2 + 2, x1, at[1] + step / 2 - 2), values)
        block.zones.append(Zone(id=zid, what=row.label, kind="anchor", a=at))
        if zid in values:
            vx, vy = values[zid]
            px = area.x0 + vx / 10 * side
            py = area.y1 - vy / 10 * side
            page.draw_circle((px, py), 7, color=ANSWER, fill=(1, 1, 1), width=1.3)
            _label(page, px, py + 3, row.id, 8, bold=True, color=ANSWER, align="center")
    block.geometry = {"area": tuple(area), "max": 10}
    return area.y1 + 22


# --- radar: a mark on each axis ----------------------------------------------


def _draw_radar(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    scale = block.scale or LEVELS
    radius = min((x1 - x0) / 2 - 78, 132.0)
    inner = 0.18 * radius  # the lowest level, clear of the middle where the axes crowd
    cx, cy = (x0 + x1) / 2, y + radius + 30
    n = len(block.rows)

    def point(i: int, r: float):
        angle = -math.pi / 2 + i * 2 * math.pi / n
        return (cx + r * math.cos(angle), cy + r * math.sin(angle))

    def level(value: float) -> float:
        return inner + scale.position(value) * (radius - inner)

    for tick, text in zip(scale.ticks, scale.labels or map(number, scale.ticks), strict=False):
        r = level(tick)
        page.draw_polyline([point(i, r) for i in range(n)], color=LIGHT, width=0.5, closePath=True)
        _label(page, cx + 4, cy - r + 9, text, 7, color=GREY)
    for i, row in enumerate(block.rows):
        a, b = point(i, inner), point(i, radius)
        page.draw_line(a, b, color=BLACK, width=0.9)
        for tick in scale.ticks:
            t = point(i, level(tick))
            page.draw_circle(t, 1.1, color=BLACK, fill=BLACK)
        lx, ly = point(i, radius + 10)
        side = math.cos(-math.pi / 2 + i * 2 * math.pi / n)
        align = 1 if abs(side) < 0.2 else 0 if side > 0 else 2
        w = 86.0
        left = lx - w / 2 if align == 1 else lx if align == 0 else lx - w
        top = ly - (22 if ly < cy - radius * 0.5 else 7)
        _wrap(page, pymupdf.Rect(left, top, left + w, top + 26), row.label, 8.5, align=align)
        block.zones.append(
            Zone(id=f"{block.id}:{row.id}", what=row.label, kind="axis", a=a, b=b, scale=scale)
        )
    for key, dashes in ((GOAL, "[4 3] 0"), (NOW, None)):
        ids = [f"{block.id}:{r.id}" + (f":{key}" if block.dual else "") for r in block.rows]
        if not block.dual and key == GOAL:
            continue
        got = [(i, values[v]) for i, v in enumerate(ids) if v in values]
        if len(got) == n and n > 2:
            page.draw_polyline(
                [point(i, level(v)) for i, v in got], color=ANSWER, width=1.4,
                closePath=True, dashes=dashes,
            )  # fmt: skip
        for i, v in got:
            (_ring if key == GOAL else _cross)(page, point(i, level(v)))
    block.geometry = {"centre": (cx, cy), "inner": inner, "radius": radius}
    return cy + radius + 34


# --- timeline: a line from start to end in each row --------------------------


def _draw_timeline(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    scale = block.scale or Scale(kind="steps", ticks=[0, 3, 6, 12, 24, 36], unit="mån", snap=1)
    lx0, lx1 = x0 + 104, x1 - 10
    lane = 26.0
    top = y + 16
    bottom = top + lane * len(block.rows)
    for t, text in scale.tick_positions():
        tx = lx0 + t * (lx1 - lx0)
        half = _width(text, 8) / 2
        _label(page, min(tx, x1 - half), y + 10, text, 8, color=GREY, align="center")
        page.draw_line((tx, top), (tx, bottom), color=LIGHT, width=0.6)
    for i, row in enumerate(block.rows):
        ry = top + i * lane
        zid = f"{block.id}:{row.id}"
        page.draw_line((x0, ry), (x1, ry), color=LIGHT, width=0.4)
        _wrap(page, pymupdf.Rect(x0, ry + 5, lx0 - 8, ry + lane), row.label, 10)
        _name(page, block, row, (x0 + 14, ry + 1, lx0 - 12, ry + lane - 1), values)
        mid = ry + lane / 2
        if zid in values:
            start, end = values[zid]
            sx = lx0 + scale.position(start) * (lx1 - lx0)
            ex = lx0 + scale.position(end) * (lx1 - lx0)
            page.draw_line((sx, mid), (ex, mid), color=ANSWER, width=5.0)
        block.zones.append(
            Zone(
                id=zid, what=row.label, kind="lane", rect=(lx0 - 8, ry, lx1 + 8, ry + lane),
                a=(lx0, mid), b=(lx1, mid), scale=scale,
            )
        )  # fmt: skip
    page.draw_line((x0, bottom), (x1, bottom), color=LIGHT, width=0.4)
    return bottom + 8


# --- stairs: a cross on the step you stand on, a ring on the one to reach -----

STEP_LOW = 86.0  # pt, the height of the lowest step
STEP_RISE = 20.0  # pt from one step up to the next


def _draw_stairs(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    count = max(1, len(block.steps))
    step = (x1 - x0) / count
    for row in block.rows:
        zid = f"{block.id}:{row.id}"
        now, goal = values.get(f"{zid}:{NOW}"), values.get(f"{zid}:{GOAL}")
        _label(page, x0, y + 10, row.label, 10, width=(x1 - x0) * 0.62)
        read = _read_line(LEVELS, now, goal)
        _label(page, x1, y + 10, read, 9, color=ANSWER, align="right", width=(x1 - x0) * 0.36)
        base = y + 18 + STEP_LOW + (count - 1) * STEP_RISE
        boxes = []
        for i, text in enumerate(block.steps):
            rect = pymupdf.Rect(x0 + i * step, base - STEP_LOW - i * STEP_RISE, x0 + (i + 1) * step,
                                base)  # fmt: skip
            page.draw_rect(rect, color=BLACK, width=0.8)
            _label(page, rect.x0 + 5, rect.y0 + 14, str(i + 1), 12, bold=True)
            _wrap(page, pymupdf.Rect(rect.x0 + 5, rect.y0 + 18, rect.x1 - 4, rect.y0 + 62), text,
                  7.5, GREY)  # fmt: skip
            boxes.append(Box(text=str(i + 1), rect=tuple(rect)))
            at = ((rect.x0 + rect.x1) / 2, base - 14)
            if now == i + 1:
                _cross(page, (at[0] - (9 if goal == now else 0), at[1]))
            if goal == i + 1:
                _ring(page, (at[0] + (9 if goal == now else 0), at[1]))
        block.zones.append(
            Zone(id=zid, what=row.label, kind="steps", rect=_bounds(boxes), boxes=boxes)
        )
        y = base + 12
    return y


def _draw_text(page, block: Block, x0: float, x1: float, y: float, values: Values) -> float:
    return y + _wrap(page, pymupdf.Rect(x0, y, x1, y + 480), block.text, 9.5) + 10


_DRAW = {
    "card": _draw_card,
    "grid": _draw_grid,
    "slider": _draw_slider,
    "alloc": _draw_alloc,
    "matrix": _draw_matrix,
    "radar": _draw_radar,
    "timeline": _draw_timeline,
    "stairs": _draw_stairs,
    "text": _draw_text,
}


def draw(
    page: pymupdf.Page, block: Block, x0: float, x1: float, y: float, values: Values, number: int
) -> float:
    """Draw ``block`` from ``y`` and set its page, box and zones. Returns where it ends."""
    block.zones = []
    block.geometry = {}
    top = y
    y = _head(page, block, x0, x1, y)
    y = _DRAW[block.kind](page, block, x0, x1, y, values)
    block.page = number
    block.rect = (x0, top, x1, y)
    return y


def height(block: Block, width: float, values: Values | None = None) -> float:
    """The height ``block`` takes at ``width``, with ``values`` drawn in: the
    points block is twice as tall once there are points."""
    doc = pymupdf.open()
    page = doc.new_page(width=width + 20, height=4000)
    return draw(page, block.model_copy(deep=True), 0, width, 0, values or {}, 0)
