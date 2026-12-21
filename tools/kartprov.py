"""A trial document: a real map of a trygghetspunkt that goes closer when you tap it.

    python tools/kartprov.py                      # output/Karta Kungsholmen.pdf and .rmdoc

Three levels, each a page of its own in the tablet's format:

    the whole area     water, green, the large roads, the names of the districts
    a ninth of it      and the small roads, the buildings, the names of the large streets
    a quarter of that  and paths, every street name, house numbers, places to know of

A dashed grid on a map says where a tap leads; a small grid in the corner goes
sideways, a button goes up. The map is drawn as vectors from the OpenStreetMap
tiles (a PMTiles file) that the trygghetspunkt app ships for its offline map.

This is a trial, not part of rmink: the reader of the tiles is the least that
these files need.
"""

from __future__ import annotations

import gzip
import math
import struct
import sys
from pathlib import Path

import pymupdf

from rmink.devices import get_device
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.pages import DARK, TOP, WHITE, Pages, Tab, W
from rmink.sigurd.model import Layout, PageRef
from rmink.workbook.build import page_size, plain

BLACK = (0.0, 0.0, 0.0)
GREY = (0.45, 0.45, 0.45)

# --- PMTiles version 3 ----------------------------------------------------------------


def _varint(b: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << shift
        if c < 0x80:
            return n, i
        shift += 7


def _directory(raw: bytes) -> list[tuple[int, int, int, int]]:
    b = gzip.decompress(raw)
    n, i = _varint(b, 0)
    ids, runs, lens, offs = [], [], [], []
    last = 0
    for _ in range(n):
        d, i = _varint(b, i)
        last += d
        ids.append(last)
    for _ in range(n):
        v, i = _varint(b, i)
        runs.append(v)
    for _ in range(n):
        v, i = _varint(b, i)
        lens.append(v)
    for k in range(n):
        v, i = _varint(b, i)
        offs.append(offs[k - 1] + lens[k - 1] if v == 0 and k else v - 1)
    return list(zip(ids, runs, lens, offs, strict=True))


def _tile_id(z: int, x: int, y: int) -> int:
    """A tile's place along the Hilbert curve the file is ordered by."""
    d, s = 0, (1 << (z - 1)) if z else 0
    while s > 0:
        rx, ry = (x & s) > 0, (y & s) > 0
        d += s * s * ((3 * rx) ^ ry)
        if not ry:
            if rx:
                x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        s >>= 1
    return sum(4**k for k in range(z)) + d


class Tiles:
    def __init__(self, path: Path):
        self.f = open(path, "rb")  # noqa: SIM115 - kept open while the pages are drawn
        h = self.f.read(127)
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise ValueError(f"{path} är ingen PMTiles-fil av version 3")
        self.root, self.root_len, _, _, self.leaf, _, self.data, _ = struct.unpack("<8Q", h[8:72])
        self.cache: dict[tuple[int, int, int], dict] = {}

    def _read(self, off: int, n: int) -> bytes:
        self.f.seek(off)
        return self.f.read(n)

    def layers(self, z: int, x: int, y: int) -> dict:
        key = (z, x, y)
        if key not in self.cache:
            raw = self._raw(z, x, y)
            self.cache[key] = _layers(raw) if raw else {}
        return self.cache[key]

    def _raw(self, z: int, x: int, y: int) -> bytes | None:
        want = _tile_id(z, x, y)
        off, n = self.root, self.root_len
        for _ in range(4):
            hit = None
            for entry in _directory(self._read(off, n)):
                if entry[0] > want:
                    break
                hit = entry
            if hit is None:
                return None
            tid, run, length, o = hit
            if run == 0:  # a directory further down
                off, n = self.leaf + o, length
            elif want < tid + run:
                return gzip.decompress(self._read(self.data + o, length))
            else:
                return None
        return None


# --- Mapbox vector tiles --------------------------------------------------------------


def _fields(b: bytes):
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        num, wire = key >> 3, key & 7
        if wire == 0:
            v, i = _varint(b, i)
        elif wire == 2:
            n, i = _varint(b, i)
            v = b[i : i + n]
            i += n
        else:
            n = 4 if wire == 5 else 8
            v = b[i : i + n]
            i += n
        yield num, v


def _value(b: bytes):
    for num, v in _fields(b):
        if num == 1:
            return v.decode("utf-8", "replace")
        if num == 2:
            return struct.unpack("<f", v)[0]
        if num == 3:
            return struct.unpack("<d", v)[0]
        if num == 6:
            return (v >> 1) ^ -(v & 1)
        return bool(v) if num == 7 else v
    return None


def _packed(b: bytes) -> list[int]:
    out, i = [], 0
    while i < len(b):
        v, i = _varint(b, i)
        out.append(v)
    return out


def _geometry(cmds: list[int]) -> list[list[tuple[int, int]]]:
    paths, cur, x, y, i = [], [], 0, 0, 0
    while i < len(cmds):
        op, n = cmds[i] & 7, cmds[i] >> 3
        i += 1
        if op == 7:
            if cur:
                cur.append(cur[0])
            continue
        for _ in range(n):
            dx, dy = cmds[i], cmds[i + 1]
            i += 2
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            if op == 1:
                if cur:
                    paths.append(cur)
                cur = []
            cur.append((x, y))
    if cur:
        paths.append(cur)
    return paths


def _layers(tile: bytes) -> dict:
    """By layer name: the extent, and each feature as (type, properties, paths)."""
    out = {}
    for num, layer in _fields(tile):
        if num != 3:
            continue
        name, keys, vals, feats, extent = "", [], [], [], 4096
        for n, v in _fields(layer):
            if n == 1:
                name = v.decode()
            elif n == 2:
                feats.append(v)
            elif n == 3:
                keys.append(v.decode())
            elif n == 4:
                vals.append(_value(v))
            elif n == 5:
                extent = v
        items = []
        for feat in feats:
            tags, kind, geom = [], 0, []
            for n, v in _fields(feat):
                if n == 2:
                    tags = _packed(v)
                elif n == 3:
                    kind = v
                elif n == 4:
                    geom = _packed(v)
            props = {keys[tags[k]]: vals[tags[k + 1]] for k in range(0, len(tags) - 1, 2)}
            items.append((kind, props, _geometry(geom)))
        out[name] = (extent, items)
    return out


# --- the map --------------------------------------------------------------------------


def world(lon: float, lat: float) -> tuple[float, float]:
    """Web Mercator: 0 to 1 both ways, y down."""
    s = math.sin(math.radians(lat))
    return (lon + 180) / 360, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)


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
     "minor_road": (0.8, 0.4, None), "rail": (1.0, 0.35, "[5 2.5] 0"), "ferry": (0.6, 0.5, "[3 3] 0")},
    {"highway": (4.5, 0.0, None), "major_road": (3.6, 0.0, None), "medium_road": (2.6, 0.15, None),
     "minor_road": (1.7, 0.35, None), "path": (0.6, 0.5, "[2 2] 0"), "rail": (1.4, 0.35, "[6 3] 0"),
     "ferry": (0.8, 0.5, "[3 3] 0")},
]  # fmt: skip
CASED = ("minor_road", "medium_road", "major_road", "highway")
ZOOM = [14, 15, 15]  # the tiles each level is drawn from
NAMED = [(), ("highway", "major_road", "medium_road"), CASED]  # roads whose names are written


class Map:
    """A piece of the world in a box on a page."""

    def __init__(self, c, tiles: Tiles, box, area, level: int):
        self.c, self.tiles, self.level = c, tiles, level
        self.wx0, self.wy0, self.wx1, self.wy1 = area
        self.box = pymupdf.Rect(box)
        self.k = self.box.width / (self.wx1 - self.wx0)
        self.taken: list[pymupdf.Rect] = []  # where a name already stands

    def at(self, wx: float, wy: float) -> tuple[float, float]:
        return self.box.x0 + (wx - self.wx0) * self.k, self.box.y0 + (wy - self.wy0) * self.k

    def _in(self, path) -> bool:
        b = self.box
        xs, ys = [p[0] for p in path], [p[1] for p in path]
        return max(xs) >= b.x0 and min(xs) <= b.x1 and max(ys) >= b.y0 and min(ys) <= b.y1

    def _features(self):
        z = ZOOM[self.level]
        n = 1 << z
        for tx in range(int(self.wx0 * n), int(self.wx1 * n) + 1):
            for ty in range(int(self.wy0 * n), int(self.wy1 * n) + 1):
                for name, (extent, items) in self.tiles.layers(z, tx, ty).items():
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
        places, known, numbers = [], [], []
        for layer, kind, props, paths in self._features():
            what = props.get("kind", "")
            paths = [p for p in paths if self._in(p)]
            if not paths:
                continue
            if layer == "water" and kind == 3:
                fills["water"].append(paths)
            elif layer == "landuse" and kind == 3 and what in GREEN:
                fills["green"].append(paths)
            elif layer == "buildings" and kind == 3 and level and what != "address":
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
                places.append((props.get("min_zoom", 99), props["name"], paths[0][0]))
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
                if casing and (level == 0 or width < 1.5):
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
                elif width < 1.5 or level == 0:
                    c.shape.finish(color=(grey,) * 3, width=width, dashes=dashes, closePath=False,
                                   lineJoin=1, lineCap=1)  # fmt: skip
                else:
                    c.shape.finish(color=None, width=0)
        self._frame()
        for name, paths in sorted(names.items(), key=lambda kv: -sum(map(_length, kv[1]))):
            self._street(name, paths)
        seen: set[str] = set()
        for _, name, (x, y) in sorted(places, key=lambda p: p[0]):
            if name not in seen:
                seen.add(name)
                self._name(x, y, name, (9.5, 10.5, 12)[level], bold=True, color=DARK)
        for what, name, (x, y) in known:
            if name in seen:
                continue
            seen.add(name)
            text = (
                name if what == "park" else f"{KNOWN[what]}: {name}" if what != "station" else name
            )
            if self._name(x + 5, y + 2.5, text, 6.5, color=BLACK, align="left", mark=(x, y, what)):
                pass
        if level == 2:
            for text, (x, y) in numbers:
                self._name(x, y + 2, text, 4.5, color=GREY, halo=False)

    def _frame(self) -> None:
        """Cover what was drawn outside the box, then its edge."""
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
            self.c.shape.insert_text((x, y), text, fontsize=size, fontname=font, color=WHITE,
                                     fill=WHITE, render_mode=2, border_width=0.32, morph=morph)  # fmt: skip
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
        if not self._free(rect, 1.0 if size < 6 else 2.0):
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


# --- the document ---------------------------------------------------------------------

KUNGSHOLMEN = {
    "name": "Kungsholmen",
    "tiles": "~/ClaudeProjects/trygghetspunkt/mobile/assets/kungsholmen.pmtiles",
    "centre": (18.022, 59.334),
    "radius_km": 1.9,
    # The app's sample data places these on a grid of its own, not on the ground.
    # The places below are set by hand from the addresses it gives, to the nearest block.
    "markers": [
        ("TP-KNGHLM", "Nod: taket, Fleminggatan", (18.0395, 59.3338)),
        ("Samlingslokal", "Hantverkargatan 12", (18.0470, 59.3287)),
        ("Vattenpost", "Rålambshovsparken", (18.0245, 59.3287)),
        ("Strömavbrott", "Varning: Fridhemsplan", (18.0322, 59.3322)),
    ],
}
ACROSS = [3, 2]  # the area in 3 x 3, each of those in 2 x 2
LEVELS = ["Hela området", "En niondel", "En fjärdedel av den"]
SHOWS = [
    "Vatten, grönt, de stora vägarna och stadsdelarnas namn.",
    "Nu också smågator, hus och namnen på de större gatorna.",
    "Nu också gångvägar, alla gatunamn, husnummer och platser att känna till.",
]


def _split(area, n: int) -> list[tuple]:
    x0, y0, x1, y1 = area
    w, h = (x1 - x0) / n, (y1 - y0) / n
    return [
        (x0 + c * w, y0 + r * h, x0 + (c + 1) * w, y0 + (r + 1) * h)
        for r in range(n)
        for c in range(n)
    ]


def _marker(d: Pages, m: Map, n: int, name: str, pos, big: bool) -> bool:
    x, y = m.at(*world(*pos))
    b = m.box
    if not (b.x0 + 8 < x < b.x1 - 8 and b.y0 + 8 < y < b.y1 - 8):
        return False
    r = 8.0 if big else 6.5
    d.page.draw_circle((x, y), r + 1.5, color=None, fill=WHITE)
    d.page.draw_circle((x, y), r, color=BLACK, fill=BLACK, width=1.0)
    d.text(x, y + r * 0.42, str(n), r * 1.25, bold=True, color=WHITE, align="center")
    if big:
        wide = W(name, 8, True)
        left = x + r + 3 if x + r + wide + 8 < b.x1 else x - r - wide - 7
        d.page.draw_rect(
            (left, y - 6.5, left + wide + 4, y + 5.5), color=BLACK, fill=WHITE, width=0.5
        )
        d.text(left + 2, y + 2.8, name, 8, bold=True)
    return True


def _grid(d: Pages, m: Map, n: int, labels: list[str], keys: list[str]) -> None:
    """A dashed grid over the map: each cell with its label leads to the page ``keys`` says."""
    b = m.box
    w, h = b.width / n, b.height / n
    for i in range(1, n):
        d.page.draw_line(
            (b.x0 + i * w, b.y0), (b.x0 + i * w, b.y1), color=BLACK, width=0.7, dashes="[4 3] 0"
        )
        d.page.draw_line(
            (b.x0, b.y0 + i * h), (b.x1, b.y0 + i * h), color=BLACK, width=0.7, dashes="[4 3] 0"
        )
    for i, (text, key) in enumerate(zip(labels, keys, strict=True)):
        x, y = b.x0 + (i % n) * w, b.y0 + (i // n) * h
        tag = (x + 3, y + 3, x + 19, y + 17)
        d.page.draw_rect(tag, color=BLACK, fill=WHITE, width=0.8)
        d.text(x + 11, y + 13.5, text, 10, bold=True, align="center")
        d.link((x, y, x + w, y + h), key)


def _locator(
    d: Pages, x1: float, y0: float, n: int, here: int, labels: list[str], keys: list[str]
) -> None:
    """A small grid of the pages beside this one, to go sideways."""
    cell = 17.0
    x0 = x1 - n * cell
    for i, (text, key) in enumerate(zip(labels, keys, strict=True)):
        r = pymupdf.Rect(
            x0 + (i % n) * cell,
            y0 + (i // n) * cell,
            x0 + (i % n + 1) * cell,
            y0 + (i // n + 1) * cell,
        )
        d.page.draw_rect(r, color=BLACK, fill=DARK if i == here else WHITE, width=0.6)
        d.text(
            r.x0 + cell / 2,
            r.y1 - 5.5,
            text,
            8,
            bold=i == here,
            color=WHITE if i == here else BLACK,
            align="center",
        )
        if i != here:
            d.link(r, key, body=False)


def build(spec: dict, device_key: str = "rm2") -> tuple[bytes, Layout]:
    device = get_device(device_key)
    width, height = page_size(device)
    tiles = Tiles(Path(spec["tiles"]).expanduser())
    lon, lat = spec["centre"]
    dlat = spec["radius_km"] / 111.32
    dlon = dlat / math.cos(math.radians(lat))
    (wx0, wy0), (wx1, wy1) = world(lon - dlon, lat + dlat), world(lon + dlon, lat - dlat)
    whole = (wx0, wy0, wx1, wy1)
    ninths = _split(whole, ACROSS[0])
    letters = "abcd"
    refs = [
        PageRef(kind="karta", key="karta", title=f"Karta: {spec['name']}", tab="karta", level=1)
    ]
    for i in range(len(ninths)):
        refs.append(
            PageRef(kind="del", key=f"del/{i + 1}", title=f"Del {i + 1}", tab="karta", level=2)
        )
        for j in range(ACROSS[1] ** 2):
            key = f"del/{i + 1}/{letters[j]}"
            refs.append(
                PageRef(kind="narbild", key=key, title=f"Del {i + 1}{letters[j]}", tab="karta")
            )
    layout = Layout(pages=refs)
    doc = pymupdf.open()
    d = Pages(doc, layout, width, height, [Tab("Karta", "karta", "karta")], f"Karta {spec['name']}")
    side = d.x1 - d.x0
    box = (d.x0, TOP + 6, d.x1, TOP + 6 + side)
    km_side = 2 * spec["radius_km"]

    def page(ref: PageRef, area, level: int, up, grid, locator) -> None:
        d.start(ref)
        m = Map(d.page, tiles, box, area, level)
        m.draw()
        d.page.commit()  # the map under everything else on the page
        d.page.shape = d.page.page.new_shape()
        scale = km_side / (ACROSS[0] if level else 1) / (ACROSS[1] if level == 2 else 1)
        d.bar(ref.title, f"{LEVELS[level]} · {scale * 1000:.0f} m från kant till kant", up)
        if grid:
            _grid(d, m, *grid)
        shown = [
            (n, name, said)
            for n, (name, said, pos) in enumerate(spec["markers"], 1)
            if _marker(d, m, n, name, pos, big=level > 0)
        ]
        # a scale bar of a round length
        metres = next(v for v in (1000, 500, 200, 100, 50) if v / (scale * 1000) * side < side / 3)
        bar = metres / (scale * 1000) * side
        y = box[3] + 12
        d.page.draw_line((d.x0, y), (d.x0 + bar, y), color=BLACK, width=1.4)
        for x in (d.x0, d.x0 + bar):
            d.page.draw_line((x, y - 3), (x, y + 3), color=BLACK, width=1.0)
        d.text(d.x0 + bar + 6, y + 3, f"{metres} m" if metres < 1000 else "1 km", 8)
        d.text(d.x0, y + 22, SHOWS[level], 8.5, width=side - (90 if locator else 0))
        if grid:
            d.text(d.x0, y + 34, "Tryck på en ruta för att gå närmare.", 8.5, bold=True)
        if locator:
            _locator(d, d.x1, box[3] + 6, *locator)
        ty = y + 52
        for n, name, said in shown:
            d.page.draw_circle((d.x0 + 6, ty - 3), 6, color=BLACK, fill=BLACK)
            d.text(d.x0 + 6, ty, str(n), 7.5, bold=True, color=WHITE, align="center")
            d.text(d.x0 + 17, ty, name, 9, bold=True)
            d.text(d.x0 + 22 + W(name, 9, True), ty, said, 8, color=GREY)
            ty += 13
        d.end("Kartdata © OpenStreetMap-bidragsgivare. Platserna för markörerna är satta för hand.")

    nine = [str(i + 1) for i in range(len(ninths))]
    nine_keys = [f"del/{i + 1}" for i in range(len(ninths))]
    page(refs[0], whole, 0, None, (ACROSS[0], nine, nine_keys), None)
    for i, area in enumerate(ninths):
        ref = next(r for r in refs if r.key == nine_keys[i])
        quarter_keys = [f"{ref.key}/{letter}" for letter in letters]
        quarter_names = [f"{i + 1}{letter}" for letter in letters]
        page(ref, area, 1, ("Hela området", "karta"), (ACROSS[1], quarter_names, quarter_keys),
             (ACROSS[0], i, nine, nine_keys))  # fmt: skip
        for j, part in enumerate(_split(area, ACROSS[1])):
            sub = next(r for r in refs if r.key == quarter_keys[j])
            page(
                sub,
                part,
                2,
                (f"Del {i + 1}", ref.key),
                None,
                (ACROSS[1], j, quarter_names, quarter_keys),
            )
    d.finish_links()
    doc.set_toc([[r.level, plain(r.title), n + 1] for n, r in enumerate(refs) if r.level])
    return doc.tobytes(garbage=3, deflate=True), layout


def main() -> None:
    spec = KUNGSHOLMEN
    out = Path(__file__).resolve().parents[1] / "output"
    out.mkdir(exist_ok=True)
    pdf, layout = build(spec)
    path = out / f"Karta {spec['name']}.pdf"
    path.write_bytes(pdf)
    device = get_device("rm2")
    uuids = UuidFactory()
    pages = [RmdocPage(b"") for _ in layout.pages]
    write_rmdoc(out / f"Karta {spec['name']}.rmdoc", f"Karta {spec['name']}", pages,
                [str(uuids()) for _ in pages], uuids(), device, str(uuids()), pdf=pdf)  # fmt: skip
    print(f"{path} ({len(layout.pages)} sidor, {len(pdf) / 1e6:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
