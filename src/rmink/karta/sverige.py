"""Sweden as a map to leaf down in: the country, then ninths of it three times over, down
to pages about 60 km wide. Where there is a town it goes on, to pages about 20 km wide
with the names of its parts, and in the large ones to pages of 7 km. A page lists the towns,
to go straight to one. A ring asks for a map of that place in detail.

Only squares that touch the country are pages. Which they are comes from the outline in
``rmink.workbook.data``; the map itself from tiles fetched once.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import pymupdf

from rmink.devices import DeviceProfile
from rmink.karta import build
from rmink.karta.draw import CITY, GREY, ZOOM
from rmink.karta.fetch import covering
from rmink.karta.tiles import EARTH, KartaError, Tiles, lonlat, world
from rmink.pages import TOP, WHITE, Pages, Tab
from rmink.sigurd.model import Layout, PageRef
from rmink.workbook.build import page_size, plain
from rmink.workbook.maps import _inside, sverige

KIND = "sverige"
DEPTH = 3
NEAR = 2  # the depth a ring is placed well enough at to fetch a map
FINEST = 10  # the zoom that has the villages
# Where the pages go on below DEPTH: for towns with so many people, how far out from the
# middle (metres, and metres more times the root of the people), and how many pages at most.
# The largest towns go first: all have to fit in one document.
TOWNS = ((15_000, 3000, 10, 150), (45_000, 1500, 6, 200))
Area = tuple[float, float, float, float]


@lru_cache(maxsize=1)
def outline() -> list[np.ndarray]:
    """Sweden's landskap as rings, in Web Mercator from 0 to 1."""
    s = sverige()
    out = []
    for part in s.landskap.values():
        for ring in part.rings:
            lat = ring[:, 1] / 110.9 + s.lat0
            lon = ring[:, 0] / (111.32 * np.cos(np.radians(lat))) + s.lon0
            out.append(np.array([world(*p) for p in zip(lon, lat, strict=True)]))
    return out


@lru_cache(maxsize=1)
def whole() -> Area:
    """The square round the country, with a little to spare."""
    every = np.concatenate(outline())
    (x0, y0), (x1, y1) = every.min(0), every.max(0)
    half = max(x1 - x0, y1 - y0) / 2 * 1.02
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return cx - half, cy - half, cx + half, cy + half


def touches(area: Area) -> bool:
    """Whether a square has any of the country in it."""
    x0, y0, x1, y1 = area
    gx, gy = np.meshgrid(np.linspace(x0, x1, 9), np.linspace(y0, y1, 9))
    grid = np.column_stack([gx.ravel(), gy.ravel()])
    for ring in outline():
        (a0, b0), (a1, b1) = ring.min(0), ring.max(0)
        if a0 > x1 or a1 < x0 or b0 > y1 or b1 < y0:
            continue
        x, y = ring.T
        if ((x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)).any() or _inside(grid, ring).any():
            return True
    return False


@lru_cache(maxsize=1)
def squares() -> dict[str, Area]:
    """Every page's ground by its number: "" is the country, "24" the fourth ninth of the
    second. In the order the pages come."""
    out: dict[str, Area] = {}

    def add(code: str, area: Area) -> None:
        out[code] = area
        if len(code) < DEPTH:
            for n, part in enumerate(build._split(area, 3), 1):
                if touches(part):
                    add(f"{code}{n}", part)

    add("", whole())
    return out


def closer(tiles: Tiles) -> dict[str, Area]:
    """The pages of the towns: the ninths of the last squares that a town lies on, and for
    the large ones the ninths of those."""
    found = sorted(towns(tiles, whole(), FINEST), reverse=True)
    last = {code: area for code, area in squares().items() if len(code) == DEPTH}
    every: dict[str, Area] = {}
    for least, start, root, most in TOWNS:
        out: dict[str, Area] = {}
        for people, _, (x, y) in (t for t in found if t[0] >= least):
            metre = 1 / (EARTH * math.cos(math.radians(lonlat(x, y)[1])))
            reach = (start + root * math.sqrt(people)) * metre

            def near(a: Area, x=x, y=y, reach=reach) -> bool:
                return math.hypot(max(a[0] - x, 0, x - a[2]), max(a[1] - y, 0, y - a[3])) <= reach

            for code, area in last.items():
                if near(area):
                    for n, a in enumerate(build._split(area, 3), 1):
                        if len(out) < most and near(a) and touches(a):
                            out[f"{code}{n}"] = a
        every |= out
        last = out
    return every


def level(depth: int) -> int:
    """How :mod:`rmink.karta.draw` draws a page at ``depth``."""
    return CITY if depth > DEPTH else 3 + DEPTH - depth


def wanted() -> list[tuple[int, int, int]]:
    """The tiles the pages are drawn from."""
    return sorted({t for code, area in squares().items()
                   for t in covering(area, ZOOM[level(len(code))])})  # fmt: skip


def wanted_closer(tiles: Tiles) -> list[tuple[int, int, int]]:
    """The tiles the pages of the towns are drawn from."""
    return sorted({t for area in closer(tiles).values() for t in covering(area, ZOOM[CITY])})


def bounds() -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = whole()
    (west, north), (east, south) = lonlat(x0, y0), lonlat(x1, y1)
    return west, south, east, north


def towns(tiles: Tiles, area: Area, zoom: int) -> list[tuple[int, str, tuple[float, float]]]:
    """The places in an area: people, name and where."""
    out = {}
    for z, tx, ty in covering(area, zoom):
        extent, items = tiles.layers(z, tx, ty, only_places).get("places", (4096, []))
        for kind, props, paths in items:
            if kind != 1 or not props.get("name"):
                continue
            px, py = paths[0][0]
            x, y = (tx + px / extent) / (1 << z), (ty + py / extent) / (1 << z)
            if area[0] <= x <= area[2] and area[1] <= y <= area[3]:
                people = int(props.get("population") or 0)
                if people >= out.get(props["name"], (0,))[0]:
                    out[props["name"]] = (people, props["name"], (x, y))
    return list(out.values())


def parts(tiles: Tiles, area: Area) -> list[str]:
    """The parts of a town in an area, the one nearest its middle first."""
    cx, cy, out = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2, []
    for z, tx, ty in covering(area, ZOOM[CITY]):
        for _, props, paths in tiles.layers(z, tx, ty).get("places", (4096, []))[1]:
            if props.get("kind_detail") == "suburb" and props.get("name"):
                px, py = paths[0][0]
                x, y = (tx + px / 4096) / (1 << z), (ty + py / 4096) / (1 << z)
                if area[0] <= x <= area[2] and area[1] <= y <= area[3]:
                    out.append((math.hypot(x - cx, y - cy), props["name"]))
    return list(dict.fromkeys(name for _, name in sorted(out)))


def only_places(layer: str, _kind: int, props: dict) -> bool:
    return layer == "places" and props.get("kind") == "locality"


def metres(a, b) -> float:
    """The distance between two places (lon, lat) over the round earth."""
    (la, pa), (lb, pb) = (map(math.radians, p) for p in (a, b))
    h = math.sin((pb - pa) / 2) ** 2 + math.cos(pa) * math.cos(pb) * math.sin((lb - la) / 2) ** 2
    return EARTH / math.pi * math.asin(math.sqrt(h))


def nearest_town(tiles: Tiles, lon: float, lat: float, reach: float = 25_000) -> str:
    x, y = world(lon, lat)
    half = reach / (EARTH * math.cos(math.radians(lat)))
    found = towns(tiles, (x - half, y - half, x + half, y + half), FINEST)
    if not found:
        return ""
    return min(found, key=lambda t: metres(lonlat(*t[2]), (lon, lat)))[1]


def name_of(tiles: Tiles, overview: Tiles | None, lon: float, lat: float) -> str:
    """What to call a map: the town, and the part of it when the middle is not here."""
    x, y = world(lon, lat)
    half = 1500 / (EARTH * math.cos(math.radians(lat)))
    parts = []
    for z, tx, ty in covering((x - half, y - half, x + half, y + half), 15):
        extent, items = tiles.layers(z, tx, ty).get("places", (4096, []))
        for kind, props, paths in items:
            if kind == 1 and props.get("name"):
                px, py = paths[0][0]
                at = lonlat((tx + px / extent) / (1 << z), (ty + py / extent) / (1 << z))
                away, detail = metres(at, (lon, lat)), props.get("kind_detail")
                # a village or a town; "locality" in the detail is any spot with a name
                town = props.get("kind") == "locality" and detail != "locality"
                if away < 1500:
                    parts.append((not town, detail != "suburb", away, props["name"]))
    parts.sort()
    if parts and not parts[0][0]:
        return parts[0][3]
    part = parts[0][3] if parts else ""
    town = nearest_town(overview, lon, lat, 15_000) if overview else ""
    if town and part and part != town:
        return f"{town} {part}"
    return town or part or f"Karta {lat:.3f} {lon:.3f}"


def build_overview(
    tiles: Tiles, name: str, device: DeviceProfile, near: Tiles | None = None
) -> bytes:
    """The document. ``near`` has the tiles of the towns."""
    by_code = dict(sorted((squares() | (closer(tiles) if near else {})).items()))
    titles = {"": name}
    for code, area in by_code.items():
        if code:
            found = towns(tiles, area, min(ZOOM[level(len(code))], FINEST))
            most = [name for _, name, _ in sorted(found, reverse=True)]
            if len(code) > DEPTH + 1:
                most = parts(near, area) or most
            titles[code] = f"{code} {', '.join(most[: 1 if len(code) == DEPTH else 2])}".strip()
    refs = [PageRef(kind=f"niva{len(c)}", key=f"s{c}", title=titles[c], tab="karta",
                    level=len(c) + 1) for c in by_code]  # fmt: skip
    large = _towns_by_page(tiles, by_code) if near else []
    if large:
        refs.append(PageRef(kind="stader", key="stader", title="Städer", tab="stader", level=1))
    refs.append(PageRef(kind="hjalp", key="hjalp", title="Så gör du", tab="hjalp", level=1))
    doc = pymupdf.open()
    tabs = [Tab("Sverige", "karta", "s"), Tab("Hjälp", "hjalp", "hjalp")]
    if large:
        tabs.insert(1, Tab("Städer", "stader", "stader"))
    d = Pages(doc, Layout(pages=refs), *page_size(device), tabs, name)
    if d.bottom < TOP + (d.x1 - d.x0) + 120:
        raise KartaError(f"Kartan får inte plats på {device.key}: sidan är för smal eller kort.")
    shown = {}
    for ref, (code, area) in zip(refs, by_code.items(), strict=False):
        depth = len(code)
        d.start(ref)
        box, wide = build._box(d), build._width(area)
        buttons = _buttons(box, code, by_code)
        build._open(
            d,
            near if depth > DEPTH else tiles,
            area,
            level(depth),
            [pymupdf.Rect(r) for r in buttons.values()],
        )
        hint = "Tryck på ett nummer för att gå närmare" if buttons else "Rita på kartan"
        up = (titles[code[:-1]], f"s{code[:-1]}") if depth else None
        km = wide / 1000
        km = round(km, -1 if km > 100 else 0)
        d.bar(ref.title, f"{hint} · cirka {km:.0f} km brett", up)
        if buttons:
            _grid(d, box, code, buttons)
        build._scale(d, box, wide)
        if depth:
            here = int(code[-1]) - 1
            build._locator(d, d.x1, box[3] + 4, 3, here, [str(n) for n in range(1, 10)],
                           [f"s{code[:-1]}{n}" for n in range(1, 10)])  # fmt: skip
        _legend(d, box[3] + 60, depth, bool(buttons))
        d.end(build.CREDIT)
        shown[str(d.index[ref.key])] = {
            "key": ref.key, "title": ref.title, "box": list(box), "area": list(area),
            "depth": depth, "rutor": 3 if depth else 0,
        }  # fmt: skip
    if large:
        _index(d, refs[-2], large)
    _help(d, refs[-1])
    d.finish_links()
    doc.set_toc([[r.level, plain(r.title), n + 1] for n, r in enumerate(refs)])
    return build._carry(doc, {"kind": KIND, "name": name, "pages": shown})


def _towns_by_page(tiles: Tiles, by_code: dict[str, Area]) -> list[tuple[str, str]]:
    """The towns with pages of their own, by name, and the page about 20 km wide to go to."""
    out = []
    for people, name, (x, y) in sorted(towns(tiles, whole(), FINEST), reverse=True):
        code = next((c for c, a in by_code.items() if len(c) == DEPTH + 1
                     and a[0] <= x <= a[2] and a[1] <= y <= a[3]), None)  # fmt: skip
        if people >= TOWNS[0][0] and code:
            out.append((name, f"s{code}"))
    return out


def _index(d: Pages, ref, large: list[tuple[str, str]]) -> None:
    d.start(ref)
    d.bar(ref.title, "Tryck på en stad för att gå dit")
    cols, high, top = 3, 18.0, TOP + 8
    rows = int((d.bottom - top) / high)
    wide = (d.x1 - d.x0) / cols
    order = str.maketrans("åäöÅÄÖé", "{|}{|}e")
    for n, (name, key) in enumerate(
        sorted(large[: rows * cols], key=lambda t: t[0].lower().translate(order))
    ):
        x, y = d.x0 + n // rows * wide, top + n % rows * high
        d.button((x, y, x + wide - 6, y + high - 3), name, key, size=9, body=True)
    d.end()


def _buttons(box, code: str, by_code: dict[str, Area]) -> dict[int, tuple]:
    """Where the number of each ninth that is a page goes."""
    s = (box[2] - box[0]) / 3
    at = {i: (box[0] + (i - 1) % 3 * s + 3, box[1] + (i - 1) // 3 * s + 3) for i in range(1, 10)}
    return {i: (x, y, x + 24, y + 22) for i, (x, y) in at.items() if f"{code}{i}" in by_code}


def _grid(d: Pages, box, code: str, buttons: dict[int, tuple]) -> None:
    s = (box[2] - box[0]) / 3
    for i in (1, 2):
        for a, b in (
            ((box[0] + i * s, box[1]), (box[0] + i * s, box[3])),
            ((box[0], box[1] + i * s), (box[2], box[1] + i * s)),
        ):
            d.page.draw_line(a, b, color=GREY, width=0.7, dashes="[4 3] 0")
    for i, rect in buttons.items():
        d.page.draw_rect(rect, color=None, fill=WHITE)
        d.button(rect, str(i), f"s{code}{i}", size=11)


def _legend(d: Pages, y: float, depth: int, more: bool) -> None:
    d.page.draw_line((d.x0, y), (d.x1, y), width=0.9)
    fetch = ("Hämta en detaljkarta: gå närmare med ett nummer, eller ringa in platsen här."
             if depth >= NEAR and more else
             "Hämta en detaljkarta: ringa in platsen. Ringen blir kartans mitt, 4 × 4 km."
             if depth >= NEAR else
             "Hämta en detaljkarta: gå närmare först, minst två nummer ned.")  # fmt: skip
    for what, said in (("ring", fetch), ("linje", "Hur långt är det? Dra ett streck. "
                                                  "Du får fågelvägen.")):  # fmt: skip
        y += 20
        build.symbol(d, what, d.x0 + 10, y)
        d.text(d.x0 + 27, y + 3.5, said, 9.5, width=d.x1 - d.x0 - 27)


def _help(d: Pages, ref) -> None:
    d.start(ref)
    d.bar(ref.title, "Från hela landet till din gata")
    y = TOP + 24
    for what, head, lines in (
        ("", "Gå närmare", [
            "Fliken Städer går direkt till en stad.",
            "Tryck på ett nummer på kartan. Numren läggs ihop: 247 är ruta 7 i ruta 24.",
            "I städerna kan du gå ett eller två steg till, ned till stadsdelarna.",
            "Det lilla rutnätet under kartan går åt sidan, knappen överst går uppåt."]),
        ("ring", "Hämta en detaljkarta", [
            "Ringa in en plats. Du får en ny karta i samma mapp, med gator och husnummer,",
            "4 × 4 km runt ringen. Datorn behöver nät medan den hämtar, sedan aldrig mer."]),
        ("linje", "Hur långt är det?", [
            "Dra ett streck mellan två platser. Du får fågelvägen.",
            "Vägar längs gatorna får du på detaljkartorna."]),
    ):  # fmt: skip
        if what:
            build.symbol(d, what, d.x0 + 12, y - 4)
        d.text(d.x0 + 34, y, head, 12, bold=True)
        for line in lines:
            y += 15
            d.text(d.x0 + 34, y, line, 10, width=d.x1 - d.x0 - 34)
        y += 28
    d.end()
