"""Read a Sigurd file (JSON, version 8) into a :class:`Model`.

Sigurd writes a compact form: types and relation types as lists, and each node
and relation with short keys and an index into those lists. Files made outside
Sigurd often use the long form with the names written out. Both are read.

In the compact form a node's ``t`` is its type's index, a relation's ``t`` its
target. A relation's ``r`` indexes ``rels``, not ``relationTypes``: the two
lists hold the same names in different orders.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from rmink.sigurd.model import STATUSES, FieldDef, Link, Model, Node, Option, View


class SigurdError(ValueError):
    """Something the user can act on; the message is in Swedish."""


def _status(value: Any) -> str:
    if isinstance(value, int) and 1 <= value <= len(STATUSES):
        return STATUSES[value - 1]
    return value if value in STATUSES else ""


def _named(names: list[str], index: Any) -> str:
    if isinstance(index, str):
        return index
    if isinstance(index, int) and 0 <= index < len(names):
        return names[index]
    return ""


def _strings(value: Any) -> list[str]:
    return [str(v) for v in value] if isinstance(value, list) else []


def _node(raw: dict, types: list[str]) -> Node:
    return Node(
        id=str(raw["id"]),
        type=_named(types, raw.get("type", raw.get("t"))),
        name=str(raw.get("name", raw.get("n", "")) or ""),
        description=str(raw.get("description", raw.get("d", "")) or ""),
        comment=str(raw.get("comment", raw.get("c", "")) or ""),
        status=_status(raw.get("status", raw.get("s"))),
        tags=_strings(raw.get("tags", raw.get("tg"))),
        ic={k: v for k, v in (raw.get("ic") or {}).items() if isinstance(v, int)},
        props=dict(raw.get("props", raw.get("p")) or {}),
        x=raw.get("x") if isinstance(raw.get("x"), int | float) else None,
        y=raw.get("y") if isinstance(raw.get("y"), int | float) else None,
    )


def _link(raw: dict, rels: list[str], n: int) -> Link:
    long = "source" in raw
    return Link(
        id=str(raw.get("id") or f"l{n:04d}"),
        source=str(raw["source"] if long else raw["s"]),
        target=str(raw["target"] if long else raw["t"]),
        type=_named(rels, raw.get("type") if long else raw.get("r")),
        label=str(raw.get("label", raw.get("l", "")) or ""),
        description=str(raw.get("description", raw.get("d", "")) or ""),
        status=_status(raw.get("status") if long else raw.get("st")),
        tags=_strings(raw.get("tags", raw.get("tg"))),
        props=dict(raw.get("props", raw.get("p")) or {}),
    )


def _field(raw: dict) -> FieldDef:
    values = [
        Option(value=v.get("value"), label=str(v.get("label") or ""))
        if isinstance(v, dict)
        else Option(value=v)
        for v in raw.get("values") or []
    ]
    return FieldDef(
        key=str(raw["key"]),
        label=str(raw.get("label") or raw["key"]),
        kind=str(raw.get("kind") or "text"),
        scope=str(raw.get("scope") or "node"),
        types=_strings(raw.get("types")),
        values=values,
    )


def _view(id: str, raw: dict) -> View:
    positions = {
        str(k): (float(p["x"]), float(p["y"]))
        for k, p in (raw.get("positions") or {}).items()
        if isinstance(p, dict) and "x" in p and "y" in p
    }
    return View(
        id=id,
        label=str(raw.get("label") or id),
        scope=str(raw.get("scope") or "filter"),
        layout=str(raw.get("layout") or "standard"),
        node_ids=_strings(raw.get("nodeIds")),
        link_ids=_strings(raw.get("linkIds")),
        positions=positions,
        filters=dict(raw.get("filters") or {}),
        hierarchy=dict(raw.get("hierarchy") or {}),
    )


def parse(raw: Any, source: str = "", sha256: str = "") -> Model:
    """The model in a file's parsed JSON."""
    if not isinstance(raw, dict) or not isinstance(raw.get("nodes"), list):
        raise SigurdError("Filen är ingen Sigurd-modell: den saknar listan nodes.")
    types = _strings(raw.get("types"))
    rels = _strings(raw.get("rels"))
    try:
        nodes = [_node(n, types) for n in raw["nodes"]]
        links = [_link(link, rels, n) for n, link in enumerate(raw.get("links") or [], 1)]
        fields = [_field(f) for f in raw.get("fields") or []]
    except (KeyError, TypeError, AttributeError) as e:
        raise SigurdError(f"Filen går inte att läsa som Sigurd-modell: {e!r} saknas.") from e
    if not nodes:
        raise SigurdError("Modellen har inga noder.")
    model = Model(title=str(raw.get("title") or Path(source).stem or "Modell"))
    model.source, model.sha256 = source, sha256
    ids = {n.id for n in nodes}
    if len(ids) < len(nodes):
        raise SigurdError("Två noder i filen har samma id.")
    kept = [link for link in links if link.source in ids and link.target in ids]
    if len(kept) < len(links):
        model.notes.append(
            f"{len(links) - len(kept)} relationer pekar på noder som inte finns och är inte med."
        )
    # the types in the file's order, then any a node has that the file does not list
    model.types = list(dict.fromkeys([*types, *(n.type for n in nodes if n.type)]))
    listed = [*rels, *_strings(raw.get("relationTypes"))]
    model.rel_types = list(dict.fromkeys([*listed, *(link.type for link in kept if link.type)]))
    styles = raw.get("relationStyles") or {}
    model.dashed = [k for k, v in styles.items() if isinstance(v, dict) and v.get("dashed")]
    model.undirected = [
        k for k, v in styles.items() if isinstance(v, dict) and v.get("directed") is False
    ]
    model.status_labels = {str(k): str(v) for k, v in (raw.get("statusLabels") or {}).items() if v}
    model.fields = fields
    model.tag_info = {
        str(k): str(v.get("description") or "")
        for k, v in (raw.get("tagInfo") or {}).items()
        if isinstance(v, dict)
    }
    model.nodes, model.links = nodes, kept
    views = raw.get("viewpoints") or {}
    model.views = [_view(str(k), v) for k, v in views.items() if isinstance(v, dict)]
    return model


def load(path: Path | str) -> Model:
    """The model in the file ``path``."""
    path = Path(path).expanduser()
    try:
        data = path.read_bytes()
    except OSError as e:
        raise SigurdError(f'Filen "{path}" går inte att läsa.') from e
    try:
        raw = json.loads(data)
    except ValueError as e:
        raise SigurdError(f'"{path.name}" är inte JSON: spara modellen från Sigurd med ⌘S.') from e
    return parse(raw, path.name, hashlib.sha256(data).hexdigest())
