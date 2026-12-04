"""A form: sections of building blocks, the places to mark, and the values read.

The author gives sections, blocks and their rows. Laying the form out
(:func:`rmink.forms.build.build_pdf`) sets each block's page, box and zones:
the boxes, axes, lanes and dots that ink is read against. The whole form, zones
and values included, travels in the notebook's PDF, so reading a notebook needs
nothing but the notebook.

Values are kept flat, by id:

- ``block:row`` for a card row, a share of the points or a place in the matrix
- ``block:row:column`` for a cell in a grid
- ``block:row:nu`` and ``block:row:mal`` for where things stand today and
  where they should be, on a scale or a radar axis
- ``block:row`` as ``[start, end]`` on a time line
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from rmink.forms.scale import Scale

FORMAT = "rmink/form"
EMBEDDED = "rmink.form.json"
AREA = "Konsult"
NOW, GOAL = "nu", "mal"  # today (a cross) and where to be (a ring)

Rect = tuple[float, float, float, float]
Point = tuple[float, float]
Kind = Literal[
    "card", "grid", "slider", "alloc", "matrix", "radar", "timeline", "stairs", "text"
]


class Box(BaseModel):
    text: str
    rect: Rect


class Zone(BaseModel):
    """A place ink is read against, in PDF points on the block's page."""

    id: str  # the id of the value it gives
    what: str = ""  # in words, for the report
    kind: Literal["choice", "write", "axis", "lane", "anchor", "steps"]
    rect: Rect | None = None
    boxes: list[Box] = []
    multi: bool = False
    a: Point | None = None  # an axis runs from a to b; an anchor is at a
    b: Point | None = None
    scale: Scale | None = None


class Reference(BaseModel):
    """A printed mark on a scale to compare with, such as the median of a branch."""

    label: str
    value: float


class Row(BaseModel):
    id: str
    label: str = ""
    kind: Literal["write", "choice"] = "write"  # in a card
    options: list[str] = []
    multi: bool = False
    lines: int = 1
    scale: Scale | None = None  # a slider row with a scale of its own
    references: list[Reference] = []
    note: str = ""  # small print under the label, such as a source
    name_from: str = ""  # the id of a written value shown after the label once read


class Column(BaseModel):
    id: str
    label: str = ""
    options: list[str] = []  # boxes to cross; none makes it a cell to write in
    width: float = 0.0  # pt of a cell to write in


class Block(BaseModel):
    id: str
    kind: Kind
    title: str = ""
    help: str = ""
    text: str = ""
    rows: list[Row] = []
    columns: list[Column] = []
    scale: Scale | None = None
    dual: bool = False  # a cross for today and a ring for where to be
    x: str = ""  # the matrix's axes
    y: str = ""
    corners: list[str] = []  # top left, top right, bottom left, bottom right
    total: int = 100  # points to share
    total_label: str = "Summa"  # beside the sums of a summed grid
    sums: bool = False  # a grid whose boxes are amounts, added up per column once read
    steps: list[str] = []  # what each step of the stairs stands for, lowest first
    sorted: bool = False  # a grid that lists its rows under the box each has, once read
    heat: bool = False  # a grid whose cells are shaded by the box crossed, darker to the right
    example: bool = False  # filled in to look at: nothing on it is read, and it has no free rows
    grows: str = ""  # its rows are the things named under this id ("init"), and the next free ones
    pool: list[Row] = []  # every row a growing block can come to show
    # Set by the layout.
    page: int = -1
    rect: Rect | None = None
    zones: list[Zone] = []
    geometry: dict[str, Any] = {}


class Section(BaseModel):
    id: str
    title: str
    text: str = ""
    blocks: list[Block] = []
    page: int = -1


class Form(BaseModel):
    format: str = FORMAT
    version: int = 1
    rmink: str = ""
    name: str
    title: str = ""
    intro: str = ""
    client: str = ""  # a form with a client never goes through the cloud
    source: dict[str, str] = {}  # where its questions came from and its answers go
    sections: list[Section] = []
    values: dict[str, Any] = Field(default_factory=dict)
    revision: int = 1
    date: str = ""
    device: str = "rm2"
    log: list[str] = []

    def blocks(self) -> list[Block]:
        return [b for s in self.sections for b in s.blocks]

    def block(self, block_id: str) -> Block | None:
        return next((b for b in self.blocks() if b.id == block_id), None)

    def zones(self) -> list[Zone]:
        return [z for b in self.blocks() for z in b.zones]

    def labels(self) -> dict[str, str]:
        """What each value is, in words, by id."""
        return {z.id: z.what for z in self.zones()}
