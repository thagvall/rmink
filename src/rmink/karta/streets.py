"""Streets to walk along, from the same tiles the map pages are drawn from.

Answers what a pen can ask on a map: how far the way I drew is, and which ways
lead from here to there. Coordinates are metres east and south of a corner.
"""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from itertools import permutations

import numpy as np

from rmink.karta.tiles import EARTH, KartaError, Tiles, lonlat

ON_FOOT = ("path", "minor_road", "medium_road", "major_road")
ZOOM = 15  # the tiles the streets are read from
CELL = 60.0  # metres: lines are only compared with those in the same square
NEAR = 60.0  # metres an address may be from what it is said to be near
CORNER = 0.7  # a house is on a street this much nearer than the next one
EVERY = 8  # places in a round: up to so many, every order is tried
LOOSE = 3.0  # metres a line's end may be from the street it belongs to


def _nearest(p, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The distance from ``p`` to each line a-b, and how far along it the nearest point is."""
    d = b - a
    long = np.maximum((d * d).sum(1), 1e-9)
    t = np.clip(((np.asarray(p) - a) * d).sum(1) / long, 0, 1)
    off = a + d * t[:, None] - p
    return np.hypot(off[:, 0], off[:, 1]), t


class Streets:
    def __init__(self, tiles: Tiles, area):
        self.tiles, self.area = tiles, area
        x0, y0, x1, y1 = area
        self.ox, self.oy = x0, y0
        self.k = EARTH * math.cos(math.radians(lonlat(x0, (y0 + y1) / 2)[1]))
        lines, n = [], 1 << ZOOM
        for tx in range(int(x0 * n), int(x1 * n) + 1):
            for ty in range(int(y0 * n), int(y1 * n) + 1):
                extent, items = tiles.layers(ZOOM, tx, ty).get("roads", (4096, []))
                for kind, props, paths in items:
                    if kind != 2 or props.get("kind") not in ON_FOOT:
                        continue
                    raised = bool(props.get("is_bridge") or props.get("is_tunnel"))
                    for path in paths:
                        pts = [self.metres((tx + a / extent) / n, (ty + b / extent) / n)
                               for a, b in path]  # fmt: skip
                        lines.append((pts, props.get("name"), raised))
        self._houses: list | None = None
        self.placed: dict[int, list] = defaultdict(list)  # points put on a stretch by snap
        self._net(lines)

    def metres(self, wx: float, wy: float) -> tuple[float, float]:
        return (wx - self.ox) * self.k, (wy - self.oy) * self.k

    def world(self, x: float, y: float) -> tuple[float, float]:
        return self.ox + x / self.k, self.oy + y / self.k

    # --- the net ------------------------------------------------------------------------

    def _net(self, lines) -> None:
        a, b, names, raised = [], [], [], []
        for pts, name, up in lines:
            for p, q in zip(pts, pts[1:], strict=False):
                if math.dist(p, q) > 0.05:
                    a.append(p)
                    b.append(q)
                    names.append(name)
                    raised.append(up)
        if not a:
            raise KartaError("Det finns inga gator på den delen av kartan.")
        a, b = np.array(a), np.array(b)
        cells = defaultdict(list)
        for i, (p, q) in enumerate(zip(a, b, strict=True)):
            lo, hi = np.minimum(p, q) - LOOSE, np.maximum(p, q) + LOOSE
            for cx in range(int(lo[0] // CELL), int(hi[0] // CELL) + 1):
                for cy in range(int(lo[1] // CELL), int(hi[1] // CELL) + 1):
                    cells[cx, cy].append(i)
        # streets that cross on the ground meet there; a bridge meets others at its ends only
        cuts: dict[int, set[float]] = defaultdict(set)
        ground = ~np.array(raised)
        for members in cells.values():
            ids = np.array([i for i in members if ground[i]])
            if len(ids) < 2:
                continue
            i, j = (ids[v] for v in np.triu_indices(len(ids), 1))
            r, s, w = b[i] - a[i], b[j] - a[j], a[j] - a[i]
            turn = r[:, 0] * s[:, 1] - r[:, 1] * s[:, 0]
            ok = np.abs(turn) > 1e-6
            i, j, r, s, w, turn = i[ok], j[ok], r[ok], s[ok], w[ok], turn[ok]
            t = (w[:, 0] * s[:, 1] - w[:, 1] * s[:, 0]) / turn
            u = (w[:, 0] * r[:, 1] - w[:, 1] * r[:, 0]) / turn
            hit = (t >= -1e-6) & (t <= 1 + 1e-6) & (u >= -1e-6) & (u <= 1 + 1e-6)
            for m, n, at_m, at_n in zip(i[hit], j[hit], t[hit], u[hit], strict=True):
                cuts[m].add(min(max(float(at_m), 0.0), 1.0))
                cuts[n].add(min(max(float(at_n), 0.0), 1.0))
        # a loose end belongs to the street beside it: the tiles cut and simplify each line
        ends = defaultdict(int)
        for p in (*a, *b):
            ends[self._key(p)] += 1
        ties = []
        for i, (p, q) in enumerate(zip(a, b, strict=True)):
            for end in (p, q):
                if ends[self._key(end)] != 1:
                    continue
                near = np.array([m for m in cells[int(end[0] // CELL), int(end[1] // CELL)]
                                 if m != i])  # fmt: skip
                if not len(near):
                    continue
                off, t = _nearest(end, a[near], b[near])
                for m, at in zip(near[off <= LOOSE], t[off <= LOOSE], strict=True):
                    cuts[m].add(float(at))
                    ties.append((tuple(end), tuple(a[m] + (b[m] - a[m]) * at)))
        self.nodes: list[tuple[float, float]] = []
        self.number: dict[tuple, int] = {}
        self.next: list[dict[int, float]] = []
        for i in range(len(a)):
            stops = sorted({0.0, 1.0} | cuts[i])
            pts = [tuple(a[i] + (b[i] - a[i]) * t) for t in stops]
            for p, q in zip(pts, pts[1:], strict=False):
                self._edge(p, q)
        for p, q in ties:
            self._edge(p, q)
        self._keep_largest()
        known = [i for i, name in enumerate(names) if name]
        self.named_a, self.named_b = a[known].reshape(-1, 2), b[known].reshape(-1, 2)
        self.names = [names[i] for i in known]

    @staticmethod
    def _key(p) -> tuple[float, float]:
        return round(float(p[0]), 1), round(float(p[1]), 1)

    def _node(self, p) -> int:
        key = self._key(p)
        if key not in self.number:
            self.number[key] = len(self.nodes)
            self.nodes.append(key)
            self.next.append({})
        return self.number[key]

    def _edge(self, p, q) -> None:
        i, j = self._node(p), self._node(q)
        if i != j:
            self.next[i][j] = self.next[j][i] = math.dist(self.nodes[i], self.nodes[j])

    def _keep_largest(self) -> None:
        """Leave out courtyards and piers that no street reaches."""
        seen, best = set(), set()
        for start in range(len(self.nodes)):
            if start in seen:
                continue
            part, todo = {start}, [start]
            while todo:
                for j in self.next[todo.pop()]:
                    if j not in part:
                        part.add(j)
                        todo.append(j)
            seen |= part
            best = max(best, part, key=len)
        self.ends = np.array([(i, j) for i in best for j in self.next[i] if i < j])
        xy = np.array(self.nodes)
        self.a, self.b = xy[self.ends[:, 0]], xy[self.ends[:, 1]]

    # --- ways ---------------------------------------------------------------------------

    def snap(self, p) -> int:
        """The nearest point on a street, as a place in the net."""
        off, t = _nearest(p, self.a, self.b)
        m = int(off.argmin())
        at = self.a[m] + (self.b[m] - self.a[m]) * t[m]
        for end in self.ends[m]:
            self._edge(at, self.nodes[end])
        for other in self.placed[m]:  # two on the same stretch need not go by its end
            self._edge(at, other)
        self.placed[m].append(at)
        key = self._key(at)
        return self.number.get(key, int(self.ends[m][0]))

    def _shortest(self, s: int, t: int, cost=lambda i, j, d: d) -> list[int]:
        best, came, todo = {s: 0.0}, {}, [(0.0, s)]
        while todo:
            far, i = heapq.heappop(todo)
            if i == t:
                way = [t]
                while way[-1] != s:
                    way.append(came[way[-1]])
                return way[::-1]
            if far > best[i]:
                continue
            for j, d in self.next[i].items():
                new = far + cost(i, j, d)
                if new < best.get(j, math.inf):
                    best[j], came[j] = new, i
                    heapq.heappush(todo, (new, j))
        raise KartaError("Det finns ingen väg mellan punkterna på kartan.")

    def ways(self, a, b, count: int = 2) -> list[np.ndarray]:
        """The shortest way, then others that share as little as they can with it."""
        s, t = self.snap(a), self.snap(b)
        used: set[tuple[int, int]] = set()
        out: list[list[int]] = []

        def cost(i: int, j: int, d: float) -> float:
            return d * 2.2 if (min(i, j), max(i, j)) in used else d

        for _ in range(count):
            way = self._shortest(s, t, cost)
            if way in out:
                break
            out.append(way)
            used |= {(min(p), max(p)) for p in zip(way, way[1:], strict=False)}
        return [np.array([self.nodes[i] for i in way]) for way in out]

    def nearest(self, a, spots: list, count: int = 1) -> list[tuple[int, np.ndarray]]:
        """The ``count`` of ``spots`` with the shortest way from ``a``, and the ways."""
        goals: dict[int, list[int]] = defaultdict(list)
        s = self.snap(a)
        for i, p in enumerate(spots):
            goals[self.snap(p)].append(i)
        best, came, todo, out = {s: 0.0}, {}, [(0.0, s)], []
        while todo and len(out) < count:
            far, i = heapq.heappop(todo)
            if far > best[i]:
                continue
            for goal in goals.pop(i, ()):
                way = [i]
                while way[-1] != s:
                    way.append(came[way[-1]])
                out.append((goal, np.array([self.nodes[j] for j in way[::-1]])))
            for j, d in self.next[i].items():
                if far + d < best.get(j, math.inf):
                    best[j], came[j] = far + d, i
                    heapq.heappush(todo, (far + d, j))
        return out[:count]

    def round(self, spots: list, fixed: bool = True) -> tuple[list[int], dict]:
        """The shortest way through all of ``spots``, one after the other and not back
        again: the order to take them in, and the way between every two of them (by the
        pair of their numbers, the lower first). With ``fixed`` it starts at the first.
        Up to ``EVERY`` spots every order is tried; with more, the nearest is taken next
        and the order is then mended two at a time."""
        at = [self.snap(p) for p in spots]
        ways = {}
        for i in range(len(at)):
            for j in range(i + 1, len(at)):
                ways[i, j] = np.array([self.nodes[n] for n in self._shortest(at[i], at[j])])
        far = {pair: length(w) if len(w) > 1 else 0.0 for pair, w in ways.items()}

        def total(order) -> float:
            return sum(far[min(a, b), max(a, b)] for a, b in zip(order, order[1:], strict=False))

        n = len(spots)
        if n <= EVERY:
            rest = range(1, n) if fixed else range(n)
            head = (0,) if fixed else ()
            return list(min((head + p for p in permutations(rest)), key=total)), ways
        starts = [0] if fixed else range(n)
        best: list[int] = []
        for s in starts:
            order, left = [s], set(range(n)) - {s}
            while left:
                nxt = min(left, key=lambda j: far[min(order[-1], j), max(order[-1], j)])
                order.append(nxt)
                left.remove(nxt)
            better = True
            while better:  # turn a stretch round when that is shorter
                better = False
                for i in range(1 if fixed else 0, n - 1):
                    for j in range(i + 1, n):
                        new = order[:i] + order[i : j + 1][::-1] + order[j + 1 :]
                        if total(new) < total(order) - 1e-6:
                            order, better = new, True
            if not best or total(order) < total(best):
                best = order
        return best, ways

    def follow(self, drawn: np.ndarray, reach: float = 10.0) -> np.ndarray:
        """The way through the streets that lies closest to a line drawn by hand."""
        drawn = np.asarray(drawn, float)
        s, t = self.snap(drawn[0]), self.snap(drawn[-1])
        a, b = drawn[:-1], drawn[1:]
        off: dict[int, float] = {}

        def away(i: int) -> float:
            if i not in off:
                off[i] = float(_nearest(self.nodes[i], a, b)[0].min())
            return off[i]

        way = self._shortest(s, t, lambda i, j, d: d * (1 + (max(away(i), away(j)) / reach) ** 2))
        return np.array([self.nodes[i] for i in way])

    def street(self, p) -> tuple[str, float]:
        """The name of the street nearest to ``p``, and how far away it is."""
        if not self.names:
            return "", math.inf
        off, _ = _nearest(p, self.named_a, self.named_b)
        m = int(off.argmin())
        return self.names[m], float(off[m])

    def address(self, p) -> str:
        """The house nearest to ``p``, or the street alone. The map file has house numbers
        but not their streets: a number belongs to the street it stands at, and one on a
        corner, where that is not plain, is left out."""
        houses = [(far, number, at) for number, at in self.houses()
                  if (far := math.dist(at, p)) <= NEAR]  # fmt: skip
        for _, number, at in sorted(houses):
            name, far = self.street(at)
            others = np.array([other != name for other in self.names])
            rest = _nearest(at, self.named_a, self.named_b)[0][others]
            if name and far <= CORNER * rest.min(initial=math.inf):
                return f"{name} {number}"
        name, far = self.street(p)
        return name if far < 2 * NEAR else ""

    def houses(self) -> list[tuple[str, tuple[float, float]]]:
        """The house numbers in the area, and where they are."""
        if self._houses is None:
            self._houses = self._find_houses()
        return self._houses

    def _find_houses(self) -> list[tuple[str, tuple[float, float]]]:
        x0, y0, x1, y1 = self.area
        n, houses = 1 << ZOOM, []
        for tx in range(int(x0 * n), int(x1 * n) + 1):
            for ty in range(int(y0 * n), int(y1 * n) + 1):
                extent, items = self.tiles.layers(ZOOM, tx, ty).get("buildings", (4096, []))
                for kind, props, paths in items:
                    if kind == 1 and (number := props.get("addr_housenumber")):
                        a, b = paths[0][0]
                        at = self.metres((tx + a / extent) / n, (ty + b / extent) / n)
                        houses.append((str(number), at))
        return houses

    def along(self, way: np.ndarray, least: float = 45.0) -> list[str]:
        """The names of the streets a way runs along, in order. A footpath beside a
        street goes by the street's name."""
        runs: list[list] = []
        for p, q in zip(way, way[1:], strict=False):
            name, off = self.street((p + q) / 2)
            name = name if off < 18 else ""
            if runs and runs[-1][0] == name:
                runs[-1][1] += math.dist(p, q)
            else:
                runs.append([name, math.dist(p, q)])
        return list(dict.fromkeys(name for name, far in runs if name and far >= least))


def length(way: np.ndarray) -> float:
    return float(np.hypot(*np.diff(way, axis=0).T).sum())
