"""A Sigurd model as rmink reads it, and the binder made from it.

The model is the file's content with names in place of the indices and short
keys of Sigurd's compact form. The binder is what the PDF carries besides its
pages: where the model came from, a hash of every node and relation as they
were when it was built, and the layout: the pages, and on each the places that
lead on and the nodes it shows.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel

from rmink.forms.model import Rect
from rmink.forms.model import Zone as FormZone

FORMAT = "rmink/sigurd"
EMBEDDED = "rmink.sigurd.json"
AREA = "Sigurd"

STATUSES = ("red", "yellow", "green", "planned")  # Sigurd's 1 to 4
STATUS_LABELS = {
    "none": "Ingen status",
    "green": "Grön",
    "yellow": "Gul",
    "red": "Röd",
    "planned": "Planerad",
}


class Option(BaseModel):
    value: Any
    label: str = ""


class FieldDef(BaseModel):
    key: str
    label: str = ""
    kind: str = "text"
    scope: str = "node"
    types: list[str] = []  # the types it belongs to; none means all
    values: list[Option] = []

    def text(self, value: Any) -> str:
        """A value as it reads: an option by its label, a list with commas."""
        if isinstance(value, list):
            return ", ".join(self.text(v) for v in value)
        for option in self.values:
            if option.value == value:
                return option.label or str(value)
        return "" if value is None else str(value)


class Node(BaseModel):
    id: str
    type: str = ""
    name: str = ""
    description: str = ""
    comment: str = ""
    status: str = ""  # one of STATUSES, or none
    tags: list[str] = []
    ic: dict[str, int] = {}  # k, r, t: 1 to 3
    props: dict[str, Any] = {}
    x: float | None = None
    y: float | None = None


class Link(BaseModel):
    id: str
    source: str
    target: str
    type: str = ""  # a relation may have no type
    label: str = ""
    description: str = ""
    status: str = ""
    tags: list[str] = []
    props: dict[str, Any] = {}


class View(BaseModel):
    id: str
    label: str = ""
    scope: str = "filter"  # filter: chosen by rules; snapshot: a list of ids
    layout: str = "standard"
    node_ids: list[str] = []
    link_ids: list[str] = []
    positions: dict[str, tuple[float, float]] = {}
    filters: dict[str, Any] = {}
    hierarchy: dict[str, Any] = {}


class Model(BaseModel):
    title: str = ""
    source: str = ""  # the file's name
    sha256: str = ""
    types: list[str] = []
    rel_types: list[str] = []
    dashed: list[str] = []  # relation types drawn dashed
    undirected: list[str] = []
    status_labels: dict[str, str] = {}
    fields: list[FieldDef] = []
    tag_info: dict[str, str] = {}
    nodes: list[Node] = []
    links: list[Link] = []
    views: list[View] = []
    notes: list[str] = []  # what in the file was left out, in words

    def status_label(self, status: str) -> str:
        key = status or "none"
        return self.status_labels.get(key) or STATUS_LABELS[key]

    def field(self, key: str, scope: str = "node") -> FieldDef:
        for f in self.fields:
            if f.key == key and f.scope == scope:
                return f
        return FieldDef(key=key, label=key, scope=scope)


def content_hash(item: Node | Link) -> str:
    """What a node or relation says, as a short hash; where it stands is not part of it."""
    data = item.model_dump(exclude={"x", "y"})
    data["tags"] = sorted(data["tags"])
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


# --- the binder -----------------------------------------------------------------


class PageRef(BaseModel):
    kind: str
    key: str  # "nod/<id>", "vy/<id>", "typ/<name>": what links lead to
    title: str
    tab: str = ""  # the tab the page belongs under
    level: int = 0  # in the outline: 1 a part, 2 a page in it, 0 not listed


class Shown(BaseModel):
    """A node or relation printed on a page, and where."""

    kind: Literal["node", "link"] = "node"
    id: str
    rect: Rect


class Ref(BaseModel):
    """What in the model a zone is about."""

    kind: Literal["node", "link", "new_node", "new_link", "view"]
    id: str = ""
    field: str = ""
    view: str = ""


class Zone(FormZone):
    ref: Ref


class Layout(BaseModel):
    """Set by :func:`rmink.sigurd.build.build_pdf`."""

    pages: list[PageRef] = []
    nav: list[Rect] = []  # the bar along the top and the tabs: ink there is a tap
    links: dict[str, list[Rect]] = {}  # by page key: the places on a page that lead on
    shown: dict[str, list[Shown]] = {}  # by page key
    zones: dict[str, list[Zone]] = {}  # by page key


class Source(BaseModel):
    name: str = ""
    sha256: str = ""
    nodes: dict[str, str] = {}  # id: content hash
    links: dict[str, str] = {}


class Binder(BaseModel):
    format: str = FORMAT
    version: int = 1
    rmink: str = ""
    name: str
    revision: int = 1
    built: dt.date | None = None
    device: str = "rm2"
    source: Source = Source()
    layout: Layout = Layout()
