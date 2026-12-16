"""Lay a Sigurd model out as a binder: a PDF whose pages lead to each other.

    Start      what the model holds, and how to read the pages
    Vyer       each view as a picture; a node in it leads to the node's page
    Typer      the types and relation types, and the nodes of each type
    a node     what it says, and every relation as a row that leads to the other end
    A–Ö        every node by name
    Taggar     the nodes of each tag
    Status     the nodes of each status

A view that is larger than a page gets an overview and a page per piece. Grey
tones and patterns stand in for Sigurd's colours: a type has a pattern and a
two-letter code, a status has a mark.
"""

from __future__ import annotations

import datetime as dt
import math
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.metadata import version

import pymupdf

from rmink import pages
from rmink.devices import DeviceProfile
from rmink.forms.blocks import BLACK, GREY, LIGHT
from rmink.pages import (
    DARK,
    NARROWEST,
    SHADE,
    TOP,
    WHITE,
    Canvas,
    Pages,
    Tab,
    W,
    hatch,
    sort_key,
    wrap,
)
from rmink.sigurd import layout as lay
from rmink.sigurd.model import (
    EMBEDDED,
    STATUSES,
    Binder,
    Layout,
    Link,
    Model,
    Node,
    PageRef,
    Shown,
    Source,
    View,
    content_hash,
)
from rmink.sigurd.views import Branch, Members, members, tree
from rmink.workbook.build import page_size, plain

TABS = [
    ("Start", "start"),
    ("Vyer", "vyer"),
    ("Typer", "typer"),
    ("A–Ö", "index"),
    ("Taggar", "taggar"),
    ("Status", "status"),
]
LEGENDS = {
    "start": "Tryck på en ruta eller en flik för att gå dit.",
    "vyer": "Tryck på en vy för att öppna den.",
    "vy": "Tryck på en nod för att gå till dess sida.",
    "typer": "Tryck på en typ för att se dess noder.",
    "typ": "Tryck på en rad för att gå till noden.",
    "nod": "Tryck på en relation för att gå till noden i andra änden.",
    "index": "Tryck på ett namn för att gå till noden.",
}
SIDE = 6  # nodes on each side of a node in the picture of what it is tied to
LABELLED = 15  # relations in a view: with more, their names are left out of the picture


# --- how a type and a status look --------------------------------------------------


@dataclass
class Style:
    code: str
    fill: tuple | None  # a grey tone, or None for white
    hatched: bool = False
    heavy: bool = False
    dashed: bool = False


_FILLS = [
    (None, False),
    ((0.86,) * 3, False),
    (None, True),
    ((0.66,) * 3, False),
    ((0.4,) * 3, False),
]


def codes(names: list[str]) -> dict[str, str]:
    """A two-letter code for each name, different for each."""
    out: dict[str, str] = {}
    used: set[str] = set()
    for name in names:
        letters = [c for c in plain(name) if c.isalnum()] or ["?"]
        first = letters[0].upper()
        tries = [first + c.lower() for c in letters[1:]] + [first + str(n) for n in range(1, 100)]
        code = next(c for c in tries if c not in used)
        used.add(code)
        out[name] = code
    return out


def styles(model: Model) -> dict[str, Style]:
    out = {}
    for n, (name, code) in enumerate(codes(model.types).items()):
        fill, hatched = _FILLS[n % len(_FILLS)]
        edge = (n // len(_FILLS)) % 3
        out[name] = Style(code, fill, hatched, heavy=edge == 1, dashed=edge == 2)
    return out


def swatch(c: Canvas, rect, style: Style | None) -> None:
    """A type's pattern in ``rect``."""
    if style is None:
        c.draw_rect(rect, color=LIGHT, width=0.5)
        return
    c.draw_rect(rect, color=None, fill=style.fill or WHITE)
    if style.hatched:
        hatch(c, rect, GREY, 2.4)
    c.draw_rect(
        rect,
        color=BLACK,
        width=1.3 if style.heavy else 0.6,
        dashes="[1.5 1.5] 0" if style.dashed else None,
    )


def status_mark(c: Canvas, x: float, y: float, status: str, r: float = 3.0) -> None:
    """A status as a mark centred on (x, y): red filled, yellow half filled, green a
    ring, planned a dashed ring."""
    if status == "red":
        c.draw_circle((x, y), r, color=BLACK, fill=BLACK, width=0.6)
    elif status == "yellow":
        c.draw_circle((x, y), r, color=BLACK, fill=WHITE, width=0.7)
        c.draw_rect((x - r, y - r * 0.2, x, y + r * 0.2), color=None, fill=BLACK)
        c.draw_polyline(
            [
                (x, y - r),
                (x - r * 0.7, y - r * 0.7),
                (x - r, y),
                (x - r * 0.7, y + r * 0.7),
                (x, y + r),
            ],
            color=None,
            fill=BLACK,
            closePath=True,
        )
    elif status == "green":
        c.draw_circle((x, y), r, color=BLACK, fill=WHITE, width=1.3)
    elif status == "planned":
        c.draw_circle((x, y), r, color=BLACK, fill=WHITE, width=0.7, dashes="[1.2 1.2] 0")


# --- what the pages are drawn from -------------------------------------------------


@dataclass
class Row:
    """A piece of a page that flows: how high it is and how to draw it at ``y``."""

    high: float
    draw: Callable[[Pages, float], None]
    heading: bool = False  # stays with the row after it


def flow(rows: list[Row], room: float) -> list[list[Row]]:
    """``rows`` over pages with ``room`` each; a heading is not left last on a page."""
    out: list[list[Row]] = [[]]
    used = 0.0
    for n, row in enumerate(rows):
        need = row.high
        if row.heading and n + 1 < len(rows):
            need += rows[n + 1].high
        if out[-1] and used + need > room:
            out.append([])
            used = 0.0
        out[-1].append(row)
        used += row.high
    return out


@dataclass
class ViewPlan:
    view: View
    found: Members
    placed: lay.Placed | None = None
    branches: list[Branch] = field(default_factory=list)
    loose: int = 0
    pieces: list[tuple[int, int, tuple, str]] = field(default_factory=list)  # col, row, rect, key
    key: str = ""
    art: pymupdf.Document | None = None


@dataclass
class Book:
    """The model with what the pages need worked out once."""

    model: Model
    binder: Binder
    style: dict[str, Style]
    node: dict[str, Node]
    out_of: dict[str, list[Link]]
    into: dict[str, list[Link]]
    by_type: dict[str, list[Node]]
    by_tag: dict[str, list[Node]]
    by_status: dict[str, list[Node]]
    views: list[ViewPlan] = field(default_factory=list)
    seen_in: dict[str, list[tuple[str, str]]] = field(default_factory=dict)  # node: (view, key)
    room: tuple[float, float] = (0.0, 0.0)


def _book(model: Model, binder: Binder) -> Book:
    by_name = sorted(model.nodes, key=lambda n: sort_key(n.name))
    out_of: dict[str, list[Link]] = {}
    into: dict[str, list[Link]] = {}
    for link in model.links:
        out_of.setdefault(link.source, []).append(link)
        into.setdefault(link.target, []).append(link)
    by_type: dict[str, list[Node]] = {t: [] for t in model.types}
    by_tag: dict[str, list[Node]] = {}
    by_status: dict[str, list[Node]] = {}
    for n in by_name:
        by_type.setdefault(n.type, []).append(n)
        for tag in n.tags:
            by_tag.setdefault(tag, []).append(n)
        if n.status:
            by_status.setdefault(n.status, []).append(n)
    return Book(
        model=model,
        binder=binder,
        style=styles(model),
        node={n.id: n for n in model.nodes},
        out_of=out_of,
        into=into,
        by_type={t: nodes for t, nodes in by_type.items() if nodes},
        by_tag=dict(sorted(by_tag.items(), key=lambda kv: sort_key(kv[0]))),
        by_status={s: by_status[s] for s in STATUSES if s in by_status},
    )


def _type_key(name: str) -> str:
    return f"typ/{name}"


def _more(key: str, n: int) -> str:
    """The key of a page's ``n``-th continuation (0 is the page itself)."""
    return key if not n else f"{key}/{n + 1}"


# --- rows that many pages use ------------------------------------------------------


def _node_row(b: Book, node: Node, note: str = "", high: float = 16.0) -> Row:
    """A node as a row that leads to its page: pattern, name, and a note in grey."""

    def draw(d: Pages, y: float) -> None:
        swatch(d.page, (d.x0, y + 3, d.x0 + 9, y + high - 4), b.style.get(node.type))
        x = d.x0 + 14
        if node.status:
            status_mark(d.page, x + 3, y + high / 2, node.status)
            x += 10
        right = d.x1 - (W(note, 7.5) + 6 if note else 0)
        d.text(x, y + high - 5, node.name or node.id, 9, width=right - x)
        if note:
            d.text(d.x1, y + high - 5, note, 7.5, color=GREY, align="right")
        d.page.draw_line((d.x0, y + high), (d.x1, y + high), color=SHADE, width=0.5)
        d.link((d.x0, y, d.x1, y + high), f"nod/{node.id}")
        d.layout.shown.setdefault(d.ref.key, []).append(
            Shown(id=node.id, rect=(d.x0, y, d.x1, y + high))
        )

    return Row(high, draw)


def _heading(title: str, hint: str = "") -> Row:
    return Row(22.0, lambda d, y: d.head(y + 3, title, hint) and None, heading=True)


def _lines(
    text: str, d_width: float, size: float = 8.5, color=BLACK, indent: float = 0.0
) -> list[Row]:
    """Text as rows of one line each, so that it can go on over pages."""
    step = size + 2.5

    def line(s: str) -> Row:
        return Row(step, lambda d, y: d.text(d.x0 + indent, y + size, s, size, color=color))

    return [line(s) for s in wrap(text, d_width - indent, size)]


def _draw_rows(d: Pages, rows: list[Row], y: float) -> float:
    for row in rows:
        row.draw(d, y)
        y += row.high
    return y


# --- views -------------------------------------------------------------------------


def _border(rect, towards) -> tuple[float, float]:
    """Where the line from the middle of ``rect`` to the point ``towards`` leaves it."""
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    dx, dy = towards[0] - cx, towards[1] - cy
    if not dx and not dy:
        return cx, cy
    kx = (rect[2] - rect[0]) / 2 / abs(dx) if dx else math.inf
    ky = (rect[3] - rect[1]) / 2 / abs(dy) if dy else math.inf
    k = min(kx, ky, 1.0)
    return cx + dx * k, cy + dy * k


def _head_of(c: Canvas, a, b, size: float = 4.0, color=GREY) -> None:
    """An arrowhead at ``b`` on the line from ``a``."""
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    if length < size:
        return
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    back = (b[0] - ux * size, b[1] - uy * size)
    c.draw_polyline(
        [
            b,
            (back[0] - uy * size * 0.4, back[1] + ux * size * 0.4),
            (back[0] + uy * size * 0.4, back[1] - ux * size * 0.4),
        ],
        color=None,
        fill=color,
        closePath=True,
    )


def _node_box(c: Canvas, b: Book, node: Node, rect, bold: bool = False) -> None:
    x0, y0, x1, y1 = rect
    c.draw_rect(rect, color=BLACK, fill=WHITE, width=1.2 if bold else 0.6)
    swatch(c, (x0, y0, x0 + 7, y1), b.style.get(node.type))
    lines = wrap(node.name or node.id, x1 - x0 - 12 - (7 if node.status else 0), 7, bold)
    if len(lines) > 2:
        lines = [lines[0], lines[1].rstrip() + "..."]
    y = (y0 + y1) / 2 + 2.5 - (len(lines) - 1) * 3.9
    for s in lines:
        pages.label(c, x0 + 10, y, s, 7, bold=bold, width=x1 - x0 - 12)
        y += 7.8
    if node.status:
        status_mark(c, x1 - 5, y0 + 5.5, node.status, 2.6)


def _art(b: Book, plan: ViewPlan) -> pymupdf.Document:
    """The whole view drawn once, on a page of its own size."""
    placed = plan.placed
    doc = pymupdf.open()
    c = Canvas(doc.new_page(width=max(placed.width, 10) + 2, height=max(placed.height, 10) + 2))
    solid, dashed, heads = [], [], []
    for link in plan.found.links:
        if link.source == link.target:
            continue
        ra, rb = placed.rects[link.source], placed.rects[link.target]
        ca = ((ra[0] + ra[2]) / 2 + 1, (ra[1] + ra[3]) / 2 + 1)
        cb = ((rb[0] + rb[2]) / 2 + 1, (rb[1] + rb[3]) / 2 + 1)
        a = _border([v + 1 for v in ra], cb)
        e = _border([v + 1 for v in rb], ca)
        (dashed if link.type in b.model.dashed else solid).append((a, e))
        if link.type not in b.model.undirected:
            heads.append((a, e))
    for lines, dashes in ((solid, None), (dashed, "[2 2] 0")):
        if lines:
            for a, e in lines:
                c.shape.draw_line(pymupdf.Point(a), pymupdf.Point(e))
            c.shape.finish(color=GREY, width=0.5, dashes=dashes, closePath=False)
    for a, e in heads:
        _head_of(c, a, e)
    if len(plan.found.links) <= LABELLED:
        for link in plan.found.links:
            name = link.label or link.type
            if name and link.source != link.target:
                ra, rb = placed.rects[link.source], placed.rects[link.target]
                mx = (ra[0] + ra[2] + rb[0] + rb[2]) / 4 + 1
                my = (ra[1] + ra[3] + rb[1] + rb[3]) / 4 + 1
                pages.label(c, mx, my - 1.5, name, 6.5, color=DARK, align="center", width=80)
    for node in plan.found.nodes:
        r = placed.rects[node.id]
        _node_box(c, b, node, (r[0] + 1, r[1] + 1, r[2] + 1, r[3] + 1))
    c.commit()
    return doc


def _plan_view(b: Book, view: View) -> ViewPlan:
    found = members(b.model, view)
    plan = ViewPlan(view, found, key=f"vy/{view.id}")
    if view.layout == "hierarchy" and view.hierarchy.get("typeChain"):
        plan.branches, plan.loose = tree(b.model, view, found)
        return plan
    plan.placed = lay.place(view, found.nodes, found.links)
    if plan.placed.width <= b.room[0] and plan.placed.height <= b.room[1]:
        return plan
    n = 0
    for col, row, rect in lay.tiles(plan.placed.width, plan.placed.height, b.room):
        if any(_overlap(r, rect) for r in plan.placed.rects.values()):
            n += 1
            plan.pieces.append((col, row, rect, f"{plan.key}/{n}"))
    return plan


def _overlap(a, b) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def _inside(a, b) -> bool:
    return a[0] >= b[0] - 0.5 and a[2] <= b[2] + 0.5 and a[1] >= b[1] - 0.5 and a[3] <= b[3] + 0.5


def _note_seen(b: Book, plan: ViewPlan) -> None:
    """For each node of the view: the page where it is shown whole."""
    label = plan.view.label
    if plan.placed is None:
        return
    for node in plan.found.nodes:
        rect = plan.placed.rects[node.id]
        key = plan.key
        if plan.pieces:
            key = next(
                (k for _, _, piece, k in plan.pieces if _inside(rect, piece)), plan.pieces[0][3]
            )
        b.seen_in.setdefault(node.id, []).append((label, key))


def _view_notes(plan: ViewPlan) -> str:
    notes = list(plan.found.notes)
    if plan.placed is not None and plan.placed.made:
        notes.append(
            "Sigurd ritar vyn själv varje gång; här står noderna i lager efter sina relationer."
        )
    if plan.loose:
        notes.append(f"{plan.loose} noder har ingen plats i kedjan och visas inte.")
    return " ".join(notes)


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _vy(d: Pages, b: Book, plan: ViewPlan, part: int) -> None:
    """A view that fits a page (``part`` 0), or the overview of one that does not,
    or one of its pieces (``part`` from 1)."""
    view, found, placed = plan.view, plan.found, plan.placed
    sub = _count(len(found.nodes), "nod", "noder")
    sub += " · " + _count(len(found.links), "relation", "relationer")
    if part:
        sub = f"Del {part} av {len(plan.pieces)} · {sub}"
    d.bar(view.label, sub, ("Översikt", plan.key) if part else ("Vyer", "vyer"))
    top = TOP + 4
    if not found.nodes:
        d.text(d.x0, top + 14, "Vyn visar inga noder.", 10, color=GREY)
        return
    if plan.art is None:
        plan.art = _art(b, plan)
    page = d.page.page
    if part:
        col, row, piece, _ = plan.pieces[part - 1]
        clip = pymupdf.Rect(
            piece[0], piece[1], min(piece[2], placed.width + 2), min(piece[3], placed.height + 2)
        )
        at = pymupdf.Rect(d.x0, top, d.x0 + clip.width, top + clip.height)
        page.show_pdf_page(at, plan.art, 0, clip=clip)
        for node in found.nodes:
            r = placed.rects[node.id]
            if _overlap(r, piece):
                box = pymupdf.Rect(r[0] + 1, r[1] + 1, r[2] + 1, r[3] + 1)
                box = (
                    pymupdf.Rect(
                        box.x0 - clip.x0 + at.x0,
                        box.y0 - clip.y0 + at.y0,
                        box.x1 - clip.x0 + at.x0,
                        box.y1 - clip.y0 + at.y0,
                    )
                    & at
                )
                if box.width > 6 and box.height > 6:
                    d.link(box, f"nod/{node.id}")
                    d.layout.shown.setdefault(d.ref.key, []).append(
                        Shown(id=node.id, rect=tuple(box))
                    )
        _locator(d, plan, part)
        return
    note = _view_notes(plan)
    low = d.bottom - 6
    if note:
        lines = wrap(note, d.x1 - d.x0, 7.5)[:3]
        low -= len(lines) * 9.5 + 2
        for n, s in enumerate(lines):
            d.text(d.x0, low + 10 + n * 9.5, s, 7.5, color=GREY)
    if not plan.pieces:
        at = pymupdf.Rect(0, 0, placed.width + 2, placed.height + 2)
        dx = d.x0 + max(0.0, (d.x1 - d.x0 - at.width) / 2)
        at = pymupdf.Rect(dx, top, dx + at.width, top + at.height)
        page.show_pdf_page(at, plan.art, 0)
        for node in found.nodes:
            r = placed.rects[node.id]
            box = (r[0] + 1 + at.x0, r[1] + 1 + at.y0, r[2] + 1 + at.x0, r[3] + 1 + at.y0)
            d.link(box, f"nod/{node.id}")
            d.layout.shown.setdefault(d.ref.key, []).append(Shown(id=node.id, rect=box))
        return
    # the overview: the whole view small, with its pieces marked out
    k = min((d.x1 - d.x0) / (placed.width + 2), (low - top - 14) / (placed.height + 2))
    at = pymupdf.Rect(
        d.x0, top + 12, d.x0 + (placed.width + 2) * k, top + 12 + (placed.height + 2) * k
    )
    d.text(
        d.x0, top + 8, "Vyn är större än sidan. Tryck på en del för att öppna den.", 7.5, color=GREY
    )
    page.show_pdf_page(at, plan.art, 0)
    for n, (_, _, piece, key) in enumerate(plan.pieces, 1):
        r = pymupdf.Rect(
            at.x0 + piece[0] * k,
            at.y0 + piece[1] * k,
            at.x0 + min(piece[2], placed.width + 2) * k,
            at.y0 + min(piece[3], placed.height + 2) * k,
        )
        d.page.draw_rect(r, color=BLACK, width=0.5, dashes="[2 2] 0")
        tag = pymupdf.Rect(r.x0, r.y0, r.x0 + 15, r.y0 + 11)
        d.page.draw_rect(tag, color=BLACK, fill=WHITE, width=0.5)
        d.text(tag.x0 + 7.5, tag.y1 - 3, str(n), 7.5, bold=True, align="center")
        d.link(r, key)


def _locator(d: Pages, plan: ViewPlan, part: int) -> None:
    """Bottom right on a piece of a view: the pieces as a small grid, to go sideways."""
    cols = max(p[0] for p in plan.pieces) + 1
    rows = max(p[1] for p in plan.pieces) + 1
    cell = min(13.0, 150.0 / cols, 60.0 / rows)
    x0 = d.x1 - cols * cell
    y0 = d.bottom - 4 - rows * cell
    d.page.draw_rect((x0 - 3, y0 - 3, d.x1 + 3, d.bottom - 1), color=None, fill=WHITE)
    for n, (col, row, _, key) in enumerate(plan.pieces, 1):
        r = pymupdf.Rect(
            x0 + col * cell, y0 + row * cell, x0 + (col + 1) * cell, y0 + (row + 1) * cell
        )
        if n == part:
            d.page.draw_rect(r, color=BLACK, fill=DARK, width=0.5)
        else:
            d.page.draw_rect(r, color=BLACK, fill=WHITE, width=0.5)
            d.link(r, key, body=False)
            d.layout.links.setdefault(d.ref.key, []).append(tuple(r))


def _tree_rows(b: Book, plan: ViewPlan) -> list[Row]:
    rows: list[Row] = []

    def add(branch: Branch, depth: int) -> None:
        node = branch.node
        kids = len(branch.children)
        high = 18.0 if not depth else 15.0

        def draw(d: Pages, y: float, node=node, depth=depth, high=high, n=kids) -> None:
            x = d.x0 + depth * 16
            if depth:
                d.page.draw_line((x - 9, y), (x - 9, y + high / 2), color=LIGHT, width=0.6)
                d.page.draw_line(
                    (x - 9, y + high / 2), (x - 2, y + high / 2), color=LIGHT, width=0.6
                )
            else:
                d.page.draw_rect((d.x0, y + 1, d.x1, y + high - 1), color=None, fill=SHADE)
            swatch(d.page, (x, y + 3.5, x + 9, y + high - 3.5), b.style.get(node.type))
            tx = x + 14
            if node.status:
                status_mark(d.page, tx + 3, y + high / 2, node.status)
                tx += 10
            note = str(n) if n else ""
            d.text(
                tx,
                y + high - 5,
                node.name or node.id,
                9 if not depth else 8.5,
                bold=not depth,
                width=d.x1 - tx - 24,
            )
            if note:
                d.text(d.x1 - 4, y + high - 5, note, 7.5, color=GREY, align="right")
            d.link((x, y, d.x1, y + high), f"nod/{node.id}")
            d.layout.shown.setdefault(d.ref.key, []).append(
                Shown(id=node.id, rect=(x, y, d.x1, y + high))
            )

        rows.append(Row(high, draw))
        for child in sorted(branch.children, key=lambda c: sort_key(c.node.name)):
            add(child, depth + 1)

    for branch in sorted(plan.branches, key=lambda c: sort_key(c.node.name)):
        add(branch, 0)
        rows.append(Row(4.0, lambda d, y: None))
    return rows


def _vy_tree(d: Pages, b: Book, plan: ViewPlan, rows: list[Row], n: int) -> None:
    chain = " > ".join(plan.view.hierarchy.get("typeChain") or [])
    d.bar(plan.view.label, chain, ("Vyer", "vyer"))
    y = TOP + 4
    if not n:
        note = _view_notes(plan)
        for s in wrap(note, d.x1 - d.x0, 7.5)[:3] if note else []:
            d.text(d.x0, y + 8, s, 7.5, color=GREY)
            y += 9.5
        y += 2 if note else 0
    if not rows:
        d.text(d.x0, y + 14, "Vyn visar inga noder.", 10, color=GREY)
    _draw_rows(d, rows, y)


def _vyer(d: Pages, b: Book, part: list[ViewPlan], n: int) -> None:
    d.bar("Vyer", _count(len(b.views), "vy", "vyer"))
    y = TOP + 6
    for plan in part:
        high = 26.0
        d.page.draw_rect((d.x0, y, d.x1, y + high - 4), color=BLACK, width=0.6)
        d.text(d.x0 + 8, y + 14.5, plan.view.label, 10, bold=True, width=d.x1 - d.x0 - 120)
        kind = (
            "kedja av typer"
            if plan.branches or plan.placed is None
            else (f"{len(plan.pieces)} delar" if plan.pieces else "en sida")
        )
        note = f"{_count(len(plan.found.nodes), 'nod', 'noder')} · {kind}"
        d.text(d.x1 - 8, y + 14.5, note, 7.5, color=GREY, align="right")
        d.link((d.x0, y, d.x1, y + high - 4), plan.key)
        y += high


# --- types -------------------------------------------------------------------------


def _typer(d: Pages, b: Book, part: list[str], n: int) -> None:
    model = b.model
    d.bar("Typer", _count(len(b.by_type), "typ", "typer"), ("Relationstyper", "relationer"))
    y = TOP + 6
    most = max(len(nodes) for nodes in b.by_type.values())
    for name in part:
        style = b.style.get(name)
        count = len(b.by_type[name])
        swatch(d.page, (d.x0, y + 2, d.x0 + 14, y + 16), style)
        d.text(d.x0 + 20, y + 13, style.code if style else "", 8, color=GREY)
        d.text(d.x0 + 38, y + 13, name or "(utan typ)", 10, width=d.x1 - d.x0 - 150)
        wide = 70.0 * count / most
        d.page.draw_rect(
            (d.x1 - 100, y + 6, d.x1 - 100 + max(wide, 1.5), y + 12), color=None, fill=GREY
        )
        d.text(d.x1, y + 13, str(count), 9, align="right")
        d.page.draw_line((d.x0, y + 19), (d.x1, y + 19), color=SHADE, width=0.5)
        d.link((d.x0, y, d.x1, y + 19), _type_key(name))
        y += 20
    if not model.types:
        d.text(d.x0, y + 14, "Modellen har inga typer.", 10, color=GREY)


def _rel_rows(b: Book) -> list[Row]:
    pairs: dict[str, Counter] = {}
    for link in b.model.links:
        a, e = b.node[link.source].type, b.node[link.target].type
        pairs.setdefault(link.type, Counter())[(a, e)] += 1
    rows: list[Row] = []
    names = sorted(pairs, key=lambda t: (-sum(pairs[t].values()), sort_key(t)))
    for name in names:
        total = sum(pairs[name].values())

        def head(d: Pages, y: float, name=name, total=total) -> None:
            dash = "[2 2] 0" if name in b.model.dashed else None
            d.page.draw_line((d.x0, y + 9), (d.x0 + 20, y + 9), color=BLACK, width=0.9, dashes=dash)
            if name not in b.model.undirected:
                _head_of(d.page, (d.x0, y + 9), (d.x0 + 24, y + 9), 5, BLACK)
            d.text(d.x0 + 30, y + 12.5, name or "(utan typ)", 10, bold=True, width=d.x1 - d.x0 - 70)
            d.text(d.x1, y + 12.5, str(total), 9, align="right")

        rows.append(Row(17.0, head, heading=True))
        for (a, e), count in pairs[name].most_common(4):

            def pair(d: Pages, y: float, a=a, e=e, count=count) -> None:
                x = d.x0 + 30
                half = (d.x1 - x - 60) / 2
                swatch(d.page, (x, y + 2, x + 8, y + 10), b.style.get(a))
                d.text(x + 12, y + 9.5, a or "(utan typ)", 8, width=half - 26)
                mid = x + half
                d.page.draw_line((mid - 10, y + 6), (mid, y + 6), color=GREY, width=0.6)
                _head_of(d.page, (mid - 10, y + 6), (mid + 3, y + 6), 4)
                swatch(d.page, (mid + 8, y + 2, mid + 16, y + 10), b.style.get(e))
                d.text(mid + 20, y + 9.5, e or "(utan typ)", 8, width=half - 26)
                d.text(d.x1, y + 9.5, str(count), 7.5, color=GREY, align="right")
                d.link((x, y, mid - 12, y + 12), _type_key(a))
                d.link((mid + 6, y, d.x1 - 30, y + 12), _type_key(e))

            rows.append(Row(12.5, pair))
        rest = len(pairs[name]) - 4
        if rest > 0:
            rows.append(
                Row(
                    11.0,
                    lambda d, y, rest=rest: d.text(
                        d.x0 + 30, y + 8.5, f"och {rest} par av typer till", 7.5, color=GREY
                    ),
                )
            )
        rows.append(
            Row(
                6.0,
                lambda d, y: d.page.draw_line((d.x0, y + 3), (d.x1, y + 3), color=SHADE, width=0.5),
            )
        )
    return rows


def _relationer(d: Pages, b: Book, rows: list[Row], n: int) -> None:
    d.bar("Relationstyper", "vilka typer de binder ihop", ("Typer", "typer"))
    if not rows:
        d.text(d.x0, TOP + 20, "Modellen har inga relationer.", 10, color=GREY)
    _draw_rows(d, rows, TOP + 6)


def _typ(d: Pages, b: Book, name: str, rows: list[Row], n: int) -> None:
    style = b.style.get(name)
    total = len(b.by_type[name])
    d.bar(
        name or "(utan typ)",
        f"{style.code if style else ''} · {_count(total, 'nod', 'noder')}",
        ("Typer", "typer"),
    )
    _draw_rows(d, rows, TOP + 6)


def _typ_rows(b: Book, name: str) -> list[Row]:
    rows = []
    for node in b.by_type[name]:
        n_out, n_in = len(b.out_of.get(node.id, [])), len(b.into.get(node.id, []))
        rows.append(_node_row(b, node, f"{n_out} ut · {n_in} in"))
    return rows


# --- a node ------------------------------------------------------------------------


def _head_row(b: Book, node: Node) -> Row:
    model = b.model
    chips = list(node.tags)
    high = 34.0 + (13.0 if chips else 0.0)

    def draw(d: Pages, y: float) -> None:
        style = b.style.get(node.type)
        swatch(d.page, (d.x0, y + 2, d.x0 + 26, y + 28), style)
        x = d.x0 + 34
        d.text(x, y + 12, node.type or "(utan typ)", 10, bold=True, width=d.x1 - x - 130)
        d.text(x, y + 24, f"Kod {style.code}" if style else "", 7.5, color=GREY)
        d.link((d.x0, y, x + 110, y + 30), _type_key(node.type))
        rx = d.x1
        if node.status:
            label = model.status_label(node.status)
            d.text(rx, y + 12, label, 9, align="right", width=110)
            status_mark(d.page, rx - min(W(label, 9), 110) - 8, y + 9, node.status, 3.5)
            d.link((rx - 126, y, rx, y + 16), f"status/{node.status}")
        if node.ic:
            krt = "  ".join(f"{k.upper()} {node.ic[k]}" for k in ("k", "r", "t") if k in node.ic)
            d.text(rx, y + 24, krt, 7.5, color=GREY, align="right")
        tx = d.x0
        for tag in chips:
            wide = min(W(tag, 7.5) + 10, 150.0)
            if tx + wide > d.x1:
                break
            rect = (tx, y + 33, tx + wide, y + 44)
            d.page.draw_rect(rect, color=GREY, width=0.5, radius=0.3)
            d.text(tx + 5, y + 41.5, tag, 7.5, width=wide - 8)
            d.link(rect, f"tagg/{tag}")
            tx += wide + 4

    return Row(high + 4, draw)


def _near(b: Book, node: Node) -> tuple[list[Node], list[Node]]:
    """The different nodes with a relation into ``node`` and out of it."""
    into = list(
        dict.fromkeys(link.source for link in b.into.get(node.id, []) if link.source != node.id)
    )
    out = list(
        dict.fromkeys(link.target for link in b.out_of.get(node.id, []) if link.target != node.id)
    )
    return [b.node[i] for i in into], [b.node[i] for i in out]


def _context_row(b: Book, node: Node) -> Row | None:
    """The node between those with a relation to it (left) and those it has one to (right)."""
    into, out = _near(b, node)
    if not into and not out:
        return None
    shown = max(min(len(into), SIDE), min(len(out), SIDE), 1)
    pitch, box = 19.0, 15.0
    more = len(into) > SIDE or len(out) > SIDE
    high = max(shown * pitch, 34.0) + (11.0 if more else 0.0) + 8

    def draw(d: Pages, y: float) -> None:
        wide = 122.0
        body = max(shown * pitch, 34.0)
        cx0, cx1 = (d.x0 + d.x1) / 2 - 48, (d.x0 + d.x1) / 2 + 48
        cy = y + 4 + body / 2
        centre = (cx0, cy - 15, cx1, cy + 15)
        for side, nodes in ((-1, into), (1, out)):
            part = nodes[:SIDE]
            top = cy - len(part) * pitch / 2 + (pitch - box) / 2
            for n, other in enumerate(part):
                x0 = d.x0 if side < 0 else d.x1 - wide
                rect = (x0, top + n * pitch, x0 + wide, top + n * pitch + box)
                my = (rect[1] + rect[3]) / 2
                a = (rect[2], my) if side < 0 else (cx1, cy + (my - cy) * 0.35)
                e = (cx0, cy + (my - cy) * 0.35) if side < 0 else (rect[0], my)
                d.page.draw_line(a, e, color=GREY, width=0.5)
                _head_of(d.page, a, e, 3.5)
                d.page.draw_rect(rect, color=BLACK, fill=WHITE, width=0.5)
                swatch(d.page, (rect[0], rect[1], rect[0] + 6, rect[3]), b.style.get(other.type))
                d.text(rect[0] + 9, rect[3] - 4.5, other.name or other.id, 7.5, width=wide - 12)
                d.link(rect, f"nod/{other.id}")
            if len(nodes) > SIDE:
                x = d.x0 if side < 0 else d.x1
                d.text(
                    x,
                    y + 4 + body + 8,
                    f"+ {len(nodes) - SIDE} till, se listan",
                    7,
                    color=GREY,
                    align="left" if side < 0 else "right",
                )
        d.page.draw_rect(centre, color=BLACK, fill=WHITE, width=1.4)
        swatch(d.page, (cx0, centre[1], cx0 + 7, centre[3]), b.style.get(node.type))
        lines = wrap(node.name or node.id, 96 - 14, 8, True)[:3]
        ty = cy + 3 - (len(lines) - 1) * 4.5
        for s in lines:
            d.text(cx0 + 10, ty, s, 8, bold=True, width=96 - 13)
            ty += 9

    return Row(high, draw)


def _relation_rows(b: Book, node: Node, links: list[Link], out: bool) -> list[Row]:
    groups: dict[str, list[Link]] = {}
    for link in links:
        groups.setdefault(link.type, []).append(link)
    rows: list[Row] = []
    for name in sorted(groups, key=sort_key):
        part = sorted(
            groups[name], key=lambda k: sort_key(b.node[k.target if out else k.source].name)
        )

        count = len(part)

        def head(d: Pages, y: float, name=name, n=count) -> None:
            a, e = (
                ((d.x0, y + 8), (d.x0 + 16, y + 8)) if out else ((d.x0 + 16, y + 8), (d.x0, y + 8))
            )
            d.page.draw_line(a, e, color=BLACK, width=0.8)
            _head_of(d.page, a, e, 4.5, BLACK)
            d.text(d.x0 + 22, y + 11, name or "(utan typ)", 8.5, bold=True, width=d.x1 - d.x0 - 60)
            d.text(d.x1, y + 11, str(n), 7.5, color=GREY, align="right")

        rows.append(Row(15.0, head, heading=True))
        for link in part:
            other = b.node[link.target if out else link.source]
            said = link.label or link.description
            high = 15.0

            def draw(d: Pages, y: float, link=link, other=other, said=said, high=high) -> None:
                x = d.x0 + 22
                swatch(d.page, (x, y + 3, x + 8, y + high - 4), b.style.get(other.type))
                tx = x + 13
                if other.status:
                    status_mark(d.page, tx + 3, y + high / 2, other.status, 2.6)
                    tx += 9
                note = other.type
                right = d.x1 - min(W(note, 7), 90) - 6
                name_w = min(W(other.name or other.id, 9), right - tx)
                d.text(tx, y + high - 5, other.name or other.id, 9, width=right - tx)
                if said and right - tx - name_w > 40:
                    d.text(
                        tx + name_w + 6,
                        y + high - 5,
                        said,
                        7,
                        color=GREY,
                        width=right - tx - name_w - 8,
                    )
                d.text(d.x1, y + high - 5, note, 7, color=GREY, align="right", width=90)
                d.page.draw_line((x, y + high), (d.x1, y + high), color=SHADE, width=0.5)
                d.link((x, y, d.x1, y + high), f"nod/{other.id}")
                d.layout.shown.setdefault(d.ref.key, []).append(
                    Shown(kind="link", id=link.id, rect=(x, y, d.x1, y + high))
                )

            rows.append(Row(high, draw))
        rows.append(Row(4.0, lambda d, y: None))
    return rows


def _field_rows(b: Book, node: Node, width: float) -> list[Row]:
    rows: list[Row] = []
    known = [f for f in b.model.fields if f.scope == "node" and f.key in node.props]
    rest = [k for k in node.props if k not in {f.key for f in known}]
    for key in [*(f.key for f in known), *rest]:
        f = b.model.field(key)
        value = f.text(node.props[key])
        if not value.strip():
            continue
        lines = wrap(value, width - 128, 8.5)[:6]

        def draw(d: Pages, y: float, f=f, lines=lines) -> None:
            d.text(d.x0, y + 9, f.label, 8, color=GREY, width=120)
            for n, s in enumerate(lines):
                d.text(d.x0 + 128, y + 9 + n * 10.5, s, 8.5)
            d.page.draw_line(
                (d.x0, y + len(lines) * 10.5 + 2.5),
                (d.x1, y + len(lines) * 10.5 + 2.5),
                color=SHADE,
                width=0.5,
            )

        rows.append(Row(len(lines) * 10.5 + 4, draw))
    return rows


def _nod_rows(b: Book, node: Node, width: float) -> list[Row]:
    rows = [_head_row(b, node)]
    if context := _context_row(b, node):
        rows += [_heading("Sammanhang", "in till vänster, ut till höger"), context]
    if node.description.strip():
        rows += [
            _heading("Beskrivning"),
            *_lines(node.description, width),
            Row(5.0, lambda d, y: None),
        ]
    if node.comment.strip():
        rows += [
            _heading("Kommentar"),
            *_lines(node.comment, width, color=DARK),
            Row(5.0, lambda d, y: None),
        ]
    if fields := _field_rows(b, node, width):
        rows += [_heading("Fält"), *fields, Row(5.0, lambda d, y: None)]
    out, into = b.out_of.get(node.id, []), b.into.get(node.id, [])
    if out:
        rows += [
            _heading("Relationer ut", _count(len(out), "relation", "relationer")),
            *_relation_rows(b, node, out, True),
        ]
    if into:
        rows += [
            _heading("Relationer in", _count(len(into), "relation", "relationer")),
            *_relation_rows(b, node, into, False),
        ]
    if seen := b.seen_in.get(node.id):
        rows.append(_heading("Finns i vyer"))
        for label, key in seen:

            def draw(d: Pages, y: float, label=label, key=key) -> None:
                d.page.draw_rect((d.x0, y + 1, d.x1, y + 14), color=GREY, width=0.5)
                d.text(d.x0 + 6, y + 10.5, label, 8.5, width=d.x1 - d.x0 - 12)
                d.link((d.x0, y + 1, d.x1, y + 14), key)

            rows.append(Row(16.0, draw))
    if len(rows) == 1:
        rows.append(
            Row(
                20.0,
                lambda d, y: d.text(
                    d.x0, y + 14, "Noden har ingen beskrivning och inga relationer.", 9, color=GREY
                ),
            )
        )
    return rows


def _nod(d: Pages, b: Book, node: Node, rows: list[Row], n: int, of: int) -> None:
    note = node.type if of == 1 else f"{node.type} · sida {n + 1} av {of}"
    up = (b.style[node.type].code if node.type in b.style else "Typ", _type_key(node.type))
    d.bar(node.name or node.id, note, up)
    _draw_rows(d, rows, TOP + 4)


# --- lists -------------------------------------------------------------------------


def _index_columns(b: Book, per: int) -> list[list[tuple[str, Node | None]]]:
    """Every node by name, with a letter before each new first letter, in columns of ``per``."""
    items: list[tuple[str, Node | None]] = []
    letter = ""
    for node in sorted(b.model.nodes, key=lambda n: sort_key(n.name)):
        first = (plain(node.name).strip()[:1] or "?").upper()
        if first != letter:
            letter = first
            items.append((letter, None))
        items.append((node.name or node.id, node))
    return [items[i : i + per] for i in range(0, len(items), per)]


def _index(d: Pages, b: Book, columns: list[list[tuple[str, Node | None]]], n: int) -> None:
    d.bar("A–Ö", _count(len(b.model.nodes), "nod", "noder"))
    gap = 10.0
    wide = (d.x1 - d.x0 - gap) / 2
    for col, items in enumerate(columns):
        x = d.x0 + col * (wide + gap)
        y = TOP + 4
        for text, node in items:
            if node is None:
                d.page.draw_rect((x, y + 1, x + wide, y + 10.5), color=None, fill=SHADE)
                d.text(x + 3, y + 9, text, 8, bold=True)
            else:
                style = b.style.get(node.type)
                d.text(x + 3, y + 8.5, text, 8, width=wide - 22)
                d.text(
                    x + wide, y + 8.5, style.code if style else "", 6.5, color=GREY, align="right"
                )
                d.link((x, y, x + wide, y + 11), f"nod/{node.id}")
            y += 11


def _taggar(d: Pages, b: Book, part: list[str], n: int) -> None:
    d.bar("Taggar", _count(len(b.by_tag), "tagg", "taggar"))
    y = TOP + 6
    for tag in part:
        said = b.model.tag_info.get(tag, "")
        d.text(d.x0, y + 12, tag, 9.5, bold=True, width=170)
        if said:
            d.text(d.x0 + 176, y + 12, said, 7.5, color=GREY, width=d.x1 - d.x0 - 206)
        d.text(d.x1, y + 12, str(len(b.by_tag[tag])), 9, align="right")
        d.page.draw_line((d.x0, y + 17), (d.x1, y + 17), color=SHADE, width=0.5)
        d.link((d.x0, y, d.x1, y + 17), f"tagg/{tag}")
        y += 18


def _listing(title: str, note: str, up: tuple[str, str]):
    def view(d: Pages, b: Book, rows: list[Row], n: int) -> None:
        d.bar(title, note, up)
        _draw_rows(d, rows, TOP + 6)

    return view


def _status(d: Pages, b: Book) -> None:
    model = b.model
    d.bar("Status", "noderna efter status")
    y = TOP + 8
    for status in STATUSES:
        nodes = b.by_status.get(status, [])
        rect = (d.x0, y, d.x1, y + 40)
        d.page.draw_rect(rect, color=BLACK if nodes else LIGHT, width=0.6)
        status_mark(d.page, d.x0 + 20, y + 20, status, 7)
        d.text(
            d.x0 + 40,
            y + 25,
            model.status_label(status),
            12,
            bold=True,
            color=BLACK if nodes else GREY,
            width=d.x1 - d.x0 - 110,
        )
        d.text(
            d.x1 - 10,
            y + 26,
            str(len(nodes)),
            15,
            bold=True,
            align="right",
            color=BLACK if nodes else GREY,
        )
        d.link(rect, f"status/{status}")
        y += 46
    none = sum(not n.status for n in model.nodes)
    d.text(d.x0, y + 12, f"{model.status_label('')}: {none}", 9, color=GREY)


def _start(d: Pages, b: Book) -> None:
    model, binder = b.model, b.binder
    d.bar("Start", f"varv {binder.revision}")
    y = TOP + 16
    for s in wrap(model.title, d.x1 - d.x0, 19, True)[:3]:
        d.text(d.x0, y + 16, s, 19, bold=True)
        y += 23
    built = binder.built.isoformat() if binder.built else ""
    d.text(
        d.x0, y + 10, f"Ur Sigurd: {model.source} · byggd {built}", 8, color=GREY, width=d.x1 - d.x0
    )
    y += 24
    tiles = [
        (len(model.nodes), "noder", "index"),
        (len(model.links), "relationer", "relationer"),
        (len(b.by_type), "typer", "typer"),
        (len(b.views), "vyer", "vyer"),
    ]
    wide = (d.x1 - d.x0 - 3 * 6) / 4
    for n, (count, label, key) in enumerate(tiles):
        rect = pymupdf.Rect(d.x0 + n * (wide + 6), y, d.x0 + n * (wide + 6) + wide, y + 46)
        on = d.link(rect, key)
        d.page.draw_rect(rect, color=BLACK if on else LIGHT, width=0.8 if on else 0.5)
        d.text(rect.x0 + 7, rect.y0 + 24, str(count), 17, bold=True, color=BLACK if on else GREY)
        d.text(rect.x0 + 7, rect.y0 + 38, label, 8.5, color=GREY)
    y += 60
    y = d.head(y, "Största typerna")
    most = sorted(b.by_type.items(), key=lambda kv: -len(kv[1]))[:6]
    top = max((len(nodes) for _, nodes in most), default=1)
    for name, nodes in most:
        swatch(d.page, (d.x0, y + 2, d.x0 + 11, y + 13), b.style.get(name))
        d.text(d.x0 + 17, y + 11, name or "(utan typ)", 9, width=150)
        d.page.draw_rect(
            (d.x0 + 175, y + 4, d.x0 + 175 + max(150.0 * len(nodes) / top, 1.5), y + 11),
            color=None,
            fill=GREY,
        )
        d.text(d.x1, y + 11, str(len(nodes)), 9, align="right")
        d.link((d.x0, y, d.x1, y + 15), _type_key(name))
        y += 16
    y += 10
    y = d.head(y, "Så läser du sidorna")
    sample = pymupdf.Rect(d.x0, y + 2, d.x0 + lay.BOX[0], y + 2 + lay.BOX[1])
    d.page.draw_rect(sample, color=BLACK, fill=WHITE, width=0.6)
    swatch(
        d.page, (sample.x0, sample.y0, sample.x0 + 7, sample.y1), next(iter(b.style.values()), None)
    )
    d.text(sample.x0 + 10, sample.y0 + 13.5, "En nod", 7)
    status_mark(d.page, sample.x1 - 5, sample.y0 + 5.5, "green", 2.6)
    for n, s in enumerate(
        [
            "Mönstret i kanten visar nodens typ, märket i hörnet dess status.",
            "Tryck på en nod, en rad eller en ruta för att gå dit. Pilarna högst upp",
            "bläddrar bland sidor av samma slag, flikarna till höger byter del.",
        ]
    ):
        d.text(sample.x1 + 10, y + 9 + n * 10.5, s, 8)
    y += 40
    x = d.x0
    for status in STATUSES:
        status_mark(d.page, x + 5, y + 5, status, 4)
        label = model.status_label(status)
        d.text(x + 14, y + 8, label, 8, width=76)
        x += 92
    y += 22
    for note in model.notes:
        for s in wrap(note, d.x1 - d.x0, 8):
            d.text(d.x0, y + 9, s, 8, color=GREY)
            y += 10.5


# --- the pages in order ------------------------------------------------------------


def _paged(rows: list, per: int) -> list[list]:
    return [rows[i : i + per] for i in range(0, len(rows), per)] or [[]]


def page_plan(b: Book, width: float, height: float) -> list[tuple[PageRef, Callable]]:
    """The pages in the order a swipe forward takes them, each with what draws it."""
    room = height - 24.0 - TOP - 8  # under the bar, over the foot
    text_wide = width - 30.0 - 8 - 42.0
    out: list[tuple[PageRef, Callable]] = []

    def add(kind: str, key: str, title: str, tab: str, level: int, draw: Callable) -> None:
        out.append((PageRef(kind=kind, key=key, title=title, tab=tab, level=level), draw))

    def paged(kind, key, title, tab, level, parts, view) -> None:
        for n, part in enumerate(parts):
            add(
                kind,
                _more(key, n),
                title if not n else f"{title} ({n + 1})",
                tab,
                level if not n else 0,
                lambda d, part=part, n=n: view(d, b, part, n),
            )

    add("start", "start", "Start", "start", 1, lambda d: _start(d, b))
    if b.views:
        paged("vyer", "vyer", "Vyer", "vyer", 1, _paged(b.views, int(room // 26)), _vyer)
    for plan in b.views:
        label = plan.view.label
        if plan.placed is None:
            rows = _tree_rows(b, plan)
            parts = flow(rows, room - 30)
            for n, part in enumerate(parts):
                add(
                    "vy",
                    _more(plan.key, n),
                    label if not n else f"{label} ({n + 1})",
                    "vyer",
                    2 if not n else 0,
                    lambda d, plan=plan, part=part, n=n: _vy_tree(d, b, plan, part, n),
                )
            continue
        add("vy", plan.key, label, "vyer", 2, lambda d, plan=plan: _vy(d, b, plan, 0))
        for n, (_, _, _, key) in enumerate(plan.pieces, 1):
            add(
                "vy",
                key,
                f"{label}, del {n}",
                "vyer",
                0,
                lambda d, plan=plan, n=n: _vy(d, b, plan, n),
            )
    names = list(b.by_type)
    paged("typer", "typer", "Typer", "typer", 1, _paged(names, int(room // 20)), _typer)
    paged(
        "relationer",
        "relationer",
        "Relationstyper",
        "typer",
        2,
        flow(_rel_rows(b), room),
        _relationer,
    )
    for name in names:
        parts = flow(_typ_rows(b, name), room)
        for n, part in enumerate(parts):
            add(
                "typ",
                _more(_type_key(name), n),
                name if not n else f"{name} ({n + 1})",
                "typer",
                2 if not n else 0,
                lambda d, name=name, part=part, n=n: _typ(d, b, name, part, n),
            )
    for name in names:
        for node in b.by_type[name]:
            parts = flow(_nod_rows(b, node, text_wide), room)
            total = len(parts)
            for n, part in enumerate(parts):
                add(
                    "nod",
                    _more(f"nod/{node.id}", n),
                    node.name or node.id,
                    "typer",
                    0,
                    lambda d, node=node, part=part, n=n, of=total: _nod(d, b, node, part, n, of),
                )
    per = int((room - 2) // 11)
    columns = _index_columns(b, per)
    paged("index", "index", "A–Ö", "index", 1, _paged(columns, 2), _index)
    if b.by_tag:
        paged(
            "taggar",
            "taggar",
            "Taggar",
            "taggar",
            1,
            _paged(list(b.by_tag), int(room // 18)),
            _taggar,
        )
        for tag, nodes in b.by_tag.items():
            rows = [_node_row(b, n, n.type) for n in nodes]
            view = _listing(tag, _count(len(nodes), "nod", "noder"), ("Taggar", "taggar"))
            paged("tagg", f"tagg/{tag}", tag, "taggar", 0, flow(rows, room), view)
    if b.by_status:
        add("status", "status", "Status", "status", 1, lambda d: _status(d, b))
        for status, nodes in b.by_status.items():
            rows = [_node_row(b, n, n.type) for n in nodes]
            label = b.model.status_label(status)
            view = _listing(label, _count(len(nodes), "nod", "noder"), ("Status", "status"))
            paged("statuslista", f"status/{status}", label, "status", 2, flow(rows, room), view)
    return out


def _toc(pages: list[PageRef]) -> list[list]:
    out = []
    for n, ref in enumerate(pages):
        if ref.level:
            out.append([ref.level if out else 1, plain(ref.title), n + 1])
    return out


def build_pdf(
    model: Model,
    device: DeviceProfile,
    revision: int = 1,
    today: dt.date | None = None,
    name: str = "",
) -> tuple[bytes, Binder]:
    """The binder as PDF bytes, and what it carries: the source's hashes and the layout."""
    width, height = page_size(device)
    if width < NARROWEST:
        raise ValueError(f"Sidorna på {device.key} är för smala för pärmen")
    binder = Binder(name=name or model.title, revision=revision, built=today or dt.date.today())
    binder.device = device.key
    binder.rmink = version("rmink")
    binder.source = Source(
        name=model.source,
        sha256=model.sha256,
        nodes={n.id: content_hash(n) for n in model.nodes},
        links={k.id: content_hash(k) for k in model.links},
    )
    b = _book(model, binder)
    b.room = (width - 30.0 - 8 - 42.0, height - 24.0 - TOP - 14)
    b.views = [_plan_view(b, v) for v in sorted(model.views, key=lambda v: sort_key(v.label))]
    for plan in b.views:
        _note_seen(b, plan)
    plan = page_plan(b, width, height)
    binder.layout = Layout(pages=[ref for ref, _ in plan])
    doc = pymupdf.open()
    tabs = [Tab(label, kind, kind) for label, kind in TABS]
    d = Pages(doc, binder.layout, width, height, tabs, f"{binder.name} r{revision:02d}")
    binder.layout.nav = d.nav()
    for ref, draw in plan:
        d.start(ref)
        draw(d)
        d.end(LEGENDS.get(ref.kind, LEGENDS["typ"]))
    d.finish_links()
    doc.set_toc(_toc(binder.layout.pages))
    doc.set_metadata(
        {"title": plain(f"{binder.name} r{revision:02d}"), "producer": f"rmink {binder.rmink}"}
    )
    doc.embfile_add(EMBEDDED, binder.model_dump_json().encode())
    for view in b.views:
        if view.art is not None:
            view.art.close()
    return doc.tobytes(garbage=3, deflate=True), binder


def embedded(pdf: bytes) -> Binder:
    """The binder a PDF carries."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return Binder.model_validate_json(doc.embfile_get(EMBEDDED))
