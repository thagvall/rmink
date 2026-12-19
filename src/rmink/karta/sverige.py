"""Sweden as a map to leaf down in: the country, then ninths of it three times over, down
to pages about 60 km wide. A ring on it asks for a map of that place in detail.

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
from rmink.karta.draw import GREY, ZOOM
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


def level(depth: int) -> int:
    """How :mod:`rmink.karta.draw` draws a page at ``depth``."""
    return 3 + DEPTH - depth


def wanted() -> list[tuple[int, int, int]]:
    """The tiles the pages are drawn from."""
    return sorted({t for code, area in squares().items()
                   for t in covering(area, ZOOM[level(len(code))])})  # fmt: skip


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
                out[props["name"]] = (int(props.get("population") or 0), props["name"], (x, y))
    return list(out.values())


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


def build_overview(tiles: Tiles, name: str, device: DeviceProfile) -> bytes:
    by_code = squares()
    titles = {"": name}
    for code, area in by_code.items():
        if code:
            found = towns(tiles, area, ZOOM[level(len(code))])
            most = [name for _, name, _ in sorted(found, reverse=True)]
            titles[code] = f"{code} {', '.join(most[: 2 if len(code) < DEPTH else 1])}".strip()
    refs = [PageRef(kind=f"niva{len(c)}", key=f"s{c}", title=titles[c], tab="karta",
                    level=len(c) + 1) for c in by_code]  # fmt: skip
    refs.append(PageRef(kind="hjalp", key="hjalp", title="Så gör du", tab="hjalp", level=1))
    doc = pymupdf.open()
    tabs = [Tab("Sverige", "karta", "s"), Tab("Hjälp", "hjalp", "hjalp")]
    d = Pages(doc, Layout(pages=refs), *page_size(device), tabs, name)
    if d.bottom < TOP + (d.x1 - d.x0) + 120:
        raise KartaError(f"Kartan får inte plats på {device.key}: sidan är för smal eller kort.")
    shown = {}
    for ref, (code, area) in zip(refs, by_code.items(), strict=False):
        depth = len(code)
        d.start(ref)
        box, wide = build._box(d), build._width(area)
        buttons = _buttons(box, code, by_code) if depth < DEPTH else {}
        build._open(d, tiles, area, level(depth), [pymupdf.Rect(r) for r in buttons.values()])
        hint = "Tryck på ett nummer för att gå närmare" if depth < DEPTH else "Rita på kartan"
        up = (titles[code[:-1]], f"s{code[:-1]}") if depth else None
        km = wide / 1000
        km = round(km, -1 if km > 100 else 0)
        d.bar(ref.title, f"{hint} · cirka {km:.0f} km brett", up)
        if depth < DEPTH:
            _grid(d, box, code, buttons)
        build._scale(d, box, wide)
        if depth:
            here = int(code[-1]) - 1
            build._locator(d, d.x1, box[3] + 4, 3, here, [str(n) for n in range(1, 10)],
                           [f"s{code[:-1]}{n}" for n in range(1, 10)])  # fmt: skip
        _legend(d, box[3] + 60, depth)
        d.end(build.CREDIT)
        shown[str(d.index[ref.key])] = {
            "key": ref.key, "title": ref.title, "box": list(box), "area": list(area),
            "depth": depth,
        }  # fmt: skip
    _help(d, refs[-1])
    d.finish_links()
    doc.set_toc([[r.level, plain(r.title), n + 1] for n, r in enumerate(refs)])
    return build._carry(doc, {"kind": KIND, "name": name, "pages": shown})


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


def _legend(d: Pages, y: float, depth: int) -> None:
    d.page.draw_line((d.x0, y), (d.x1, y), width=0.9)
    fetch = ("Hämta en detaljkarta: ringa in platsen. Ringen blir kartans mitt, 4 × 4 km."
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
            "Tryck på ett nummer på kartan. Numren läggs ihop: 247 är ruta 7 i ruta 24.",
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
