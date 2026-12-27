"""A plan turned into solids: walls with thickness, openings, a floor and the
things standing in the room, in millimetres.

A :class:`~rmink.drawing.model.Drawing` is flat and its walls are single lines.
What it does not say is in :class:`~rmink.drawing.model.Build` when somebody has
answered, and otherwise in :data:`DEFAULTS`, and every default used is listed in
:attr:`Model.assumed` so that it can be asked about. What the third dimension
shows and the plan does not (a stove inside a wall, a bench that lost its depth)
is in :attr:`Model.remarks`.

Model coordinates: x to the right, y up the page, z up, with the origin in the
lower left corner of the walls' lines and z = 0 on the floor.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from rmink import knowledge
from rmink.drawing.model import Alternatives, Dimension, Drawing, Element, Option, Symbol
from rmink.drawing.symbols import symbol_paths, symbols
from rmink.drawing.workflow import _NUMBER, _segments

MM = {"mm": 1.0, "cm": 10.0, "dm": 100.0, "m": 1000.0}

# Field of Build -> (value, what it is called)
DEFAULTS: dict[str, tuple[float | str, str]] = {
    "wall_height": (2300.0, "vägghöjd"),
    "wall_thickness": (120.0, "ytterväggens tjocklek"),
    "partition_thickness": (95.0, "innerväggens tjocklek"),
    "door_height": (2000.0, "dörröppningens höjd"),
    "window_sill": (1000.0, "fönstrets underkant"),
    "window_height": (600.0, "fönstrets höjd"),
    "measured": ("outside", "måtten går till väggens"),
}
MEASURED = {"outside": "utsida", "middle": "mitt", "inside": "insida"}

# Words in a thing's name -> its height; the first match counts.
HEIGHTS: list[tuple[tuple[str, ...], float]] = [
    (("arbetsbänk", "diskbänk", "köksbänk", "spis"), 900.0),
    (("kamin", "ugn", "aggregat"), 750.0),
    (("undre lav", "nedre lav"), 450.0),
    (("lave", "lava"), 950.0),
    (("bänk", "soffa"), 450.0),
    (("bord",), 750.0),
    (("säng",), 500.0),
    (("badkar",), 560.0),
    (("skåp", "garderob", "kyl", "frys"), 2000.0),
]
FIRE = ("kamin", "ugn", "aggregat", "spis")
THING_HEIGHT = 900.0
# Closer than this to a wall, a stove's distance is worth mentioning. It is no
# rule: the stove's own manual says what is needed.
FIRE_REMARK = 500.0

NARROW = 600.0  # a door narrower than this is worth asking about

FLOOR = 150.0
FOIL = 1.0  # a membrane has no thickness to speak of; this much of its neighbour shows it
LEAF = 40.0
GLASS = 24.0
JOIN = 30.0  # mm between ends or lines that are meant to be the same
NOT_THINGS = {"structure", "center", "electrical", "plumbing", "dimension", "comment", "text"}


class PlanError(ValueError):
    """The drawing cannot be built; the message says what it lacks."""


@dataclass
class Opening:
    """A hole in a wall, from ``start`` to ``end`` along it."""

    id: str
    kind: str  # "door" or "window"
    start: float
    end: float


@dataclass
class Layer:
    """One layer of a wall, as thick as it is in the model."""

    name: str
    thickness: float
    material: str  # id in the knowledge base
    fill: str = ""  # what lies between the studs


@dataclass
class Solid:
    """An upright prism: ``outline`` (mm, counter-clockwise) from ``z0`` to ``z1``."""

    id: str
    label: str
    kind: str  # wall, partition, floor, door, window, column, thing, fire
    outline: np.ndarray
    z0: float
    z1: float
    # Walls only: where the openings are measured from, and along what.
    origin: np.ndarray | None = None
    along: np.ndarray | None = None
    openings: list[Opening] = field(default_factory=list)
    material: str = ""  # as the drawing says it; empty when it does not
    layer: Layer | None = None  # for one layer of a wall that is built of several

    def hole(self, o: Opening, margin: float = 0.0) -> np.ndarray:
        """The opening's outline on the plan, ``margin`` wider than the wall."""
        n = np.array([-self.along[1], self.along[0]])
        across = (self.outline - self.origin) @ n
        lo, hi = across.min() - margin, across.max() + margin
        return np.array(
            [
                self.origin + self.along * s + n * t
                for s, t in ((o.start, lo), (o.end, lo), (o.end, hi), (o.start, hi))
            ]
        )


@dataclass
class Assumed:
    key: str  # field of Build, or "heights.<element id>"
    label: str
    value: float | str

    def __str__(self) -> str:
        value = MEASURED.get(self.value) if isinstance(self.value, str) else f"{self.value:g} mm"
        return f"{self.label} {value}"


@dataclass
class Model:
    name: str
    revision: int
    solids: list[Solid]
    levels: dict[str, float]  # the heights used, by field of Build
    assumed: list[Assumed]
    remarks: list[str]
    ask: Alternatives | None = None  # how the outer walls are built, when nobody has said

    @property
    def size(self) -> tuple[float, float]:
        walls = [s.outline for s in self.solids if s.kind in ("wall", "partition")]
        pts = np.vstack(walls)
        return tuple(float(v) for v in np.ptp(pts, axis=0))

    def pieces(self, s: Solid) -> list[tuple[np.ndarray, float, float]]:
        """The solid as prisms without holes: a wall in lengths between its
        openings, with what is left above a door and around a window."""
        if not s.openings:
            return [(s.outline, s.z0, s.z1)]
        out, rest = [], s.outline
        for o in sorted(s.openings, key=lambda o: o.start):
            before = clip(rest, s.origin + s.along * o.start, s.along)
            out.append((before, s.z0, s.z1))
            rest = clip(rest, s.origin + s.along * o.start, -s.along)
            middle = clip(rest, s.origin + s.along * o.end, s.along)
            rest = clip(rest, s.origin + s.along * o.end, -s.along)
            low, high = self.opening_levels(o)
            out += [(middle, s.z0, low), (middle, high, s.z1)]
        out.append((rest, s.z0, s.z1))
        return [(p, a, b) for p, a, b in out if b - a > 1 and len(p) > 2 and area(p) > 1]

    def opening_levels(self, o: Opening) -> tuple[float, float]:
        if o.kind == "door":
            return 0.0, self.levels["door_height"]
        sill = self.levels["window_sill"]
        return sill, sill + self.levels["window_height"]


# Plane geometry


def signed_area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return float(x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2


def area(p: np.ndarray) -> float:
    return abs(signed_area(p))


def ccw(p: np.ndarray) -> np.ndarray:
    return p if signed_area(p) >= 0 else p[::-1]


def clip(poly: np.ndarray, point: np.ndarray, normal: np.ndarray) -> np.ndarray:
    """The part of ``poly`` behind the line through ``point`` (against ``normal``)."""
    out = []
    side = (poly - point) @ normal if len(poly) else []
    for i in range(len(poly)):
        a, b, da, db = poly[i - 1], poly[i], side[i - 1], side[i]
        if (da > 1e-9) != (db > 1e-9):
            out.append(a + (b - a) * da / (da - db))
        if db <= 1e-9:
            out.append(b)
    return np.array(out).reshape(-1, 2)


def overlap(poly: np.ndarray, convex: np.ndarray) -> np.ndarray:
    for a, b in zip(convex, np.roll(convex, -1, axis=0), strict=True):
        d = b - a
        poly = clip(poly, a, np.array([d[1], -d[0]]))
    return poly


def gap(p: np.ndarray, q: np.ndarray) -> float:
    """The distance between two outlines that do not overlap."""

    def to_edges(pts, poly):
        a, b = poly, np.roll(poly, -1, axis=0)
        d = b - a
        t = np.einsum("pek,ek->pe", pts[:, None] - a, d) / np.maximum((d**2).sum(1), 1e-9)
        near = a + np.clip(t, 0, 1)[..., None] * d
        return float(np.linalg.norm(pts[:, None] - near, axis=2).min())

    return min(to_edges(p, q), to_edges(q, p))


def _meet(p: np.ndarray, u: np.ndarray, q: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Where the line through ``p`` along ``u`` meets the one through ``q`` along ``v``."""
    t = np.linalg.solve(np.column_stack([u, -v]), q - p)
    return p + u * t[0]


# Walls


@dataclass
class _Run:
    """One straight wall: its line from ``start`` to ``end`` along ``u``, and
    how far it reaches to each side of the line (``lo`` to ``hi`` along ``n``)."""

    ids: list[str]
    origin: np.ndarray
    u: np.ndarray
    start: float
    end: float
    openings: list[Opening]
    outer: bool = False
    n: np.ndarray | None = None  # for an outer wall, into the house
    lo: float = 0.0
    hi: float = 0.0
    open: bool = False  # the outside is on both sides
    mixed: bool = False  # an outer wall for a part of its length only
    layers: list[Layer] = field(default_factory=list)  # outside in

    def at(self, s: float) -> np.ndarray:
        return self.origin + self.u * s

    @property
    def middle(self) -> np.ndarray:
        return self.at((self.start + self.end) / 2) + self.n * (self.lo + self.hi) / 2


def _millimetres(dim: Dimension) -> float | None:
    value = dim.value
    if value is None and (m := _NUMBER.search(dim.text)):
        value = float(m.group().replace(",", "."))
    return value * MM[dim.unit] if value and dim.unit in MM else None


def _scales(drawing: Drawing) -> tuple[float, float]:
    """Millimetres per pixel across and up the page. They are taken apart, so
    that a sketch drawn a little too wide still gets both its written sizes."""
    across, up, both = [], [], []
    for dim in drawing.dimensions:
        mm = _millimetres(dim)
        d = np.abs(np.subtract(dim.end, dim.start))
        px = float(np.hypot(*d))
        if not mm or px <= 0:
            continue
        both.append(mm / px)
        if d[1] < 0.1 * d[0]:
            across.append(mm / px)
        elif d[0] < 0.1 * d[1]:
            up.append(mm / px)
    if not both:
        raise PlanError(
            "Ritningen har inget mått med ett tal, så modellen kan inte få rätt storlek. "
            "Skriv minst ett mått, till exempel 3600."
        )
    fallback = float(np.median(across or up or both))
    return (
        float(np.median(across)) if across else fallback,
        float(np.median(up)) if up else fallback,
    )


def _runs(segments: list[tuple[str, np.ndarray, np.ndarray]]) -> list[dict]:
    """Segments gathered on the lines they share."""
    lines: list[dict] = []
    for id_, a, b in segments:
        length = float(np.linalg.norm(b - a))
        if length < 1:
            continue
        u = (b - a) / length
        for line in lines:
            n = np.array([-line["u"][1], line["u"][0]])
            if abs(u @ n) < 0.035 and max(abs((p - line["p"]) @ n) for p in (a, b)) < JOIN:
                break
        else:
            line = {"p": a, "u": u, "spans": []}
            lines.append(line)
        s = sorted(((a - line["p"]) @ line["u"], (b - line["p"]) @ line["u"]))
        line["spans"].append((s[0], s[1], id_))
    return lines


def _place(edges: list[tuple[np.ndarray, np.ndarray]], lines: list[dict]):
    """The edge of a symbol that lies along a wall: (line, start, end, which edge)."""
    best = None
    for k, (a, b) in enumerate(edges):
        width = float(np.linalg.norm(b - a))
        d = (b - a) / width
        for line in lines:
            n = np.array([-line["u"][1], line["u"][0]])
            off = abs(((a + b) / 2 - line["p"]) @ n)
            if abs(d @ n) > 0.17 or off > 0.3 * width:
                continue
            s = sorted(float((p - line["p"]) @ line["u"]) for p in (a, b))
            reach = 0.3 * width
            if not any(x0 - reach <= s[1] and s[0] <= x1 + reach for x0, x1, _ in line["spans"]):
                continue
            if best is None or off < best[0] - 1:
                best = (off, line, s[0], s[1], k)
    return best[1:] if best else None


def _sides(runs: list[_Run]) -> None:
    """Which walls have the outside on one side, by flooding the plan from
    its edge: this holds for an L-shaped house as well as for a square one."""
    from scipy import ndimage

    ends = np.array([r.at(s) for r in runs for s in (r.start, r.end)])
    low, span = ends.min(0), float(np.ptp(ends, axis=0).max())
    cell = span / 600
    margin = 12
    shape = np.ceil(np.ptp(ends, axis=0) / cell).astype(int) + 2 * margin + 1
    grid = np.zeros(shape, dtype=bool)

    def index(p):
        return tuple(np.round((p - low) / cell).astype(int).T + margin)

    for r in runs:
        # An end that stops short of its neighbour within the tolerance is closed.
        s = np.arange(r.start - JOIN, r.end + JOIN + cell / 4, cell / 2)
        grid[index(r.origin + np.outer(s, r.u))] = True
    free, _ = ndimage.label(~ndimage.binary_dilation(grid))
    outside = free == free[0, 0]
    for r in runs:
        r.n = np.array([-r.u[1], r.u[0]])
        s = np.linspace(r.start, r.end, 23)[1:-1]
        share = [
            float(np.mean(outside[index(r.origin + np.outer(s, r.u) + side * r.n * 5 * cell)]))
            for side in (1, -1)
        ]
        r.outer = max(share) >= 0.5
        if share[0] > share[1]:
            r.n = -r.n
        r.open = min(share) >= 0.5
        r.mixed = r.outer and max(share) < 0.95


def _join(runs: list[_Run], i: int, s: float) -> tuple[int, bool] | None:
    """The wall that run ``i`` meets at its end ``s``, and whether that is a
    corner (True) or somewhere along the other wall (False)."""
    w, best = runs[i], None
    e = w.at(s)
    for j, v in enumerate(runs):
        if j == i or abs(w.u[0] * v.u[1] - w.u[1] * v.u[0]) < 0.25:
            continue
        x = _meet(w.origin, w.u, v.origin, v.u)
        reach = max(w.hi - w.lo, v.hi - v.lo) + JOIN
        t = (x - v.origin) @ v.u
        if np.linalg.norm(x - e) > reach or not v.start - reach <= t <= v.end + reach:
            continue
        corner = min(abs(t - v.start), abs(t - v.end)) <= reach
        if best is None or np.linalg.norm(x - e) < best[0]:
            best = (float(np.linalg.norm(x - e)), j, corner)
    return best[1:] if best else None


def _wall_outline(runs: list[_Run], i: int, layer: int | None = None) -> np.ndarray:
    """The wall's outline, ended against the walls it meets: at a corner one
    wall goes through to the outside and the other stops against it. With
    ``layer``, that layer of the wall; outer walls built the same way are joined
    layer by layer, so that each layer goes round the corner."""
    w = runs[i]
    lo, hi = _band(w, layer)
    far = w.end - w.start + 10_000
    a, b = w.at(w.start - far), w.at(w.end + far)
    band = np.array([a + w.n * lo, b + w.n * lo, b + w.n * hi, a + w.n * hi])
    for s, out in ((w.start, -w.u), (w.end, w.u)):
        met = _join(runs, i, s)
        if met is None:
            band = clip(band, w.at(s), out)
            continue
        j, corner = met
        v = runs[j]
        through = corner and (w.outer, -i) > (v.outer, -j)
        side = 1 if (w.middle - v.origin) @ v.n > (v.lo + v.hi) / 2 else -1
        same = corner and w.outer and v.outer and w.layers == v.layers
        v_lo, v_hi = _band(v, layer if same else None)
        near = (v_hi if side > 0 else v_lo, v_lo if side > 0 else v_hi)[bool(through)]
        band = clip(band, v.origin + v.n * near, -v.n * side)
    return ccw(band)


def _band(r: _Run, layer: int | None) -> tuple[float, float]:
    if layer is None:
        return r.lo, r.hi
    lo = r.lo + sum(x.thickness for x in r.layers[:layer])
    return lo, lo + r.layers[layer].thickness


# How the walls are built


def _groups() -> dict[str, str]:
    return {m["id"]: m["group"] for m in knowledge.load()["materials"]["material"]}


def layers_of(option: Option) -> list[Layer]:
    """An alternative's layers as they lie in the wall. Studs and what is
    between them are one layer, and a membrane takes FOIL from its neighbour."""
    groups, out = _groups(), []
    for row in option.layers:
        head, _, tail = row.text.partition(":")
        wood = groups.get(row.material) == "tra"
        name = (tail.split(",")[0] if wood and tail else head).strip()
        last = out[-1] if out else None
        between = (
            last is not None
            and last.thickness == row.thickness_mm > 0
            and groups.get(last.material) == "tra"
            and groups.get(row.material) == "isolering"
            and not last.fill
        )
        if between:
            last.name += f" + {name.lower()}"
            last.fill = row.material
        else:
            out.append(Layer(name, row.thickness_mm, row.material))
    if not any(x.thickness > 2 * FOIL for x in out):
        return []
    for i, x in enumerate(out):
        if x.thickness <= 0:
            thick = [y for y in out[i + 1 :] + out[:i][::-1] if y.thickness > 2 * FOIL]
            thick[0].thickness -= FOIL
            x.thickness = FOIL
    return out


def about(alt: Alternatives) -> str:
    """Which walls a choice is about: "outer", "inner" or neither ("")."""
    found = {v["id"]: v["assembly"] for v in knowledge.load()["assemblies"]["variant"]}
    of = {found[o.variant] for o in alt.options if o.variant in found}
    if of:
        codes = {a["id"]: a["code"] for a in knowledge.load()["assemblies"]["assembly"]}
        starts = {codes[a][:2] for a in of}
        return {"YV": "outer", "IV": "inner"}.get(starts.pop(), "") if len(starts) == 1 else ""
    asked = alt.question.lower()
    return "outer" if "yttervägg" in asked else "inner" if "innervägg" in asked else ""


def wall_question(drawing: Drawing) -> Alternatives | None:
    """The question of how the outer walls are built, ready for the
    alternatives page: the drawing's own if it is there, otherwise the knowledge
    base's walls for a sauna or a house. None when it has been answered."""
    mine = [a for a in drawing.alternatives if about(a) == "outer"]
    if mine:
        return next((a for a in mine if not a.chosen), None)
    words = " ".join([drawing.name, *(e.text or "" for e in drawing.elements)]).lower()
    sauna = "bastu" in words
    ids = {e.id for e in drawing.elements if e.category == "structure"}
    return Alternatives(
        id="yttervagg",
        question="Yttervägg: hur är den uppbyggd?",
        targets=sorted(ids),
        options=[
            Option(**knowledge.option(v))
            for v in knowledge.variants("yv_bastu" if sauna else "yv_tra")
        ],
        note="Typexempel. Stomme, fukt och brandskydd kontrolleras av den som kan det"
        + (", och aggregatets anvisning gäller före." if sauna else "."),
    )


def _build_up(drawing: Drawing, runs: list[_Run], remarks: list[str]) -> None:
    """Gives the walls the layers of the alternatives that were chosen."""
    for alt in drawing.alternatives:
        option = next((o for o in alt.options if o.key == alt.chosen), None)
        part = about(alt)
        if option is None or not part:
            continue
        layers = layers_of(option)
        if not layers:
            remarks.append(f"{alt.question} {option.key}: skikten har inga tjocklekar.")
            continue
        for r in runs:
            if r.outer == (part == "outer") and (not alt.targets or set(alt.targets) & set(r.ids)):
                r.layers = layers


def _floor_outline(runs: list[_Run]) -> np.ndarray | None:
    """The outside of the outer walls, if they close."""
    outer = [i for i, r in enumerate(runs) if r.outer]
    if len(outer) < 3:
        return None
    corners, i, s = [], outer[0], runs[outer[0]].end
    for _ in range(len(outer)):
        met = _join(runs, i, s)
        if met is None or not met[1] or not runs[met[0]].outer:
            return None
        w, v = runs[i], runs[met[0]]
        corners.append(_meet(w.origin + w.n * w.lo, w.u, v.origin + v.n * v.lo, v.u))
        t = (corners[-1] - v.origin) @ v.u
        i, s = met[0], v.end if abs(t - v.start) < abs(t - v.end) else v.start
    if i != outer[0] or len(corners) != len(outer):
        return None
    return ccw(np.array(corners))


# What stands in the room


def _outline(e: Element) -> np.ndarray | None:
    """A closed element's outline in page pixels."""
    if e.kind == "circle" and e.center and e.radius:
        t = np.linspace(0, 2 * np.pi, 33)[:-1]
        return np.asarray(e.center) + e.radius * np.column_stack([np.cos(t), np.sin(t)])
    if e.kind == "rect" and len(e.points) == 2:
        return np.array([a for a, _ in _segments(e)])
    if e.kind == "polyline" and len(e.points) > 2:
        pts = np.asarray(e.points, float)
        if e.closed:
            return pts
        if np.linalg.norm(pts[0] - pts[-1]) < 3 and len(pts) > 3:
            return pts[:-1]
    return None


def _inside(p: np.ndarray, poly: np.ndarray) -> bool:
    a, b = poly, np.roll(poly, -1, axis=0)
    crosses = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    with np.errstate(divide="ignore", invalid="ignore"):
        x = a[:, 0] + (p[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return bool(np.sum(crosses & (p[0] < x)) % 2)


def _names(outlines: dict[str, np.ndarray], texts: list[tuple[str, np.ndarray]]) -> dict[str, str]:
    """The text in or right beside each outline; a text names one thing."""
    pairs = []
    for t, (_, at) in enumerate(texts):
        for id_, poly in outlines.items():
            far = 0.0 if _inside(at, poly) else gap(at[None], poly)
            if far <= 400:
                pairs.append((far, area(poly), id_, t))
    names, used = {}, set()
    for _, _, id_, t in sorted(pairs):
        if id_ not in names and t not in used:
            names[id_] = texts[t][0].strip()
            used.add(t)
    return names


def _known_height(name: str) -> float:
    low = name.lower()
    return next((h for words, h in HEIGHTS if any(w in low for w in words)), THING_HEIGHT)


def _nice(name: str) -> str:
    return name.capitalize() if name.isupper() else name


# The model


def build(drawing: Drawing) -> Model:
    """``drawing`` as solids; :class:`PlanError` when it has no scale or no walls."""
    given = drawing.build
    assumed: list[Assumed] = []
    levels: dict = {}
    for key, (value, _) in DEFAULTS.items():
        said = getattr(given, key)
        levels[key] = value if said is None else said
    if given.window_sill is None:  # a tall window ends level with the door, not at the roof
        top = min(levels["door_height"], levels["wall_height"])
        levels["window_sill"] = max(0.0, min(levels["window_sill"], top - levels["window_height"]))
    remarks: list[str] = []

    sx, sy = _scales(drawing)
    walls, posts, things = [], [], {}
    for e in drawing.elements:
        outline = _outline(e)
        if e.category == "structure" and e.kind in ("line", "polyline", "rect"):
            small = outline is not None and max(np.ptp(outline, axis=0) * (sx, sy)) < 600
            if small:
                posts.append((e.id, outline))
            else:
                walls += [(e.id, a, b) for a, b in _segments(e)]
        elif e.category == "structure" and outline is not None:
            posts.append((e.id, outline))
        elif e.kind != "text" and e.category not in NOT_THINGS and outline is not None:
            things[e.id] = outline
    if not walls:
        raise PlanError(
            "Ritningen har inga väggar: inget streck i kategorin structure (bärande). "
            "3D-modellen byggs av en planritning."
        )
    page = np.array([p for _, a, b in walls for p in (a, b)])
    x0, y0 = page[:, 0].min(), page[:, 1].max()

    def mm(p) -> np.ndarray:
        p = np.asarray(p, float)
        return np.stack([(p[..., 0] - x0) * sx, (y0 - p[..., 1]) * sy], axis=-1)

    lines = _runs([(id_, mm(a), mm(b)) for id_, a, b in walls])
    leaves = []
    for s in drawing.symbols:
        if s.kind not in ("door", "window"):
            continue
        placed = _place(_symbol_edges(s, mm), lines)
        if placed is None:
            word = "Dörren" if s.kind == "door" else "Fönstret"
            remarks.append(f"{word} {s.id} ligger inte längs någon vägg och är inte med.")
            continue
        line, start, end, edge = placed
        line["spans"].append((start, end, Opening(s.id, s.kind, start, end)))
        if s.kind == "door":
            leaves.append((s, edge))

    runs = _connected(lines)
    _sides(runs)
    _build_up(drawing, runs, remarks)
    for r in runs:
        key = "wall_thickness" if r.outer else "partition_thickness"
        t = sum(x.thickness for x in r.layers) or levels[key]
        said = getattr(given, key)
        if r.layers and said is not None and abs(said - t) > 1:
            told = f"Skikten blir {t:g} mm, inte {said:g} som är angivet. Skikten gäller."
            if told not in remarks:
                remarks.append(told)
        where = levels["measured"] if r.outer and not r.open else "middle"
        r.lo = {"outside": 0.0, "middle": -t / 2, "inside": -t}[where]
        r.hi = r.lo + t
        if r.mixed:
            remarks.append(
                f"Väggen {r.ids[0]} är yttervägg bara en del av sin längd. Hela har fått "
                "ytterväggens tjocklek; dela strecket där innerväggen börjar."
            )
    _double_lines(runs, remarks)
    for r in runs:
        for o in r.openings:
            if o.kind == "door" and o.end - o.start < NARROW:
                remarks.append(
                    f"Dörren {o.id} är bara {o.end - o.start:.0f} mm bred som den är ritad."
                )

    solids: list[Solid] = []
    count = {True: 0, False: 0}
    for i, r in enumerate(runs):
        count[r.outer] += 1
        solids.append(
            Solid(
                id="_".join(dict.fromkeys(r.ids)) + f"_{i + 1}",
                label=f"{'Yttervägg' if r.outer else 'Innervägg'} {count[r.outer]}",
                kind="wall" if r.outer else "partition",
                outline=_wall_outline(runs, i),
                z0=0.0,
                z1=levels["wall_height"],
                origin=r.origin,
                along=r.u,
                openings=r.openings,
            )
        )
    wall_solids = list(solids)

    floor = _floor_outline(runs)
    if floor is None:
        remarks.append("Ytterväggarna sluter inte runt huset, så modellen har inget golv.")
    else:
        solids.insert(0, Solid("golv", "Golv", "floor", floor, -FLOOR, 0.0))

    for s, edge in leaves:
        solids.append(_leaf(s, edge, mm, levels["door_height"]))
    for r in runs:
        for o in r.openings:
            if o.kind == "window":
                a, b = r.at(o.start), r.at(o.end)
                c = (r.lo + r.hi) / 2
                pane = [a + r.n * (c - GLASS / 2), b + r.n * (c - GLASS / 2)]
                pane += [b + r.n * (c + GLASS / 2), a + r.n * (c + GLASS / 2)]
                sill = levels["window_sill"]
                top = sill + levels["window_height"]
                solids.append(Solid(o.id, "Fönster", "window", ccw(np.array(pane)), sill, top))
    for s in drawing.symbols:
        if s.kind == "column":
            posts.append((s.id, symbol_paths("column", s.at, s.size, s.rotation)[0][:-1]))
    for id_, outline in posts:
        solids.append(Solid(id_, "Pelare", "column", ccw(mm(outline)), 0.0, levels["wall_height"]))

    outlines = {id_: ccw(mm(p)) for id_, p in things.items()}
    names = _names(outlines, _texts(drawing, mm))
    for id_, outline in outlines.items():
        name = names.get(id_, "")
        label = _nice(name) or id_
        outline = _within(label, outline, wall_solids, remarks)
        if len(outline) < 3 or area(outline) < 100:
            remarks.append(f"{label} ligger helt inne i en vägg och är inte med.")
            continue
        height = given.heights.get(id_)
        if height is None:
            height = _known_height(name)
            assumed.append(Assumed(f"heights.{id_}", f"höjd på {label}", height))
        fire = any(w in name.lower() for w in FIRE)
        solids.append(Solid(id_, label, "fire" if fire else "thing", outline, 0.0, height))
        if fire:
            _fire(label, outline, wall_solids, remarks)

    has = {o.kind for r in runs for o in r.openings}
    skip = set()
    if "door" not in has:
        skip.add("door_height")
    if "window" not in has:
        skip |= {"window_sill", "window_height"}
    if all(r.layers for r in runs if r.outer):
        skip.add("wall_thickness")
    if all(r.layers for r in runs if not r.outer):
        skip.add("partition_thickness")
    assumed = [
        Assumed(key, label, levels[key])
        for key, (_, label) in DEFAULTS.items()
        if getattr(given, key) is None and key not in skip
    ] + assumed

    if "door" in has:
        remarks.append("Dörrarnas mått är hålet i väggen. Med karm blir passagen smalare.")
        low = levels["door_height"] > levels["wall_height"]
        if low:
            raise PlanError("Dörröppningen är högre än väggen.")
    if "window" in has and levels["window_sill"] + levels["window_height"] > levels["wall_height"]:
        raise PlanError("Fönstrets överkant hamnar ovanför väggen.")
    _written(drawing, sx, sy, remarks)
    left = sorted({s.kind for s in drawing.symbols} - {"door", "window", "column"})
    if left:
        words = symbols()
        names = ", ".join(words[k][0] if k in words else k for k in left)
        remarks.append(f"Symbolerna är inte med: {names}.")
    said = given.materials
    for s in solids:
        if s in wall_solids:
            ids = next(r.ids for i, r in enumerate(runs) if s is wall_solids[i])
            s.material = next((said[k] for k in ids if k in said), "")
        else:
            s.material = said.get(s.id, "")
    model = Model(drawing.name, drawing.revision, solids, levels, assumed, remarks)
    _swing(model)
    if any(r.outer and not r.layers for r in runs):
        model.ask = wall_question(drawing)
    for wall, (i, r) in zip(wall_solids, enumerate(runs), strict=True):
        if r.layers:
            at = next(k for k, s in enumerate(solids) if s is wall)
            solids[at : at + 1] = [
                replace(
                    wall,
                    id=f"{wall.id}_{k + 1}",
                    label=f"{wall.label}, {k + 1} {x.name}",
                    outline=_wall_outline(runs, i, k),
                    material=x.name,
                    layer=x,
                )
                for k, x in enumerate(r.layers)
            ]
    if any(r.layers for r in runs):
        remarks.append(
            "Väggens skikt går hela vägen fram till dörrar och fönster. Reglarna är inte "
            "utritade var för sig, och folier och dukar visas 1 mm tjocka."
        )
    remarks.append("Taket är inte med: en planritning säger inget om det.")
    return model


def _swing(model: Model) -> None:
    """Doors that stand in something when they are open as drawn."""
    for i, door in enumerate(model.solids):
        if door.kind != "door":
            continue
        for j, other in enumerate(model.solids):
            if other.kind == "floor" or i == j or (other.kind == "door" and j < i):
                continue
            hit = any(
                z0 < door.z1 and z1 > door.z0 and area(overlap(p, door.outline)) > 100
                for p, z0, z1 in model.pieces(other)
            )
            if hit:
                what = f"dörren {other.id}" if other.kind == "door" else other.label
                model.remarks.append(f"Dörren {door.id} krockar med {what} när den är öppen.")


def _symbol_edges(s: Symbol, mm) -> list[tuple[np.ndarray, np.ndarray]]:
    """The lines of the symbol that can lie in the wall. A door is a quarter
    circle: its leaf may have been placed along the wall instead of its
    threshold, so both are given, the threshold first."""
    paths = [mm(p) for p in symbol_paths(s.kind, s.at, s.size, s.rotation)]
    if s.kind == "door":
        return [(paths[2][0], paths[2][1]), (paths[0][0], paths[0][1])]
    return [(paths[1][0], paths[1][-1])]


def _leaf(s: Symbol, edge: int, mm, height: float) -> Solid:
    """The door as the drawing shows it: open, square to the wall."""
    edges = _symbol_edges(s, mm)
    hinge, shut = edges[edge]
    _, tip = edges[1 - edge]
    width = float(np.linalg.norm(shut - hinge))
    across = (shut - hinge) / width * min(LEAF, width / 4)
    outline = ccw(np.array([hinge, tip, tip + across, hinge + across]))
    return Solid(s.id, s.label or "Dörr", "door", outline, 10.0, height - 10)


def _connected(lines: list[dict]) -> list[_Run]:
    """Each line's walls and openings, joined where they touch. A gap with no
    door or window in it stays a gap."""
    runs = []
    for line in lines:
        run = None
        for start, end, what in sorted(line["spans"], key=lambda s: s[:2]):
            if run is None or start > run.end + JOIN:
                run = _Run([], line["p"], line["u"], start, end, [])
                runs.append(run)
            run.end = max(run.end, end)
            if isinstance(what, Opening):
                run.openings.append(what)
            else:
                run.ids.append(what)
    return [r for r in runs if r.ids]


def _double_lines(runs: list[_Run], remarks: list[str]) -> None:
    for i, a in enumerate(runs):
        for b in runs[i + 1 :]:
            if abs(a.u[0] * b.u[1] - a.u[1] * b.u[0]) > 0.05:
                continue
            off = abs((b.origin - a.origin) @ a.n)
            s = sorted(float((b.at(t) - a.origin) @ a.u) for t in (b.start, b.end))
            shared = min(a.end, s[1]) - max(a.start, s[0])
            if JOIN < off < 400 and shared > 500:
                remarks.append(
                    f"{a.ids[0]} och {b.ids[0]} ligger {off:.0f} mm isär. Är väggen ritad med två "
                    "streck? Modellen räknar varje streck som en egen vägg."
                )


def _texts(drawing: Drawing, mm) -> list[tuple[str, np.ndarray]]:
    """Every text with about where its middle is."""
    out = []
    for e in drawing.elements:
        if e.kind == "text" and e.text and e.points:
            x, y = e.points[0]
            out.append((e.text, mm((x + 0.4 * e.size * len(e.text), y - e.size / 2))))
    return out


def _within(label: str, outline: np.ndarray, walls: list[Solid], remarks: list[str]) -> np.ndarray:
    """The outline without what a wall's thickness takes of it."""
    for w in walls:
        if len(outline) < 3 or area(overlap(outline, w.outline)) < 100:
            continue
        n = np.array([-w.along[1], w.along[0]])
        across = (w.outline - w.origin) @ n
        side = 1 if (outline.mean(0) - w.origin) @ n > across.mean() else -1
        face = across.max() if side > 0 else across.min()
        before = float(np.ptp(outline @ n))
        outline = clip(outline, w.origin + n * face, -n * side)
        after = float(np.ptp(outline @ n)) if len(outline) else 0.0
        # The ends of a thing that runs from wall to wall are no news.
        if 0 < after < before - 1 and after < 0.9 * before:
            remarks.append(
                f"{label}: {before:.0f} mm på ritningen blir {after:.0f} mm innanför väggen."
            )
    return outline


def _fire(label: str, outline: np.ndarray, walls: list[Solid], remarks: list[str]) -> None:
    near = [(gap(outline, w.outline), w.label) for w in walls]
    near = [(max(0, round(d)), name) for d, name in sorted(near) if d < FIRE_REMARK]
    if near:
        where = ", ".join(f"{d} mm från {name}" for d, name in near)
        remarks.append(
            f"{label} står {where}. Kaminens eller spisens egen anvisning säger hur långt "
            "det måste vara till brännbart; det är inte kontrollerat."
        )


def _written(drawing: Drawing, sx: float, sy: float, remarks: list[str]) -> None:
    for dim in drawing.dimensions:
        said = _millimetres(dim)
        d = np.subtract(dim.end, dim.start) * (sx, sy)
        made = float(math.hypot(*d))
        if said and abs(made - said) > max(5, 0.01 * said):
            remarks.append(
                f"Måttet {dim.text} blir {made:.0f} mm i modellen: måtten går inte ihop."
            )
