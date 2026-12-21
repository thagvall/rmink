"""Places laid out on a map from the start: shelters, care, food, water.

A theme names its layers (``lager``). Most of them are in the map file already, which is
OpenStreetMap data. The shelters come from the authority's own open register, asked for
the ground of one map at a time, and are kept beside the map file: after that they need
no net.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from rmink.karta.streets import Streets, length
from rmink.karta.tiles import EARTH, KartaError, Tiles, lonlat, world

ENV = "RMINK_SKYDDSRUM_SOURCE"  # another register: a URL, or a GeoJSON file
SOURCE = "https://inspire.mcf.se/skyddsrum/ogc/features/v1/collections/US_civilProtectionSite/items"
OWNER = "Myndigheten för civilt försvar"
SHELTER = "skyddsrum"
OPEN = 3  # the status of a shelter in use; 7 is one with a limitation for now
PART = 1000  # shelters asked for at a time
WIDEST = 40.0  # km: no shelters are fetched for more ground than this
TRIES = 3
TIMEOUT = 30
REACH = 2500.0  # metres as the crow flies: what is farther away is not near
ZOOM = 15


@dataclass(frozen=True)
class Layer:
    name: str  # in the legend
    one: str  # in a sentence
    sign: str  # the letter in its mark; none is the shelters' triangle
    kinds: tuple[str, ...]  # in the map file
    level: int  # the first level it is drawn on: 0 the whole map, 1 a ninth, 2 close by
    own: bool = False  # from a sheet of one's own


LAYERS = {
    SHELTER: Layer("Skyddsrum", "skyddsrum", "", (), 1),
    "sjukvard": Layer("Sjukvård", "sjukvård", "S", ("hospital", "clinic", "doctors"), 1),
    "apotek": Layer("Apotek", "apotek", "A", ("pharmacy",), 1),
    "mat": Layer("Mat", "matbutik", "M", ("supermarket",), 1),
    "vatten": Layer("Vatten", "dricksvatten", "V", ("drinking_water", "water_point"), 1),
    "polis": Layer("Polis", "polis", "P", ("police",), 0),
    "brand": Layer("Brandstation", "brandstation", "B", ("fire_station",), 0),
    # what a home is near; the letters are those of the list to start from (own.OTHERS)
    "skola": Layer("Skola", "skola", "K", ("school",), 1),
    "forskola": Layer("Förskola", "förskola", "Ö", ("kindergarten",), 1),
    "station": Layer("Station", "station", "T", ("station",), 1),
    "bibliotek": Layer("Bibliotek", "bibliotek", "L", ("library",), 1),
}


OWN = "egen"


def own_layer(name: str, sign: str) -> str:
    """The key of a layer from a sheet: all there is to know about it, so that it can be
    drawn from what an answer has kept."""
    return f"{OWN}:{sign}:{name}"


def layer(key: str) -> Layer:
    if key.startswith(f"{OWN}:"):
        _, sign, name = key.split(":", 2)
        return Layer(name, name.lower(), sign, (), 0, own=True)
    return LAYERS[key]


@dataclass
class Place:
    layer: str
    x: float  # Web Mercator, 0 to 1
    y: float
    name: str = ""
    room: int = 0  # how many a shelter is for
    open: bool = True
    own: bool = False  # from a sheet of one's own


@dataclass
class Line:
    """A stretch of one's own on the ground, such as the course of a race."""

    name: str
    points: list[tuple[float, float]]  # Web Mercator, 0 to 1

    @property
    def metres(self) -> float:
        far = 0.0
        for (ax, ay), (bx, by) in zip(self.points, self.points[1:], strict=False):
            wide = EARTH * math.cos(math.radians(lonlat(ax, (ay + by) / 2)[1]))
            far += math.hypot(bx - ax, by - ay) * wide
        return far

    def crosses(self, area) -> bool:
        """Whether any of it may lie on this ground: a stretch of it is within the corners
        of ``area`` grown by itself."""
        x0, y0, x1, y1 = area
        for (ax, ay), (bx, by) in zip(self.points, self.points[1:], strict=False):
            if max(ax, bx) >= x0 and min(ax, bx) <= x1 and max(ay, by) >= y0 and min(ay, by) <= y1:
                return True
        return False


@dataclass
class Places:
    """What is laid out on a map."""

    layers: list[str] = field(default_factory=list)
    every: list[Place] = field(default_factory=list)
    date: str = ""  # of the register of shelters
    lines: list[Line] = field(default_factory=list)  # one's own, drawn on every page

    def within(self, area, level: int) -> list[Place]:
        x0, y0, x1, y1 = area
        return [p for p in self.every if layer(p.layer).level <= level
                and x0 <= p.x <= x1 and y0 <= p.y <= y1]  # fmt: skip

    @property
    def own(self) -> bool:
        return any(p.own for p in self.every) or bool(self.lines)

    @property
    def credit(self) -> str:
        return f"Skyddsrum: MCF {self.date}." if self.date else ""


# --- where they come from ------------------------------------------------------------------


def pois(tiles: Tiles, area, kinds) -> list[tuple[str, str, tuple[float, float]]]:
    """The places of these kinds in the map file: kind, name and where (0 to 1)."""

    def wanted(layer: str, kind: int, props: dict) -> bool:
        return layer == "pois" and kind == 1 and props.get("kind") in kinds

    n, out = 1 << ZOOM, []
    for tx in range(int(area[0] * n), int(area[2] * n) + 1):
        for ty in range(int(area[1] * n), int(area[3] * n) + 1):
            extent, items = tiles.layers(ZOOM, tx, ty, wanted).get("pois", (4096, []))
            for _, props, paths in items:
                px, py = paths[0][0]
                if 0 <= px < extent and 0 <= py < extent:  # the rim is in the next tile too
                    at = (tx + px / extent) / n, (ty + py / extent) / n
                    out.append((props["kind"], str(props.get("name") or ""), at))
    return out


def from_map(tiles: Tiles, area, layers) -> list[Place]:
    """The places of these layers in the map file."""
    of = {kind: name for name in layers for kind in LAYERS[name].kinds}
    return [Place(of[kind], *at, name) for kind, name, at in pois(tiles, area, of)] if of else []


def _ask(url: str) -> dict:
    ask = urllib.request.Request(
        url, headers={"User-Agent": "rmink (https://github.com/thagvall/rmink)"}
    )
    why = None
    for _ in range(TRIES):
        try:
            with urllib.request.urlopen(ask, timeout=TIMEOUT) as answer:
                return json.load(answer)
        except (OSError, ValueError) as e:  # URLError and HTTPError are OSErrors
            why = e
            if isinstance(e, urllib.error.HTTPError) and e.code < 500:
                break
    raise KartaError(f"Skyddsrummen gick inte att hämta ({why}).")


def fetch_shelters(area, output: Path) -> int:
    """Write the shelters in ``area`` to ``output``; returns how many they are."""
    (west, north), (east, south) = lonlat(*area[:2]), lonlat(*area[2:])
    middle = np.cos(np.radians((north + south) / 2))
    if (east - west) * 111.32 * middle > WIDEST:
        raise KartaError("Kartan är för stor för att visa skyddsrum.")
    source, found = os.environ.get(ENV) or SOURCE, []
    if "://" not in source:
        try:
            found = json.loads(Path(source).expanduser().read_text("utf-8"))["features"]
        except (OSError, ValueError, KeyError) as e:
            raise KartaError(f"Filen med skyddsrum gick inte att läsa: {e}") from e
    else:
        while True:
            query = urllib.parse.urlencode({
                "f": "application/json", "limit": PART, "startIndex": len(found),
                "bbox": f"{west:.5f},{south:.5f},{east:.5f},{north:.5f}",
            })  # fmt: skip
            got = _ask(f"{source}?{query}")
            part = got.get("features") or []
            found += part
            if not part or len(found) >= got.get("numberMatched", 0):
                break
    items, seen, dates = [], set(), []
    for f in found:
        try:
            about, at = f["properties"], f["geometry"]["coordinates"]
            lon, lat = at[0] if isinstance(at[0], list) else at
            number = str(about["name"])
            item = {"nummer": number, "lon": round(float(lon), 6), "lat": round(float(lat), 6),
                    "platser": int(about.get("numberofoccupants") or 0),
                    "fastighet": str(about.get("additionallocationdescription") or ""),
                    "begränsat": int(about.get("status") or OPEN) != OPEN}  # fmt: skip
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if number not in seen and west <= item["lon"] <= east and south <= item["lat"] <= north:
            seen.add(number)
            items.append(item)
            dates.append(str(about.get("beginlifespanversion") or ""))
    if found and not items and "://" in source:
        raise KartaError("Registret över skyddsrum har bytt form och gick inte att läsa.")
    day = max(dates, default="")
    day = f"{day[:4]}-{day[4:6]}-{day[6:8]}" if len(day) == 8 and day.isdigit() else ""
    output.parent.mkdir(parents=True, exist_ok=True)
    new = output.with_suffix(".del")
    kept = {"källa": OWNER, "datum": day or f"{dt.date.today()}", "skyddsrum": items}
    new.write_text(json.dumps(kept, ensure_ascii=False, indent=1), "utf-8")
    new.replace(output)
    return len(items)


def collect(
    tiles: Tiles, area, layers: list[str], shelters: Path | None = None, own: list[Place] = ()
) -> Places:
    """Everything to lay out on the ground of a map. Places of one's own (``own``) are
    there whatever the theme, right after the shelters."""
    out = Places(list(layers), from_map(tiles, area, layers))
    if SHELTER in layers and shelters and Path(shelters).is_file():
        kept = json.loads(Path(shelters).read_text("utf-8"))
        out.date = kept["datum"]
        for s in kept["skyddsrum"]:
            x, y = world(s["lon"], s["lat"])
            out.every.append(Place(SHELTER, x, y, s["fastighet"], s["platser"],
                                   not s["begränsat"]))  # fmt: skip
    if not out.date:
        out.layers = [name for name in out.layers if name != SHELTER]
    out.every += own
    mine = {p.layer for p in own}
    out.layers = [
        *([SHELTER] if SHELTER in mine or SHELTER in out.layers else []),
        *sorted(k for k in mine if layer(k).own),
        *[k for k in out.layers if k != SHELTER],  # in the order the theme has them
        *[k for k in LAYERS if k != SHELTER and k not in out.layers and k in mine],
    ]
    return out


# --- what is near --------------------------------------------------------------------------


def near(tiles: Tiles, places: Places, at, shelters: int = 2) -> list[dict]:
    """The nearest place of each layer, by the way there along the streets; of the
    shelters the ``shelters`` nearest. ``at`` is a place from 0 to 1."""
    lat = lonlat(*at)[1]
    metre = 1 / (EARTH * float(np.cos(np.radians(lat))))
    away = {id(p): float(np.hypot(p.x - at[0], p.y - at[1])) / metre for p in places.every}
    tried: dict[str, list[Place]] = {}
    for name in places.layers:
        close = sorted((p for p in places.every
                        if p.layer == name and p.open and away[id(p)] <= REACH),
                       key=lambda p: away[id(p)])  # fmt: skip
        if close:
            tried[name] = close[: 8 if name == SHELTER else 5]
    if not tried:
        return []
    half = (max(away[id(p)] for some in tried.values() for p in some) * 1.15 + 250) * metre
    st = Streets(tiles, (at[0] - half, at[1] - half, at[0] + half, at[1] + half))
    here, out = st.metres(*at), []
    for name, some in tried.items():
        spots = [st.metres(p.x, p.y) for p in some]
        for i, way in st.nearest(here, spots, shelters if name == SHELTER else 1):
            p = some[i]
            out.append({
                "lager": name, "egen": p.own, "namn": p.name, "platser": p.room,
                "meter": length(way),
                "nära": st.address(spots[i]), "lat": round(lonlat(p.x, p.y)[1], 6),
                "lon": round(float(lonlat(p.x, p.y)[0]), 6),
                "punkter": [st.world(*q) for q in way],
                "gator": st.along(way) if name in (SHELTER, next(iter(tried))) else [],
            })  # fmt: skip
    return out
