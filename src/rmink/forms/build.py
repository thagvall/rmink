"""Lay out a :class:`Form` as a linked PDF in the tablet's page format.

Page 1 is the cover with the table of contents, one link per section. A
section starts on a new page; its blocks follow one another and take a new
page when they do not fit. Every page has a link back to the contents, and the
outline (the tablet's contents panel) lists the sections.

The form itself is embedded in the PDF with the page, box and zones of every
block, so a notebook that comes back can be read on its own.
"""

from __future__ import annotations

from importlib.metadata import version

import pymupdf

from rmink.devices import DeviceProfile
from rmink.forms import blocks
from rmink.forms.model import EMBEDDED, Block, Form, Section
from rmink.workbook.build import LINK, page_size, plain

LEFT = 42.0  # pt: clear of the tablet's toolbar, and of its button when the toolbar is hidden
MARGIN = 16.0  # pt at the right edge
CLOSE = 46.0  # pt from the right edge: clear of the tablet's button that closes the document
TOP = 44.0  # pt, where a page's content starts under its header
BOTTOM = 14.0
GAP = 12.0  # pt between blocks
SPLITS = ("card", "grid", "slider", "timeline")  # kinds whose rows may go on over a page
FIRST_ROWS = 4  # rows of a growing block on a form with nothing named yet
SPARE_ROWS = 2  # free rows after the last thing in use
BACK = "<< Innehåll"
LEGEND = "Kryss = nuläge. Ring = önskat läge. En ifylld ruta tar tillbaka krysset."


def _link(page: pymupdf.Page, rect: pymupdf.Rect, target: int) -> None:
    page.insert_link(
        {"kind": pymupdf.LINK_GOTO, "from": rect, "page": target, "to": pymupdf.Point(0, 0)}
    )


def _header(page: pymupdf.Page, form: Form, title: str, width: float) -> None:
    blocks._label(page, LEFT, 26, title, 14, bold=True, width=width - LEFT - CLOSE - 82)
    back = pymupdf.Rect(width - CLOSE - 74, 10, width - CLOSE, 32)
    page.draw_rect(back, color=LINK, width=0.5)
    blocks._label(page, back.x0 + 6, back.y1 - 7, BACK, 10, color=LINK)
    _link(page, back, 0)
    page.draw_line((LEFT, 36), (width - MARGIN, 36), color=blocks.LIGHT, width=0.6)


def _footer(page: pymupdf.Page, form: Form, width: float, height: float) -> None:
    text = f"{form.name} r{form.revision:02d} · sida {page.number + 1}"
    blocks._label(page, width - MARGIN, height - 5, text, 7, color=blocks.GREY, align="right")


def _shown(form: Form) -> Form:
    """A copy to draw from, where a row with a read name shows it after its label."""
    shown = form.model_copy(deep=True)
    done: set[int] = set()  # blocks made from the same list share their rows
    for block in shown.blocks():
        for row in block.rows:
            if id(row) in done:
                continue
            done.add(id(row))
            name = str(form.values.get(row.name_from, "")).strip() if row.name_from else ""
            if name:
                row.label = f"{row.label} {name}"
    return shown


def _cover(doc: pymupdf.Document, form: Form, width: float, height: float) -> list:
    """The cover; returns the boxes the contents links go in, one per section."""
    page = doc.new_page(width=width, height=height)
    room = width - LEFT - MARGIN
    blocks._label(page, LEFT, 44, form.title or form.name, 20, bold=True, width=room)
    line = " · ".join(x for x in (form.client, form.date, f"r{form.revision:02d}") if x)
    blocks._label(page, LEFT, 60, line, 10, color=blocks.GREY)
    y = 72.0
    if form.intro:
        y += blocks._wrap(
            page, pymupdf.Rect(LEFT, y, width - MARGIN, y + 90), form.intro, 9.5
        ) + 4  # fmt: skip
    if not all(b.example or b.kind == "text" for b in form.blocks()):  # something to fill in
        blocks._label(page, LEFT, y + 9, LEGEND, 8.5, color=blocks.GREY, width=room)
        y += 20
    blocks._label(page, LEFT, y + 10, "Innehåll", 12, bold=True)
    y += 18
    row = 21.0
    per_column = max(1, int((height - y - BOTTOM) // row))
    columns = (len(form.sections) + per_column - 1) // per_column or 1
    column = (width - LEFT - MARGIN) / columns
    rects = []
    for i, section in enumerate(form.sections):
        x = LEFT + (i // per_column) * column
        top = y + (i % per_column) * row
        rect = pymupdf.Rect(x, top, x + column - 6, top + row - 4)
        page.draw_rect(rect, color=LINK, width=0.5)
        blocks._label(
            page, rect.x0 + 5, rect.y1 - 5, f"{i + 1}. {section.title}", 9.5, color=LINK,
            width=rect.width - 10,
        )  # fmt: skip
        rects.append(rect)
    return rects


def _section(
    doc: pymupdf.Document, form: Form, section: Section, values: dict, width: float, height: float
) -> None:
    def new_page(title: str) -> pymupdf.Page:
        page = doc.new_page(width=width, height=height)
        _header(page, form, title, width)
        return page

    page = new_page(section.title)
    section.page = page.number
    x0, x1 = LEFT, width - MARGIN
    y = TOP
    if section.text:
        y += blocks._wrap(page, pymupdf.Rect(x0, y, x1, y + 120), section.text, 9.5) + 8
    for block in section.blocks:
        need = blocks.height(block, x1 - x0, values)
        if y > TOP and y + need > height - BOTTOM:
            page = new_page(f"{section.title}, forts.")
            y = TOP
        y = blocks.draw(page, block, x0, x1, y, values, page.number) + GAP


def _in_use(form: Form, block: Block, row_id: str) -> bool:
    """Whether the thing ``row_id`` has a name or a value anywhere in the form."""
    if str(form.values.get(f"{block.grows}:{row_id}", "")).strip():
        return True
    ids = {b.id for b in form.blocks() if b.grows == block.grows}
    return any(
        key.split(":")[0] in ids and key.split(":")[1:2] == [row_id]
        for key, value in form.values.items()
        if value not in (None, "", [], 0)
    )


def _grow(form: Form) -> None:
    """Give each growing block the rows of the things in use and the next free
    ones: a new thing takes the next letter, and the round after shows it on
    every page with a free letter after it."""
    for section in form.sections:
        whole: list[Block] = []
        for block in section.blocks:
            if block.grows and whole and whole[-1].id == block.id:
                continue  # a piece from an earlier layout; the first holds every row
            whole.append(block)
        section.blocks = whole
    for block in form.blocks():
        if not block.grows:
            continue
        block.pool = block.pool or block.rows
        used = [i for i, row in enumerate(block.pool) if _in_use(form, block, row.id)]
        last = used[-1] + 1 if used else 0
        count = last or FIRST_ROWS if block.example else max(FIRST_ROWS, last + SPARE_ROWS)
        block.rows = block.pool[:count]


def _split(block: Block, width: float, room: float, values: dict) -> list[Block]:
    """``block`` as pieces that each fit a page. The pieces keep its id, so
    the values keep theirs."""
    if block.kind not in SPLITS or blocks.height(block, width, values) <= room:
        return [block]
    pieces: list[Block] = []
    rows = list(block.rows)
    while rows:
        piece = block.model_copy(deep=True, update={"rows": []})
        if pieces:
            piece.title, piece.help = (f"{block.title}, forts." if block.title else ""), ""
        while rows:
            piece.rows.append(rows[0])
            if len(piece.rows) > 1 and blocks.height(piece, width, values) > room:
                piece.rows.pop()
                break
            rows.pop(0)
        pieces.append(piece)
    return pieces


def build_pdf(form: Form, device: DeviceProfile) -> bytes:
    """The form as PDF bytes; sets the page, box and zones of every block in ``form``."""
    width, height = page_size(device)
    room = height - TOP - BOTTOM
    _grow(form)
    for section in form.sections:
        section.blocks = [
            piece
            for b in section.blocks
            for piece in _split(b, width - LEFT - MARGIN, room, form.values)
        ]
    shown = _shown(form)
    doc = pymupdf.open()
    links = _cover(doc, shown, width, height)
    for section in shown.sections:
        _section(doc, shown, section, form.values, width, height)
    for page in doc.pages(1):
        _footer(page, form, width, height)
    for rect, section in zip(links, shown.sections, strict=True):
        _link(doc[0], rect, section.page)
    for mine, drawn in zip(form.sections, shown.sections, strict=True):
        mine.page = drawn.page
        for block, laid in zip(mine.blocks, drawn.blocks, strict=True):
            block.page, block.rect = laid.page, laid.rect
            block.zones, block.geometry = laid.zones, laid.geometry
    doc.set_toc([[1, "Innehåll", 1]] + [[1, plain(s.title), s.page + 1] for s in form.sections])
    form.rmink = version("rmink")
    form.device = device.key
    doc.embfile_add(EMBEDDED, form.model_dump_json().encode())
    return doc.tobytes(garbage=3, deflate=True)
