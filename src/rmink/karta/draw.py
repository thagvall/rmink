"""A piece of the map drawn on a page, pale enough that ink is the darkest thing on it."""

from __future__ import annotations

import math

import pymupdf

from rmink.karta.places import Place
from rmink.karta.places import layer as layer_of
from rmink.karta.tiles import Tiles
from rmink.pages import DARK, WHITE, W
from rmink.workbook.build import plain

BLACK = (0.0, 0.0, 0.0)
GREY = (0.45, 0.45, 0.45)
VEIL = 0.48  # how much of the map's ink the white over it takes away
OWN_LINE = (1.8, 2.4, 3.0)  # how wide a stretch of one's own is, level by level

GREEN = {"forest", "wood", "park", "nature_reserve", "grass", "meadow", "scrub", "cemetery",
         "golf_course", "pitch", "playground", "garden", "farmland"}  # fmt: skip
KNOWN = {"station": "T", "pharmacy": "Apotek", "hospital": "Sjukhus", "clinic": "Vård",
         "doctors": "Vård", "fire_station": "Brandstation", "police": "Polis", "school": "Skola",
         "supermarket": "Mat", "library": "Bibliotek", "fuel": "Bränsle", "townhall": "Stadshus",
         "kindergarten": "Förskola", "place_of_worship": "Kyrka"}  # fmt: skip
# per level: road kind -> (width, grey, dashes); a kind that is missing is not drawn
ROADS = [
    {"highway": (2.0, 0.0, None), "major_road": (1.3, 0.0, None), "medium_road": (0.7, 0.25, None),
     "minor_road": (0.25, 0.7, None), "rail": (0.7, 0.35, "[4 2] 0")},
    {"highway": (3.0, 0.0, None), "major_road": (2.2, 0.0, None), "medium_road": (1.4, 0.15, None),
     "minor_road": (0.8, 0.4, None), "rail": (1.0, 0.35, "[5 2.5] 0"),
     "ferry": (0.6, 0.5, "[3 3] 0")},
    {"highway": (4.5, 0.0, None), "major_road": (3.6, 0.0, None), "medium_road": (2.6, 0.15, None),
     "minor_road": (1.7, 0.35, None), "path": (0.6, 0.5, "[2 2] 0"), "rail": (1.4, 0.35, "[6 3] 0"),
     "ferry": (0.8, 0.5, "[3 3] 0")},
]  # fmt: skip
# then Sweden, from pages about 60 km wide out to the whole country
ROADS += [
    {"highway": (2.2, 0.0, None), "major_road": (1.1, 0.15, None)},
    {"highway": (1.8, 0.0, None), "major_road": (0.8, 0.25, None)},
    {"highway": (1.3, 0.1, None), "major_road": (0.5, 0.35, None)},
    {"highway": (0.9, 0.2, None)},
]
# and last the towns, on pages about 20 km wide
CITY = len(ROADS)
ROADS.append({"highway": (2.4, 0.0, None), "major_road": (1.3, 0.1, None),
              "medium_road": (0.5, 0.45, None), "rail": (0.6, 0.45, "[4 2] 0")})  # fmt: skip
CASED = ("minor_road", "medium_road", "major_road", "highway")
ZOOM = [14, 15, 15, 10, 8, 7, 6, 12]  # the tiles each level is drawn from
NAMED = [
    (),
    ("highway", "major_road", "medium_road"),
    CASED,
    (),
    (),
    (),
    (),
    (),
]  # roads whose names are written


def _from_afar(layer: str, kind: int, props: dict) -> bool:
    """What of a tile is drawn on the pages of Sweden."""
    what = props.get("kind")
    if layer == "water":
        return kind == 3
    if layer == "roads":
        return what in ("highway", "major_road")
    if layer == "places":
        return what == "locality"
    if layer == "boundaries":
        return what == "country"
    return layer == "landuse" and what == "residential"


def _city(layer: str, kind: int, props: dict) -> bool:
    """What is drawn on the pages of the towns: their parts by name, and more roads."""
    what = props.get("kind")
    if layer == "roads":
        return what in ROADS[CITY]
    if layer == "places":
        return _rank(props) < 4
    if layer == "landuse":
        return what == "residential" or what in GREEN
    return _from_afar(layer, kind, props)


def _rank(props: dict) -> int:
    """Which names go first on the page of a town."""
    detail = props.get("kind_detail")
    if detail == "suburb":
        return 1
    if detail in ("neighbourhood", "quarter"):
        return 3
    if props.get("kind") != "locality" or detail in ("locality", "isolated_dwelling", "hamlet"):
        return 4
    return 2 if detail == "village" else 0


FINE = 0.9  # pt: on the pages of Sweden, two corners nearer than this are one
# where a name may go when its place is taken, in steps from it
ASIDE = [(0, 0), (0, -1), (0, 1), (2, 0), (-2, 0), (2, -1), (-2, 1), (-2, -1), (2, 1), (0, -2),
         (0, 2), (3, 0), (-3, 0), (3, -2), (-3, 2), (-3, -2), (3, 2)]  # fmt: skip
# and on the first page of a map, among its many marks: the nearest gap, if need be smaller
GAPS = sorted(
    ((size, dx, dy) for size in (9.5, 8.5, 7.5) for dx in range(-36, 37, 4)
     for dy in range(-28, 29, 4)),
    key=lambda t: math.hypot(t[1], t[2] * 1.3) + (9.5 - t[0]) * 8,
)  # fmt: skip
SPECK = 3.0  # pt: and a lake smaller than this is left out


def _thin(paths: list, areas: bool) -> list:
    """The same lines with only the corners that show. Tiles have far more than that, and
    the pages of all of Sweden would be too large for the tablet."""
    out = []
    for path in paths:
        if areas:
            xs, ys = [p[0] for p in path], [p[1] for p in path]
            if max(xs) - min(xs) < SPECK and max(ys) - min(ys) < SPECK:
                continue
        kept = [path[0]]
        for x, y in path[1:-1]:
            if abs(x - kept[-1][0]) >= FINE or abs(y - kept[-1][1]) >= FINE:
                kept.append((x, y))
        kept.append(path[-1])
        if not areas or len(kept) > 3:
            out.append([(round(x, 1), round(y, 1)) for x, y in kept])
    return out


def breadth(place: Place, size: float = 4.2) -> float:
    """Half the width of a place's mark: two letters need more room than one."""
    return size * 1.6 if len(layer_of(place.layer).sign) > 1 else size


def sign(c, place: Place, x: float, y: float, size: float = 4.2) -> None:
    """The mark of a place: a triangle for a shelter (hollow when it is limited for now),
    a letter or two in a black box for the rest, white when closed. None looks like what a
    pen draws."""
    letter = layer_of(place.layer).sign
    if letter:
        wide = breadth(place, size)
        c.draw_rect((x - wide, y - size, x + wide, y + size), color=WHITE if place.open else BLACK,
                    fill=BLACK if place.open else WHITE, width=0.8)  # fmt: skip
        big = size * (1.75 if len(letter) == 1 else 1.5)
        at = (x - W(letter, big, True) / 2, y + big * 0.36)
        c.insert_text(at, letter, big, "hebo", WHITE if place.open else BLACK)
        return
    corners = [(x, y - size), (x + size, y + size * 0.8), (x - size, y + size * 0.8)]
    c.draw_polyline([*corners, corners[0], corners[1]], color=WHITE, width=2.6)
    c.shape.draw_polyline([*corners, corners[0]])
    c.shape.finish(color=BLACK, fill=BLACK if place.open else WHITE, width=0.9, closePath=True)


class Map:
    """A piece of the world in a box on a page."""

    def __init__(self, c, tiles: Tiles, box, area, level: int, places=None):
        self.c, self.tiles, self.level = c, tiles, level
        self.far = level > 2  # towns and large roads, no streets
        self.wx0, self.wy0, self.wx1, self.wy1 = area
        self.box = pymupdf.Rect(box)
        self.k = self.box.width / (self.wx1 - self.wx0)
        self.taken: list[pymupdf.Rect] = []  # where a name already stands
        self.laid = places.within(area, level) if places and not self.far else []
        self.layers = places.layers if places else []
        self.lines = [line for line in places.lines if line.crosses(area)] if places else []

    def at(self, wx: float, wy: float) -> tuple[float, float]:
        return self.box.x0 + (wx - self.wx0) * self.k, self.box.y0 + (wy - self.wy0) * self.k

    def _in(self, path) -> bool:
        b = self.box
        xs, ys = [p[0] for p in path], [p[1] for p in path]
        return max(xs) >= b.x0 and min(xs) <= b.x1 and max(ys) >= b.y0 and min(ys) <= b.y1

    def _features(self):
        z = ZOOM[self.level]
        want = _city if self.level == CITY else _from_afar if self.far else None
        n = 1 << z
        for tx in range(int(self.wx0 * n), int(self.wx1 * n) + 1):
            for ty in range(int(self.wy0 * n), int(self.wy1 * n) + 1):
                for name, (extent, items) in self.tiles.layers(z, tx, ty, want).items():
                    for kind, props, paths in items:
                        yield (
                            name,
                            kind,
                            props,
                            [
                                [
                                    self.at((tx + px / extent) / n, (ty + py / extent) / n)
                                    for px, py in p
                                ]
                                for p in paths
                            ],
                        )

    def draw(self) -> None:
        c, level = self.c, self.level
        fills = {"green": [], "water": [], "buildings": []}
        roads: dict[str, list] = {kind: [] for kind in ROADS[level]}
        names: dict[str, list] = {}
        places, known, numbers, borders = [], [], [], []
        for layer, kind, props, paths in self._features():
            what = props.get("kind", "")
            paths = [p for p in paths if self._in(p)]
            if self.far and kind != 1:
                paths = _thin(paths, kind == 3)
            if not paths:
                continue
            if layer == "water" and kind == 3:
                fills["water"].append(paths)
            elif layer == "boundaries":
                if kind == 2 and what == "country":
                    borders += paths
            elif self.far and layer == "landuse" and what == "residential":
                fills["buildings"].append(paths)
            elif layer == "landuse" and kind == 3 and what in GREEN:
                fills["green"].append(paths)
            elif layer == "buildings" and kind == 3 and level in (1, 2) and what != "address":
                fills["buildings"].append(paths)
            elif (
                layer == "buildings" and kind == 1 and level == 2 and props.get("addr_housenumber")
            ):
                numbers.append((str(props["addr_housenumber"]), paths[0][0]))
            elif layer == "roads" and kind == 2 and what in roads and not props.get("is_tunnel"):
                roads[what] += paths
                if props.get("name") and what in NAMED[level]:
                    names.setdefault(props["name"], []).extend(paths)
            elif layer == "places" and kind == 1 and props.get("name"):
                first = (props.get("min_zoom", 99), 0)
                if not self.far or level == CITY:
                    # many parts have no figure: they go as if they were of middling size
                    first = (_rank(props), -int(props.get("population") or 5000))
                places.append((first, props["name"], paths[0][0]))
            elif layer == "pois" and kind == 1 and level == 2 and props.get("name"):
                if what in KNOWN or what == "park":
                    known.append((what, props["name"], paths[0][0]))
        # areas: each feature is filled on its own, so that the rims the tiles share
        # do not cancel each other out
        for key, grey in (
            ("green", 0.92),
            ("water", 0.78),
            ("buildings", 0.62 if level == 2 else 0.7),
        ):
            for rings in fills[key]:
                for ring in rings:
                    c.shape.draw_polyline([pymupdf.Point(p) for p in ring])
                c.shape.finish(color=None, fill=(grey,) * 3, even_odd=True, closePath=True)
        order = ("path", "ferry", "rail", "minor_road", "medium_road", "major_road", "highway")
        for casing in (True, False):
            for kind in order:
                if kind not in roads or not roads[kind] or (casing and kind not in CASED):
                    continue
                width, grey, dashes = ROADS[level][kind]
                if casing and (level == 0 or self.far or width < 1.5):
                    continue
                for p in roads[kind]:
                    c.shape.draw_polyline([pymupdf.Point(q) for q in p])
                if casing:  # a road is a white band between two lines once there is room
                    c.shape.finish(
                        color=(grey,) * 3, width=width, closePath=False, lineJoin=1, lineCap=1
                    )
                    for p in roads[kind]:
                        c.shape.draw_polyline([pymupdf.Point(q) for q in p])
                    c.shape.finish(
                        color=WHITE, width=width - 0.9, closePath=False, lineJoin=1, lineCap=1
                    )
                elif width < 1.5 or level == 0 or self.far:
                    c.shape.finish(color=(grey,) * 3, width=width, dashes=dashes, closePath=False,
                                   lineJoin=1, lineCap=1)  # fmt: skip
                else:
                    c.shape.finish(color=None, width=0)
        for p in borders:
            c.shape.draw_polyline([pymupdf.Point(q) for q in p])
            c.shape.finish(color=BLACK, width=1.4, dashes="[7 3 2 3] 0", closePath=False)
        self._frame()
        marks = self._marks()
        for name, paths in sorted(names.items(), key=lambda kv: -sum(map(_length, kv[1]))):
            self._street(name, paths)
        seen: set[str] = set()
        centre = self.box.x0 + self.box.width / 2, self.box.y0 + self.box.height / 2
        if level == CITY:  # the parts nearest the middle of the largest town go first
            centre = min(places, default=((0, 0), "", centre), key=lambda p: p[0])[2]
        for first, name, (x, y) in sorted(
            places,
            key=lambda p: (p[0], 0 if self.far and level != CITY else math.dist(p[2], centre)),
        ):
            if name in seen:
                continue
            seen.add(name)
            if self.far and (level != CITY or first[0] in (0, 2)):
                self._name(x + 5, y + 2.8, name, 8.5, bold=True, align="left", mark=(x, y, ""))
                continue
            large = first[0] < 2  # a town or a large part of one: moves aside to have its name
            if level == CITY:
                size, bold = 7.5 if large else 6.5, large
                tries = [(size, dx * 8, dy * 8) for dx, dy in (ASIDE if large else ASIDE[:1])]
            elif level == 0 and large:
                tries, bold = GAPS, True
            else:
                tries, bold = [((9.5, 10.5, 12)[level], 0, 0)], True
            for size, dx, dy in tries:
                if self._name(x + dx, y + dy, name, size, bold=bold, color=DARK):
                    break
        for p, x, y in marks:
            number = p.room and not layer_of(p.layer).sign
            text = str(p.room) if number else p.name
            if text and level and (not number or level == 2):
                self._name(
                    x + breadth(p) + 2.8, y + 2.3, text, 6.0 if number else 6.5, align="left"
                )
        shown = {kind for name in self.layers for kind in layer_of(name).kinds}
        for what, name, (x, y) in known:
            if name in seen or what in shown:
                continue
            seen.add(name)
            text = (
                name if what == "park" else f"{KNOWN[what]}: {name}" if what != "station" else name
            )
            self._name(x + 5, y + 2.5, text, 6.5, color=BLACK, align="left", mark=(x, y, what))
        if level == 2:
            for text, (x, y) in numbers:
                self._name(x, y + 2, text, 4.5, color=GREY, halo=False)

    def _marks(self) -> list[tuple[Place, float, float]]:
        """The places laid out on the map. One that would cover another is left out, except
        shelters, which may stand close, and one's own on the pages close by."""
        out = []

        def first(p: Place) -> tuple:
            return not p.own, layer_of(p.layer).level, not layer_of(p.layer).sign

        kept = len(self.taken)
        for p in sorted(self.laid, key=first):
            x, y = self.at(p.x, p.y)
            letter = bool(layer_of(p.layer).sign)
            s = 4.2 if letter else 3.2 if self.level < 2 else 4.0
            w = breadth(p, s)
            rect = pymupdf.Rect(x - w, y - s, x + w, y + s)
            if not (self.box + (w, s, -w, -s)).contains(pymupdf.Point(x, y)):
                continue
            covers = any(rect.intersects(t) for t in self.taken)
            if covers and letter and not (p.own and self.level == 2):
                continue
            if any(rect.intersects(t) for t in self.taken[:kept]):
                continue  # it would lie under a button, and is seen closer by
            out.append((p, x, y, s))
            self.taken.append(rect)
        for p, x, y, s in reversed(out):  # so that no triangle hides a letter
            sign(self.c, p, x, y, s)
        return [(p, x, y) for p, x, y, _ in out]

    def _frame(self) -> None:
        """A veil over the map but not its names, what was drawn outside the box
        covered, then the box's edge."""
        self.c.shape.draw_rect(self.box)
        self.c.shape.finish(color=None, fill=WHITE, fill_opacity=VEIL)
        # one's own stretches: over the veil, and cut off by what covers the rim. Dashed, so
        # that they do not look like what a pen draws.
        wide = OWN_LINE[min(self.level, 2)] if not self.far else OWN_LINE[0]
        for line in self.lines:
            pts = [pymupdf.Point(self.at(*p)) for p in line.points]
            for color, width, dashes in ((WHITE, wide + 2.4, None), (BLACK, wide, "[7 3] 0")):
                self.c.shape.draw_polyline(pts)
                self.c.shape.finish(color=color, width=width, dashes=dashes, closePath=False,
                                    lineJoin=1, lineCap=0)  # fmt: skip
        b, pad = self.box, 600
        for r in (
            (b.x0 - pad, b.y0 - pad, b.x0, b.y1 + pad),
            (b.x1, b.y0 - pad, b.x1 + pad, b.y1 + pad),
            (b.x0, b.y0 - pad, b.x1, b.y0),
            (b.x0, b.y1, b.x1, b.y1 + pad),
        ):
            self.c.draw_rect(r, color=None, fill=WHITE)
        self.c.draw_rect(b, color=BLACK, width=0.8)

    def _free(self, rect: pymupdf.Rect, pad: float = 2.0) -> bool:
        b = self.box
        if rect.x0 < b.x0 + 2 or rect.x1 > b.x1 - 2 or rect.y0 < b.y0 + 2 or rect.y1 > b.y1 - 2:
            return False
        grown = rect + (-pad, -pad, pad, pad)
        return not any(grown.intersects(t) for t in self.taken)

    def _write(self, x, y, text, size, bold=False, color=BLACK, angle=0.0, halo=True) -> None:
        font = "hebo" if bold else "helv"
        morph = (pymupdf.Point(x, y), pymupdf.Matrix(angle)) if angle else None
        if halo:
            self.c.shape.insert_text(
                (x, y), text, fontsize=size, fontname=font, color=WHITE, fill=WHITE,
                render_mode=2, border_width=0.32, morph=morph,
            )  # fmt: skip
        self.c.shape.insert_text(
            (x, y), text, fontsize=size, fontname=font, color=color, morph=morph
        )

    def _name(
        self, x, y, text, size, bold=False, color=BLACK, align="center", mark=None, halo=True
    ):
        text = plain(text)
        wide = W(text, size, bold)
        x0 = x - wide / 2 if align == "center" else x
        rect = pymupdf.Rect(x0, y - size * 0.8, x0 + wide, y + size * 0.25)
        if mark:
            rect |= pymupdf.Rect(mark[0] - 3, mark[1] - 3, mark[0] + 3, mark[1] + 3)
        if not self._free(rect, 1.0 if size < 9 or self.level == CITY else 2.0):
            return False
        self.taken.append(rect)
        if mark:
            mx, my, what = mark
            if what == "station":
                self.c.draw_rect(
                    (mx - 3, my - 3, mx + 3, my + 3), color=BLACK, fill=BLACK, width=0.5
                )
            elif what != "park":
                self.c.draw_circle((mx, my), 2.4, color=BLACK, fill=WHITE, width=1.0)
        self._write(x0, y, text, size, bold, color, halo=halo)
        return True

    def _street(self, name: str, paths: list) -> None:
        """A street's name along its longest stretch on the map, and again far along it."""
        size = 6.5 if self.level == 1 else 7.0
        text = plain(name)
        wide = W(text, size)
        placed: list[tuple[float, float]] = []
        for path in sorted(paths, key=_length, reverse=True)[:6]:
            if _length(path) < wide + 8 or len(placed) >= (1 if self.level == 1 else 2):
                break
            (x, y), angle = _middle(path)
            if any(math.hypot(x - px, y - py) < 150 for px, py in placed):
                continue
            if abs(angle) > 90:
                angle += 180 if angle < 0 else -180
            a = math.radians(angle)
            # the text starts half its width back along the street, and stands a little above it
            sx = x - math.cos(a) * wide / 2 + math.sin(a) * size * 0.33
            sy = y + math.sin(a) * wide / 2 + math.cos(a) * size * 0.33
            dx, dy = abs(math.cos(a)) * wide / 2 + size, abs(math.sin(a)) * wide / 2 + size
            rect = pymupdf.Rect(x - dx, y - dy, x + dx, y + dy)
            if not self._free(rect, 1.0):
                continue
            self.taken.append(pymupdf.Rect(x - dx * 0.8, y - dy * 0.8, x + dx * 0.8, y + dy * 0.8))
            placed.append((x, y))
            self._write(sx, sy, text, size, angle=angle)


def _length(path) -> float:
    return sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))


def _middle(path) -> tuple[tuple[float, float], float]:
    """The point half way along ``path`` and the way it runs there, in degrees (up is positive)."""
    half, walked = _length(path) / 2, 0.0
    for a, b in zip(path, path[1:], strict=False):
        step = math.dist(a, b)
        if walked + step >= half and step:
            t = (half - walked) / step
            return (
                (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t),
                math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0])),
            )
        walked += step
    return path[0], 0.0
