"""Where the nodes of a view stand, in points on a canvas of its own.

A view laid out by hand in Sigurd keeps its positions: they are scaled so that
Sigurd's grid of nodes becomes rmink's grid of boxes, and the picture keeps its
shape. Sigurd lays out the other views when it shows them and saves nothing, so
rmink lays those out itself: relations point down the page, layer by layer, at
most four boxes across, so that such a view is one page wide and as many long
as it takes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from rmink.pages import sort_key
from rmink.sigurd.model import Link, Node, View

BOX = (78.0, 22.0)  # pt, a node
GAP = (8.0, 6.0)
PITCH = (BOX[0] + GAP[0], BOX[1] + GAP[1])
UNITS = (146.0, 70.0)  # Sigurd's canvas units from one node to the next in its grid
ACROSS = 4  # boxes across a page in a layout rmink makes
LAYER_GAP = 16.0  # pt more between two layers than between two rows of one


@dataclass
class Placed:
    width: float = 0.0
    height: float = 0.0
    rects: dict[str, tuple[float, float, float, float]] = field(default_factory=dict)
    made: bool = False  # laid out by rmink, not in Sigurd


def _clear(raw: list[tuple[float, float]], k: float) -> bool:
    """No two boxes on each other when Sigurd's positions are scaled by ``k`` of the grid."""
    kx, ky = k * PITCH[0] / UNITS[0], k * PITCH[1] / UNITS[1]
    need = (BOX[0] + 3, BOX[1] + 3)
    pts = sorted((x * kx, y * ky) for x, y in raw)
    for i, (x, y) in enumerate(pts):
        for ox, oy in pts[i + 1 :]:
            if ox - x >= need[0]:
                break
            if abs(oy - y) < need[1]:
                return False
    return True


def _scale(raw: list[tuple[float, float]]) -> float:
    """The smallest scale, as a part of Sigurd's grid, that keeps the boxes apart: a
    view drawn on the grid keeps it, one with its nodes spread out is drawn closer."""
    low, high = 0.1, 1.0
    while high < 2.0 and not _clear(raw, high):
        high += 0.25
    if _clear(raw, low):
        return low
    for _ in range(12):
        mid = (low + high) / 2
        low, high = (low, mid) if _clear(raw, mid) else (mid, high)
    return high


def _close(values: set[float], most: float) -> dict[float, float]:
    """Each position moved so that no step to the next is longer than ``most``: empty
    stretches of a view are taken out, and what is left keeps its order."""
    out: dict[float, float] = {}
    at = last = None
    for v in sorted(values):
        at = v if at is None else at + min(v - last, most)
        out[v] = at
        last = v
    return out


def _grid(nodes: list[Node], top: float) -> dict[str, tuple[float, float]]:
    """Nodes without a place of their own: rows of four, by type and name."""
    order = sorted(nodes, key=lambda n: (sort_key(n.type), sort_key(n.name)))
    return {
        n.id: ((i % ACROSS) * PITCH[0], top + (i // ACROSS) * PITCH[1]) for i, n in enumerate(order)
    }


def _finish(at: dict[str, tuple[float, float]], made: bool) -> Placed:
    if not at:
        return Placed(made=made)
    x0 = min(x for x, _ in at.values())
    y0 = min(y for _, y in at.values())
    rects = {id: (x - x0, y - y0, x - x0 + BOX[0], y - y0 + BOX[1]) for id, (x, y) in at.items()}
    return Placed(
        width=max(r[2] for r in rects.values()),
        height=max(r[3] for r in rects.values()),
        rects=rects,
        made=made,
    )


def _saved(view: View, nodes: list[Node]) -> Placed:
    raw: dict[str, tuple[float, float]] = {}
    for n in nodes:
        if n.id in view.positions:
            raw[n.id] = view.positions[n.id]
        elif n.x is not None and n.y is not None:
            raw[n.id] = (n.x, n.y)
    if not raw:
        return Placed()
    k = _scale(list(raw.values()))
    kx, ky = k * PITCH[0] / UNITS[0], k * PITCH[1] / UNITS[1]
    xs = _close({x * kx for x, _ in raw.values()}, PITCH[0])
    ys = _close({y * ky for _, y in raw.values()}, PITCH[1])
    at = {id: (xs[x * kx], ys[y * ky]) for id, (x, y) in raw.items()}
    rest = [n for n in nodes if n.id not in at]
    if rest:
        left = min(x for x, _ in at.values())
        below = max(y for _, y in at.values()) + PITCH[1] + LAYER_GAP
        at.update({id: (left + x, y) for id, (x, y) in _grid(rest, below).items()})
    return _finish(at, made=False)


def _layers(ids: list[str], links: list[Link]) -> list[list[str]]:
    """The nodes that have relations, in layers: a relation points from a layer to a
    later one, except those that close a circle."""
    out_of: dict[str, list[str]] = {i: [] for i in ids}
    for link in links:
        if link.source != link.target:
            out_of[link.source].append(link.target)
    # depth first, to find the relations that point back along the path walked
    state: dict[str, int] = {}
    forward: dict[str, list[str]] = {i: [] for i in ids}
    for root in ids:
        if root in state:
            continue
        state[root] = 1
        stack = [(root, iter(out_of[root]))]
        while stack:
            node, rest = stack[-1]
            for nxt in rest:
                if state.get(nxt) == 1:
                    continue  # closes a circle
                forward[node].append(nxt)
                if nxt not in state:
                    state[nxt] = 1
                    stack.append((nxt, iter(out_of[nxt])))
                    break
            else:
                state[node] = 2
                stack.pop()
    incoming = {i: 0 for i in ids}
    for node in ids:
        for nxt in forward[node]:
            incoming[nxt] += 1
    layer = {i: 0 for i in ids}
    ready = [i for i in ids if not incoming[i]]
    while ready:
        node = ready.pop()
        for nxt in forward[node]:
            layer[nxt] = max(layer[nxt], layer[node] + 1)
            incoming[nxt] -= 1
            if not incoming[nxt]:
                ready.append(nxt)
    layers: list[list[str]] = [[] for _ in range(max(layer.values()) + 1)]
    for i in ids:
        layers[layer[i]].append(i)
    # twice down and up: each node goes under the middle of those it is tied to
    near: dict[str, list[str]] = {i: [] for i in ids}
    for node in ids:
        for nxt in forward[node]:
            near[node].append(nxt)
            near[nxt].append(node)
    for _ in range(2):
        for sweep in (layers[1:], reversed(layers[:-1])):
            spot = {i: n for row in layers for n, i in enumerate(row)}
            for row in sweep:

                def middle(i: str, spot=spot, here=layer[row[0]] if row else 0) -> float:
                    tied = [spot[o] for o in near[i] if layer[o] != here]
                    return sum(tied) / len(tied) if tied else spot[i]

                row.sort(key=middle)
                spot.update({i: n for n, i in enumerate(row)})
    return layers


def _made(nodes: list[Node], links: list[Link]) -> Placed:
    tied = {
        end for link in links if link.source != link.target for end in (link.source, link.target)
    }
    at: dict[str, tuple[float, float]] = {}
    y = 0.0
    ids = [n.id for n in nodes if n.id in tied]
    if ids:
        for row in _layers(ids, links):
            for start in range(0, len(row), ACROSS):
                part = row[start : start + ACROSS]
                left = (ACROSS - len(part)) * PITCH[0] / 2
                for n, id in enumerate(part):
                    at[id] = (left + n * PITCH[0], y)
                y += PITCH[1]
            y += LAYER_GAP
    at.update(_grid([n for n in nodes if n.id not in tied], y))
    return _finish(at, made=True)


def place(view: View, nodes: list[Node], links: list[Link]) -> Placed:
    """The boxes of ``view``'s nodes on a canvas that starts at (0, 0)."""
    if view.layout == "standard":
        saved = _saved(view, nodes)
        if saved.rects:
            return saved
    return _made(nodes, links)


def tiles(width: float, height: float, room: tuple[float, float]) -> list[tuple[int, int, tuple]]:
    """The canvas cut into pieces that fit ``room``: (column, row, rect). Pieces
    overlap by a box, so every node is whole on one of them."""
    out = []
    step = (room[0] - PITCH[0], room[1] - PITCH[1])
    cols = 1 if width <= room[0] else 1 + -(-(width - room[0]) // step[0])
    rows = 1 if height <= room[1] else 1 + -(-(height - room[1]) // step[1])
    for row in range(int(rows)):
        for col in range(int(cols)):
            x, y = col * step[0], row * step[1]
            out.append((col, row, (x, y, x + room[0], y + room[1])))
    return out
