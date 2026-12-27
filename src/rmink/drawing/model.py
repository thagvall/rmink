"""The interpreted drawing: what a hand sketch *means*, as data.

A :class:`Drawing` is built by whoever interprets the sketch (Claude through the
MCP server, in practice) from the stroke groups :mod:`rmink.drawing.fit` finds,
and rendered to clean ink by :mod:`rmink.drawing.render`. It is saved between
revisions so the next round of markings can be matched to element ids.

Coordinates are device pixels on the sketch page (origin top-left), so a clean
revision lines up with the sketch it came from and with markings drawn on top
of it. Real-world sizes live in :class:`Dimension` values, angles in
:class:`AngleDimension`.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Point = tuple[float, float]
LineType = Literal["solid", "dashed", "dotted", "dashdot"]


class Category(BaseModel):
    """How one kind of element is drawn. ``color`` is a palette name (see
    :mod:`rmink.devices`); greyscale tablets use ``mono_color`` and tell
    categories apart by ``line_type`` and ``width`` instead."""

    name: str
    label: str = ""  # shown in the legend; defaults to the name
    color: str = "black"
    mono_color: Literal["black", "gray"] = "black"
    line_type: LineType = "solid"
    mono_line_type: LineType | None = None  # defaults to line_type
    width: float = 2.0  # device px


DEFAULT_CATEGORIES: list[Category] = [
    Category(name="default", label="Linje"),
    Category(name="structure", label="Bärande", width=4.0),
    Category(name="hidden", label="Dold", mono_color="gray", line_type="dashed"),
    Category(name="center", label="Centrumlinje", mono_color="gray", line_type="dashdot"),
    Category(name="electrical", label="El", color="red", mono_line_type="dotted"),
    Category(name="plumbing", label="VVS", color="blue", mono_line_type="dashed"),
    Category(name="change", label="Ändring", color="green", width=3.0),
    Category(name="dimension", label="Mått", color="gray", mono_color="gray", width=1.5),
    Category(name="comment", label="Kommentar", color="magenta", width=2.5),
    Category(name="text", label="Text", width=1.8),
]


class Element(BaseModel):
    id: str
    kind: Literal["line", "polyline", "rect", "circle", "arc", "text"]
    # line: 2 points; polyline: n points; rect: two opposite corners;
    # text: the baseline start. Circles and arcs use center/radius/angles.
    points: list[Point] = Field(default_factory=list)
    closed: bool = False
    center: Point | None = None
    radius: float | None = None
    start_angle: float = 0.0  # degrees, clockwise from +x as on screen
    end_angle: float = 360.0
    text: str | None = None
    size: float = 28.0  # text cap height, device px
    category: str = "default"
    line_type: LineType | None = None  # overrides the category
    note: str = ""
    source_groups: list[int] = Field(default_factory=list)


class Dimension(BaseModel):
    """A measured distance between two points, labelled as written in the
    sketch ("2400", "45°"). ``value`` is the number in ``unit`` when known."""

    id: str
    start: Point
    end: Point
    text: str
    value: float | None = None
    unit: str = "mm"
    offset: float = 40.0  # distance of the dimension line from the measured points, px
    category: str = "dimension"
    source_groups: list[int] = Field(default_factory=list)


class AngleDimension(BaseModel):
    """An angle at ``vertex`` between the legs towards ``start`` and ``end``,
    drawn as an arc with arrows. ``text`` is shown as written ("45°"); left
    empty, the drawn angle is written, e.g. "38,7°". ``value`` is the number
    of degrees when known (from the sketch or rmink.calc)."""

    id: str
    vertex: Point
    start: Point
    end: Point
    text: str = ""
    value: float | None = None
    radius: float = 60.0  # px
    category: str = "dimension"
    source_groups: list[int] = Field(default_factory=list)

    def measured(self) -> float | None:
        """The drawn angle in degrees (0–180), or None for a zero-length leg."""
        ax, ay = self.start[0] - self.vertex[0], self.start[1] - self.vertex[1]
        bx, by = self.end[0] - self.vertex[0], self.end[1] - self.vertex[1]
        if math.hypot(ax, ay) < 1e-6 or math.hypot(bx, by) < 1e-6:
            return None
        return abs(math.degrees(math.atan2(ax * by - ay * bx, ax * bx + ay * by)))


class Symbol(BaseModel):
    id: str
    kind: str  # see rmink.drawing.symbols.SYMBOLS
    at: Point
    size: float = 40.0
    rotation: float = 0.0  # degrees
    label: str = ""
    category: str = "default"
    source_groups: list[int] = Field(default_factory=list)


class Annotation(BaseModel):
    """A remark on the drawing: a ring, arrow or cross the user drew to point
    at elements, with the note written next to it."""

    id: str
    kind: Literal["circle", "arrow", "cross", "highlight", "note"]
    targets: list[str] = Field(default_factory=list)  # element/dimension/symbol ids
    at: Point | None = None  # where to draw the marker; defaults to the targets
    text: str = ""
    status: Literal["open", "accepted", "rejected"] = "open"
    revision: int = 1  # revision the remark was made on
    source_groups: list[int] = Field(default_factory=list)


class OptionLayer(BaseModel):
    """One layer of an alternative, top down or outside in."""

    text: str  # as written on a drawing: "Cellplast EPS 100, 300 (2×150)"
    thickness_mm: float = 0.0
    material: str = ""  # id in the knowledge base, for the hatch


class Option(BaseModel):
    """One alternative: what it is built of and how it compares."""

    key: str  # "A", "B" …
    title: str
    variant: str = ""  # variant id in the knowledge base, when it is one
    layers: list[OptionLayer] = Field(default_factory=list)
    facts: list[str] = Field(default_factory=list)  # "U ≈ 0,12 W/m²K", "Kostnad: låg"
    pros: list[str] = Field(default_factory=list)
    cons: list[str] = Field(default_factory=list)


class Alternatives(BaseModel):
    """A choice between solutions, drawn on its own page after the drawing.
    The user picks one by writing its key on the SVAR line of the remark that
    asks; ``chosen`` then holds it and the page is left out."""

    id: str
    question: str  # "Bottenplatta: tjocklek och isolering"
    targets: list[str] = Field(default_factory=list)  # element ids it is about
    options: list[Option] = Field(default_factory=list)
    note: str = ""  # e.g. "Tjocklek och armering bestäms av konstruktör."
    chosen: str = ""


class LegendEntry(BaseModel):
    """One legend row: a symbol kind, or ``category:<name>`` for a line style."""

    key: str
    meaning: str


class SketchRef(BaseModel):
    """Where the drawing came from, to find new strokes in the next round."""

    document: str = ""  # cloud path or local file
    page: int = 1
    device: str = "rm2"
    # CRDT ids (author, counter) rmink wrote on the clean page it sent; any
    # other stroke on that page was added by the user afterwards.
    written_ids: list[tuple[int, int]] = Field(default_factory=list)
    # Page number (1-based) of the remarks page when the open remarks did not
    # fit under the drawing, else 0. Its strokes are read as if the page lay
    # below the drawing, with ids moved up by REMARKS_IDS.
    remarks_page: int = 0
    # Cloud path the revision was sent as ("/rmink/Altan/Altan r03"): the
    # notebook the next round reads. Set by rmink after the upload.
    sent_as: str = ""


class Build(BaseModel):
    """What a plan does not say but a 3D model needs, in mm. None means that
    nobody has said: :mod:`rmink.drawing.solid` then takes a common size and
    lists it as assumed. Answers from the tablet are kept here between revisions."""

    wall_height: float | None = Field(None, gt=0)
    wall_thickness: float | None = Field(None, gt=0)
    partition_thickness: float | None = Field(None, gt=0)
    door_height: float | None = Field(None, gt=0)
    window_sill: float | None = Field(None, ge=0)
    window_height: float | None = Field(None, gt=0)
    # What the lines of the outer walls and their dimensions go to.
    measured: Literal["outside", "middle", "inside"] | None = None
    heights: dict[str, float] = Field(default_factory=dict)  # element id -> height
    # What things are made of, as the drawing says: element or symbol id -> "Trä", "Glas"
    materials: dict[str, str] = Field(default_factory=dict)


class Drawing(BaseModel):
    name: str
    # The area it is filed under on the tablet, rmink/<area>/<name>/: "Bygg"
    # for new drawings; empty for drawings made before, in rmink/<name>/.
    area: str = ""
    revision: int = 1
    phase: str = ""  # e.g. "Förslag", "Granskning", "Beslut"
    date: str = ""
    categories: list[Category] = Field(default_factory=lambda: list(DEFAULT_CATEGORIES))
    elements: list[Element] = Field(default_factory=list)
    dimensions: list[Dimension] = Field(default_factory=list)
    angles: list[AngleDimension] = Field(default_factory=list)
    symbols: list[Symbol] = Field(default_factory=list)
    annotations: list[Annotation] = Field(default_factory=list)
    legend: list[LegendEntry] = Field(default_factory=list)
    alternatives: list[Alternatives] = Field(default_factory=list)
    log: list[str] = Field(default_factory=list)  # one line per change, newest last
    # The unit after each dimension ("4800 mm"); the title block always says
    # which unit the dimensions are in.
    show_units: bool = True
    build: Build = Field(default_factory=Build)
    sketch: SketchRef = Field(default_factory=SketchRef)

    @model_validator(mode="after")
    def _black_remarks(self) -> Drawing:
        """Remarks were gray on greyscale tablets, too faint to read on an
        rm2. Saved drawings carry their categories, so older ones turn black here."""
        for c in self.categories:
            if c.name == "comment":
                c.mono_color = "black"
        return self

    def category(self, name: str) -> Category:
        for c in self.categories:
            if c.name == name:
                return c
        for c in DEFAULT_CATEGORIES:
            if c.name == name:
                return c
        return DEFAULT_CATEGORIES[0]

    def find(self, item_id: str) -> Element | Dimension | AngleDimension | Symbol | None:
        for item in (*self.elements, *self.dimensions, *self.angles, *self.symbols):
            if item.id == item_id:
                return item
        return None
