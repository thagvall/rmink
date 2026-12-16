"""Which nodes and relations a view shows.

A snapshot view lists them. A filter view is a set of rules: types, relation
types and statuses turned off, nodes hidden one by one, tags to keep, values
of a field turned off, and whether nodes without a relation left are shown.
A rule rmink does not know is said in a note on the view's page.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from rmink.sigurd.model import Link, Model, Node, View


@dataclass
class Members:
    nodes: list[Node] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _off(node: Node, fields: dict) -> bool:
    for key, rule in fields.items():
        off = rule.get("off") if isinstance(rule, dict) else None
        if not off:
            continue
        value = node.props.get(key)
        values = value if isinstance(value, list) else [value]
        if values and all(v in off for v in values):
            return True
    return False


def members(model: Model, view: View) -> Members:
    """The nodes and relations of ``view``, in the model's order."""
    out = Members()
    if view.scope == "snapshot":
        ids, link_ids = set(view.node_ids), set(view.link_ids)
        out.nodes = [n for n in model.nodes if n.id in ids]
        shown = {n.id for n in out.nodes}
        out.links = [
            link
            for link in model.links
            if link.id in link_ids and link.source in shown and link.target in shown
        ]
        return out
    f = view.filters
    types_off = set(f.get("typesOff") or [])
    hidden = set(f.get("hiddenNodes") or [])
    statuses_off = {str(s) for s in f.get("statusesOff") or []}
    tags = f.get("tags") if isinstance(f.get("tags"), dict) else {}
    chosen = set(tags.get("selected") or [])
    every = tags.get("mode") == "and"
    fields = f.get("fields") if isinstance(f.get("fields"), dict) else {}
    if f.get("infoClassSel"):
        out.notes.append("Vyns urval på K/R/T är inte med: fler noder visas här än i Sigurd.")
    nodes = []
    for n in model.nodes:
        if n.type in types_off or n.id in hidden or (n.status or "none") in statuses_off:
            continue
        if chosen and not (chosen <= set(n.tags) if every else chosen & set(n.tags)):
            continue
        if _off(n, fields):
            continue
        nodes.append(n)
    shown = {n.id for n in nodes}
    rels_off = set(f.get("relTypesOff") or [])
    out.links = [
        link
        for link in model.links
        if link.type not in rels_off and link.source in shown and link.target in shown
    ]
    if f.get("hideOrphans"):
        tied = {end for link in out.links for end in (link.source, link.target)}
        nodes = [n for n in nodes if n.id in tied]
    out.nodes = nodes
    return out


@dataclass
class Branch:
    node: Node
    children: list[Branch] = field(default_factory=list)


def tree(model: Model, view: View, found: Members) -> tuple[list[Branch], int]:
    """A hierarchy view as branches along its chain of types: a node of the first
    type holds those of the second it has a relation with, and so on. Also returns
    how many nodes of the later types have no place under any."""
    h = view.hierarchy
    chain = [t for t in h.get("typeChain") or [] if isinstance(t, str)]
    if not chain:
        return [], 0
    rules = h.get("levelRules") or []
    by_type: dict[str, list[Node]] = {}
    for n in found.nodes:
        by_type.setdefault(n.type, []).append(n)
    near: dict[str, list[tuple[str, str]]] = {}  # node id: (the other end, relation type)
    for link in found.links:
        near.setdefault(link.source, []).append((link.target, link.type))
        near.setdefault(link.target, []).append((link.source, link.type))
    placed: set[str] = set()

    def grow(node: Node, level: int) -> Branch:
        branch = Branch(node)
        if level + 1 >= len(chain):
            return branch
        rule = rules[level] if level < len(rules) and isinstance(rules[level], dict) else {}
        allowed = set(rule.get("types") or [])
        below = {n.id: n for n in by_type.get(chain[level + 1], [])}
        seen: set[str] = set()
        for other, rel in near.get(node.id, []):
            if other in below and other not in seen and (not allowed or rel in allowed):
                seen.add(other)
                placed.add(other)
                branch.children.append(grow(below[other], level + 1))
        return branch

    top = [grow(n, 0) for n in by_type.get(chain[0], [])]
    if h.get("hideEmpty") and len(chain) > 1:
        top = [b for b in top if b.children]
    loose = sum(n.id not in placed for t in chain[1:] for n in by_type.get(t, []))
    return top, loose
