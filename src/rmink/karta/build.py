"""The pages of a map document, and of the answers to what was asked on one.

A document carries what it shows (``rmink.karta.json`` inside its PDF): the ground
of every map page, so a stroke read back has a place, and on an answer the labels
of the ways, so a ring round one of them is a choice.
"""

from __future__ import annotations

import dataclasses
import json
import math
from collections.abc import Callable

import numpy as np
import pymupdf

from rmink.devices import DeviceProfile
from rmink.karta.draw import BLACK, GREY, Map, breadth, sign
from rmink.karta.places import OWNER, SHELTER, Place, Places, layer
from rmink.karta.theme import Theme, load
from rmink.karta.tiles import EARTH, KartaError, Tiles, world
from rmink.pages import TOP, WHITE, Pages, Tab, W
from rmink.sigurd.model import Layout, PageRef
from rmink.workbook.build import page_size, plain

EMBEDDED = "rmink.karta.json"
LIGHT = (0.75, 0.75, 0.75)
SCALES = [v * 10**n for n in (5, 4, 3, 2, 1) for v in (5, 2, 1)]  # metres, for the scale bar
WALK = 80.0  # metres a minute
CREDIT = "Kartdata © OpenStreetMap-bidragsgivare."
LETTERS = "abcd"
ROW = 21.0


def say(metres: float) -> str:
    if metres < 7.5:  # nearer than a pen can point
        return "här"
    if metres < 995:
        return f"{round(metres / 5) * 5:.0f} m"
    if metres > 20_000:
        return f"{metres / 1000:.0f} km"
    return f"{metres / 1000:.1f} km".replace(".", ",")


def minutes(metres: float) -> str:
    if metres < 7.5:
        return ""
    return f"{max(1, round(metres / WALK))} min till fots"


def _split(area, n: int) -> list[tuple]:
    x0, y0, x1, y1 = area
    w, h = (x1 - x0) / n, (y1 - y0) / n
    return [(x0 + c * w, y0 + r * h, x0 + (c + 1) * w, y0 + (r + 1) * h)
            for r in range(n) for c in range(n)]  # fmt: skip


def _box(d: Pages) -> tuple[float, float, float, float]:
    return d.x0, TOP + 2, d.x1, TOP + 2 + (d.x1 - d.x0)


def symbol(d: Pages, what: str, x: float, y: float) -> None:
    c = d.page
    if what == "kryss":
        c.draw_line((x - 5, y - 5), (x + 5, y + 5), width=1.5)
        c.draw_line((x + 5, y - 5), (x - 5, y + 5), width=1.5)
    elif what == "ruta":
        c.draw_rect((x - 5.2, y - 5.2, x + 5.2, y + 5.2), width=1.5)
    elif what == "ring":
        c.draw_circle((x, y), 5.6, width=1.5)
    elif what == "pil":
        c.draw_line((x - 8, y), (x + 8, y), width=1.5)
        c.draw_polyline([(x + 3, y - 4.5), (x + 8, y), (x + 3, y + 4.5)], width=1.5)
    else:
        c.draw_line((x - 8, y + 3), (x + 8, y - 3), width=1.5)


def _legend(d: Pages, y: float, theme: Theme) -> None:
    c, x0, x1 = d.page, d.x0, d.x1
    c.draw_line((x0, y), (x1, y), width=0.9)
    cols = (x0, x0 + 132, x0 + 212)
    heads = ("Symbol: vad", "Hur bråttom", "Koder" if theme.koder else "Egna koder")
    for x, head in zip(cols, heads, strict=True):
        d.text(x, y + 11, head, 8, bold=True)
    top = y + 16
    rows = [(s, theme.symbol(s), theme.symboler[s]["text"]) for s in theme.symboler]
    for i, (what, name, said) in enumerate([*rows, ("linje", "Fråga", "hur långt är det?")]):
        yy = top + ROW * i + ROW / 2
        symbol(d, what, x0 + 10, yy)
        d.text(x0 + 25, yy - 0.5, name, 9, bold=True, width=102)
        d.text(x0 + 25, yy + 8, said, 7, color=GREY, width=102)
    for i, name in enumerate(theme.grader):
        yy = top + ROW * i + ROW / 2
        d.text(cols[1], yy + 4, "!" * (i + 1), 12, bold=True)
        d.text(cols[1] + 18, yy + 3, name, 9, width=58)

    def code(x: float, yy: float, text: str) -> None:
        c.draw_rect((x, yy + 3, x + 20, yy + ROW - 2), width=0.8)
        d.text(x + 10, yy + 14.5, text, 9, bold=True, align="center")

    half = (x1 - cols[2]) / 2
    for i, (text, means) in enumerate(theme.koder.items()):
        x, yy = cols[2] + i % 2 * half, top + i // 2 * ROW
        code(x, yy, text)
        d.text(x + 24, yy + 14.5, means, 9, width=half - 27)
    for i, text in enumerate(theme.egna, (len(theme.koder) + 1) // 2):
        yy = top + ROW * i
        code(cols[2], yy, text)
        c.draw_line((cols[2] + 25, yy + ROW - 2), (x1, yy + ROW - 2), color=GREY, width=0.5)


def _scale(d: Pages, box, wide: float) -> None:
    side = box[2] - box[0]
    metres = next((v for v in SCALES if v / wide < 0.25), 10)
    bar, y = metres / wide * side, box[3] + 10
    d.page.draw_line((d.x0, y), (d.x0 + bar, y), width=1.4)
    for x in (d.x0, d.x0 + bar):
        d.page.draw_line((x, y - 3), (x, y + 3), width=1.0)
    d.text(d.x0 + bar + 6, y + 3, f"{metres} m" if metres < 1000 else f"{metres // 1000} km", 8)


def _locator(d: Pages, x1: float, y0: float, n: int, here: int, labels, keys) -> None:
    """A small grid of the pages beside this one, to go sideways."""
    cell = 17.0
    for i, (text, key) in enumerate(zip(labels, keys, strict=True)):
        x, y = x1 - (n - i % n) * cell, y0 + (i // n) * cell
        d.button((x, y, x + cell, y + cell), text, key, here=i == here, size=8)


def _open(d: Pages, tiles: Tiles, area, level: int, keep=(), places=None) -> tuple:
    """The map on the page that was just started, under everything else on it. No name is
    written where ``keep`` says that something else goes."""
    box = _box(d)
    m = Map(d.page, tiles, box, area, level, places)
    m.taken += keep
    m.draw()
    d.page.commit()
    d.page.shape = d.page.page.new_shape()
    return box


def _laid(d: Pages, y: float, places: Places, area, level: int, right: float) -> None:
    """What the places laid out on this page are, on two rows under the map."""
    here = {p.layer for p in places.within(area, level)}
    closed = any(not p.open for p in places.within(area, level))
    items = [(Place(name, 0, 0), layer(name).name) for name in places.layers if name in here]
    items += [(None, f"{line.name} {say(line.metres)}") for line in places.lines
              if line.crosses(area)]  # fmt: skip
    if closed:
        items.append((Place(SHELTER, 0, 0, open=False), "Tomt: stängt eller begränsat"))
    inside = {p.layer for p in places.within(area, 2)}
    late = [layer(n).name.lower() for n in places.layers if n in inside - here]
    x, last = d.x0, y if late else y + 12
    for n, (place, text) in enumerate(items):
        mark = 2 * breadth(place, 4.0) if place else 8.0  # two letters are wider than one
        wide = mark + 5 + W(text, 8) + 10
        if x + wide > right - (0 if y < last else 50):
            if y >= last:
                d.text(x, y, f"+{len(items) - n}, se Hjälp", 8, color=GREY)
                break
            x, y = d.x0, y + 12
        if place is None:  # a stretch of one's own, as it is drawn
            d.page.draw_line((x, y - 2.8), (x + 9, y - 2.8), width=1.8, dashes="[3.5 1.5] 0")
        else:
            sign(d.page, place, x + mark / 2 + 0.5, y - 2.8, 4.0)
        d.text(x + mark + 4, y, text, 8)
        x += wide
    if late:
        said = late[0] if len(late) == 1 else f"{', '.join(late[:-1])} och {late[-1]}"
        d.text(d.x0, last + (12 if items else 0), f"Gå närmare för att se {said}.", 8, color=GREY,
               width=right - d.x0)  # fmt: skip
    elif not items:
        d.text(d.x0, y, "Inga utlagda platser på den här delen.", 8, color=GREY)


def _width(area) -> float:
    """Metres from edge to edge."""
    middle = (area[1] + area[3]) / 2
    lat = math.atan(math.sinh(math.pi * (1 - 2 * middle)))
    return (area[2] - area[0]) * EARTH * math.cos(lat)


def around(lon: float, lat: float, radius_km: float) -> tuple[float, float, float, float]:
    dlat = radius_km / 111.32
    dlon = dlat / math.cos(math.radians(lat))
    return (*world(lon - dlon, lat + dlat), *world(lon + dlon, lat - dlat))


def build_map(
    tiles: Tiles, name: str, device: DeviceProfile, centre=None, radius_km=None,
    theme: Theme | None = None, lay: Callable[[tuple], Places] | None = None,
) -> bytes:  # fmt: skip
    """The whole area, each ninth of it, and each quarter of those, as linked pages.
    ``lay`` gives the places to lay out on the ground it is asked about."""
    theme = theme or load()
    west, south, east, north = tiles.bounds
    lon, lat = centre or ((west + east) / 2, (south + north) / 2)
    if not (west <= lon <= east and south <= lat <= north):
        raise KartaError("Kartans mitt ligger utanför kartfilen.")
    half = min((north - south) / 2 * 111.32,
               (east - west) / 2 * 111.32 * math.cos(math.radians(lat)))  # fmt: skip
    whole = around(lon, lat, radius_km or half)
    places = lay(whole) if lay else Places()
    ninths = _split(whole, 3)
    refs = [PageRef(kind="karta", key="karta", title=name, tab="karta", level=1)]
    for i in range(1, 10):
        refs.append(PageRef(kind="del", key=f"del/{i}", title=f"Del {i}", tab="karta", level=2))
        refs += [PageRef(kind="narbild", key=f"del/{i}/{a}", title=f"Del {i}{a}", tab="karta")
                 for a in LETTERS]  # fmt: skip
    refs.append(PageRef(kind="hjalp", key="hjalp", title="Så gör du", tab="hjalp", level=1))
    doc = pymupdf.open()
    tabs = [Tab("Karta", "karta", "karta"), Tab("Hjälp", "hjalp", "hjalp")]
    d = Pages(doc, Layout(pages=refs), *page_size(device), tabs, name)
    if d.bottom < TOP + (d.x1 - d.x0) + 56 + 16 + 4 * ROW:
        raise KartaError(f"Kartan får inte plats på {device.key}: sidan är för smal eller kort.")
    shown = {}

    def page(ref, area, level, up, grid, locator) -> None:
        d.start(ref)
        n = grid[0] if grid else 0
        box, wide = _box(d), _width(area)
        s = (box[2] - box[0]) / max(n, 1)
        corners = [(box[0] + i % n * s + 3, box[1] + i // n * s + 3) for i in range(n * n)]
        _open(d, tiles, area, level, [pymupdf.Rect(x, y, x + 24, y + 22) for x, y in corners],
              places)  # fmt: skip
        hint = "Rita på kartan" + (", eller tryck på en rutas nummer" if grid else "")
        d.bar(ref.title, f"{hint} · {wide:.0f} m från kant till kant", up)
        if grid:  # only the number is a link: a pen on the map is ink, not a tap
            _, labels, keys = grid
            for i in range(1, n):
                for a, b in (
                    ((box[0] + i * s, box[1]), (box[0] + i * s, box[3])),
                    ((box[0], box[1] + i * s), (box[2], box[1] + i * s)),
                ):
                    d.page.draw_line(a, b, color=GREY, width=0.7, dashes="[4 3] 0")
            for (x, y), text, to in zip(corners, labels, keys, strict=True):
                d.page.draw_rect((x, y, x + 24, y + 22), color=None, fill=WHITE)
                d.button((x, y, x + 24, y + 22), text, to, size=11)
        _scale(d, box, wide)
        if locator:
            _locator(d, d.x1, box[3] + 4, *locator)
        if places.layers or places.lines:
            _laid(d, box[3] + 27, places, area, level, d.x1 - 56 if locator else d.x1)
        _legend(d, box[3] + (56 if level == 1 else 46), theme)
        d.end(f"{CREDIT} {places.credit}".strip() if level else CREDIT)
        shown[str(d.index[ref.key])] = {
            "key": ref.key, "title": ref.title, "box": list(box), "area": list(area),
            "rutor": locator[0] if locator else 0,
        }  # fmt: skip

    by_key = {ref.key: ref for ref in refs}
    nine, nine_keys = [str(i) for i in range(1, 10)], [f"del/{i}" for i in range(1, 10)]
    page(refs[0], whole, 0, None, (3, nine, nine_keys), None)
    for i, area in enumerate(ninths):
        keys, names = [f"{nine_keys[i]}/{a}" for a in LETTERS], [f"{i + 1}{a}" for a in LETTERS]
        page(by_key[nine_keys[i]], area, 1, ("Hela kartan", "karta"), (2, names, keys),
             (3, i, nine, nine_keys))  # fmt: skip
        for j, part in enumerate(_split(area, 2)):
            page(by_key[keys[j]], part, 2, (f"Del {i + 1}", nine_keys[i]), None,
                 (2, j, names, keys))  # fmt: skip
    _help(d, by_key["hjalp"], theme, places)
    d.finish_links()
    doc.set_toc([[r.level, plain(r.title), n + 1] for n, r in enumerate(refs) if r.level])
    return _carry(
        doc,
        {
            "kind": "karta",
            "name": name,
            "pages": shown,
            "tema": dataclasses.asdict(theme),
            "egna": places.own,
        },
    )


def _help(d: Pages, ref, theme: Theme, places: Places) -> None:
    d.start(ref)
    d.bar(ref.title, "Rita på kartan, och få svaret tillbaka som en egen karta")
    y = TOP + 24
    for what, head, lines in (
        ("linje", "Hur långt är det?", [
            "Dra ett rakt streck mellan två punkter.",
            "Du får fågelvägen och två förslag på väg längs gatorna."]),
        ("linje", "Hur lång är min väg?", [
            "Rita vägen längs gatorna, på ett ungefär.",
            "Du får längden på gatorna du följde."]),
        ("ring", "Välj ett förslag", [
            "Ringa in vägens namn på svarets karta.",
            "En ring betyder alltid: jag väljer det här."]),
        *[(s, f"{theme.symbol(s)}: {theme.symboler[s]['text']}", [how]) for s, how in (
            ("kryss", "Sätt ett kryss. Skriv !, !! eller !!! bredvid."),
            ("ruta", "Rita en ruta på platsen. Skriv gärna en kod bredvid."),
            ("pil", "Rita en pil därifrån och dit."))],
    ):  # fmt: skip
        symbol(d, what, d.x0 + 12, y - 4)
        d.text(d.x0 + 34, y, head, 12, bold=True)
        for line in lines:
            y += 15
            d.text(d.x0 + 34, y, line, 10, width=d.x1 - d.x0 - 34)
        y += 28
    d.text(d.x0, y, "Koder", 12, bold=True)
    lines = []
    if theme.koder:
        lines.append("Färdiga: " + ", ".join(f"{k} {v}" for k, v in theme.koder.items()) + ".")
    if theme.egna:
        own = theme.egna[0]
        lines += [f"Skriv i legenden vad en egen kod betyder, till exempel Hem på raden {own}.",
                  f"Skriv sedan {own} på kartan, vid strecket eller symbolen."]  # fmt: skip
    for line in lines:
        y += 15
        d.text(d.x0, y, line, 10, width=d.x1 - d.x0)
    if places.layers:
        y += 26
        d.text(d.x0, y, "Utlagt på kartan", 12, bold=True)
        lines = ["Sätt ett kryss eller en ruta, så får du det närmaste av varje slag."]
        if any(p.own for p in places.every):
            lines.append("En del av platserna kommer från din egen lista.")
        if places.lines:
            lines.append(
                "Den streckade linjen är din egen sträcka: "
                + ", ".join(f"{v.name} {say(v.metres)}" for v in places.lines)
                + "."
            )
        if SHELTER in places.layers:
            lines += ["Siffran vid ett skyddsrum är antalet platser. Ett tomt märke är begränsat.",
                      "Skyddsrummen är låsta i fredstid, och uppgifterna kan ha ändrats.",
                      f"Källa: {OWNER} (MCF), {places.date}."]  # fmt: skip
        for line in lines:
            y += 15
            d.text(d.x0, y, line, 10, width=d.x1 - d.x0)
        x, y = d.x0, y + 20
        marks = [(Place(name, 0, 0), layer(name).name) for name in places.layers]
        for place, text in [*marks, (Place(SHELTER, 0, 0, open=False), "Tomt: stängt")]:
            mark = 2 * breadth(place, 4.6)
            wide = mark + 5.8 + W(text, 9) + 12
            if x + wide > d.x1:
                x, y = d.x0, y + 15
            if y > d.bottom:
                break
            sign(d.page, place, x + mark / 2 + 0.4, y - 3, 4.6)
            d.text(x + mark + 4.8, y, text, 9)
            x += wide
    d.end()


def _carry(doc: pymupdf.Document, what: dict) -> bytes:
    doc.embfile_add(EMBEDDED, json.dumps(what, ensure_ascii=False).encode())
    return doc.tobytes(garbage=3, deflate=True)


# --- the answers --------------------------------------------------------------------------


def _trace(d: Pages, pts, dashes=None, width=3.0) -> None:
    pts = [tuple(map(float, p)) for p in pts]
    d.page.draw_polyline(pts, color=WHITE, width=width + 3)
    d.page.draw_polyline(pts, width=width, dashes=dashes)


def _flag_box(box, x, y, text, size=10.0) -> tuple[float, float, float, float]:
    """Where a label at a point lies when it is kept inside the map."""
    half = W(text, size, True) / 2 + 4
    x = min(max(x, box[0] + half + 3), box[2] - half - 3)
    y = min(max(y, box[1] + 10), box[3] - 10)
    return (x - half, y - 7, x + half, y + 7)


def _beside(box, x, y, far, text, size, taken) -> tuple[float, float]:
    """A spot for the label of a sign at ``x, y`` that covers nothing in ``taken``: ``far`` from
    it (down when positive), or on its other side, beside it, or further out."""
    wide = W(text, size, True) / 2 + 14
    ways = [(0, far), (0, -far), (wide, 0), (-wide, 0)]
    ways += [(dx, k * far) for k in (2, -2, 3, -3, 4, -4) for dx in (0, wide, -wide)]
    for dx, dy in ways:
        lies = pymupdf.Rect(_flag_box(box, x + dx, y + dy, text, size)) + (-1, -1, 1, 1)
        if not any(lies.intersects(t) for t in taken):
            return x + dx, y + dy
    return x, y + far


def _flag(d: Pages, box, x, y, text, size=10.0, dark=False) -> tuple[float, float, float, float]:
    """A label on the map, kept inside it."""
    r = _flag_box(box, x, y, text, size)
    x, y = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    d.page.draw_rect(r, fill=BLACK if dark else WHITE, width=1.0)
    d.text(x, y + size * 0.34, text, size, bold=True, align="center",
           color=WHITE if dark else BLACK)  # fmt: skip
    return r


def _row(d: Pages, y, dash, width, label, metres, said) -> None:
    d.page.draw_line((d.x0, y - 4), (d.x0 + 34, y - 4), width=width, dashes=dash)
    d.text(d.x0 + 44, y, label, 11, bold=True, width=102)
    d.text(d.x0 + 150, y, say(metres), 14, bold=True)
    d.text(d.x0 + 212, y, said, 9.5, color=GREY, width=d.x1 - d.x0 - 212)


DASHES = (None, "[6 3.5] 0")


LIST = 21.0  # a row of the list


def build_answers(tiles: Tiles, title: str, answers: list[dict], records: list[dict],
                  device: DeviceProfile, credit: str = "", unclear: list[str] = (),
                  theme: Theme | None = None, route: dict | None = None) -> bytes:  # fmt: skip
    """First the round through the visits (``route``, from :func:`rmink.karta.read.round_of`)
    when there is one. Then a page for each question (from
    :func:`rmink.karta.read.work_out`), a map with
    every symbol, numbered, and their list, and for each a page with what is near it
    (``närmast``, from rmink.karta.places). Last what was ``unclear``, with the signs to use:
    the theme's, or without one those on the map of Sweden."""
    first = [PageRef(kind="rutt", key="rutt", title="Dagens rutt", tab="", level=1)] * bool(route)
    refs = first + [
        PageRef(kind="svar", key=f"svar/{n}", title=f"Svar {n}: {a['where']}", tab="", level=1)
        for n, a in enumerate(answers, 1)
    ]
    records = sorted(records, key=lambda r: (-len(_grade(r)), r["nr"]))
    width, height = page_size(device)
    doc = pymupdf.open()
    layout = Layout(pages=refs)
    d = Pages(doc, layout, width, height, [], title)
    under = int((d.bottom - _box(d)[3] - 20) / LIST)  # rows that fit under the map
    whole = int((d.bottom - TOP - 8) / LIST)
    lists = [records[:under]] if records else []
    lists += [records[i : i + whole] for i in range(under, len(records), whole)]
    refs += [PageRef(kind="poster", key=f"poster/{n}", title="Utmärkt på kartan", tab="", level=1)
             for n in range(1, len(lists) + 1)]  # fmt: skip
    # what the document itself says about each, for whoever goes on with it
    kept = [{k: [{a: b for a, b in f.items() if a != "punkter"} for f in v] if k == "närmast" else v
             for k, v in r.items()} for r in records]  # fmt: skip
    around_it = [r for r in records if r.get("närmast")]
    refs += [PageRef(kind="nara", key=f"nara/{r['nr']}", title=f"Nära {r['nr']} {r['typ']}",
                     tab="", level=1) for r in around_it]  # fmt: skip
    if unclear:
        refs.append(PageRef(kind="oklart", key="oklart", title="Det här förstod jag inte", tab="",
                            level=1))  # fmt: skip
    d = Pages(doc, Layout(pages=refs), width, height, [], title)
    shown = {}
    if route:
        d.start(refs[0])
        _round(d, tiles, records, route)
        d.end(CREDIT + " Gångtiden är utan tiden för besöken.")
    refs = refs[len(first) :]
    for n, a in enumerate(answers):
        d.start(refs[n])
        shown[str(n)] = _answer(d, tiles, a) | {"key": refs[n].key, "title": refs[n].title}
        d.end(f"{CREDIT} {credit}".strip() if a.get("närmast") else
              CREDIT + " Avstånden gäller till fots.")  # fmt: skip
    for n, part in enumerate(lists):
        d.start(refs[len(answers) + n])
        y = TOP + 8
        if not n:
            y = _overview(d, tiles, records) + 20
        way = any(f["lager"] == SHELTER for r in around_it if (f := _goal(r)))
        d.bar("Utmärkt på kartan", f"{len(records)} {'märke' if len(records) == 1 else 'märken'}."
              + (" Triangeln är skyddsrummet." if way else ""))  # fmt: skip
        for r in part:
            _record(d, y, r)
            y += LIST
        y += 12
        for r in around_it if n == len(lists) - 1 else ():  # how to walk there, if it fits
            if y < d.bottom - 4 and (f := _goal(r)) and f.get("gator"):
                ends = f"Från {r['nr']} till {layer(f['lager']).one}: "
                d.text(d.x0, y, ends + " - ".join(f["gator"]), 9, width=d.x1 - d.x0)
                y += 13
        d.end(f"{CREDIT} {credit}".strip())
    for ref, r in zip(refs[len(answers) + len(lists) :], around_it, strict=False):
        d.start(ref)
        _near(d, tiles, r)
        d.end(f"{CREDIT} {credit}".strip())
    if unclear:
        d.start(refs[-1])
        _unclear(d, unclear, theme)
        d.end()
    carried = {"kind": "svar", "name": title, "pages": shown, "utmärkt": kept}
    if route:
        carried["rutt"] = route | {
            "sträckor": [{k: v for k, v in leg.items() if k != "punkter"}
                         for leg in route["sträckor"]]
        }  # fmt: skip
    return _carry(doc, carried)


def _round(d: Pages, tiles: Tiles, records: list[dict], route: dict) -> None:
    """The round on a map, and under it each stretch with how far it is and the sum."""
    legs, by = route["sträckor"], {r["nr"]: r for r in records}
    stops = [by[legs[0]["från"]], *(by[leg["till"]] for leg in legs)]
    pts = np.array([*(world(r["lon"], r["lat"]) for r in stops),
                    *(p for leg in legs for p in leg["punkter"])])  # fmt: skip
    (x0, y0), (x1, y1) = pts.min(0), pts.max(0)
    metre = 1e-6 / _width((x0, y0, x0 + 1e-6, y0))
    half = max(x1 - x0, y1 - y0, 300 * metre) / 2 * 1.2
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    area = (cx - half, cy - half, cx + half, cy + half)
    box = _open(d, tiles, area, _level(area))
    k = (box[2] - box[0]) / (2 * half)

    def at(p) -> tuple[float, float]:
        return box[0] + (p[0] - area[0]) * k, box[1] + (p[1] - area[1]) * k

    visits = len(stops) - route["start"]
    d.bar("Dagens rutt", f"{visits} besök, {say(route['meter'])}, {minutes(route['meter'])}")
    for leg, a, b in zip(legs, stops[:-1], stops[1:], strict=True):
        here, there = at(world(a["lon"], a["lat"])), at(world(b["lon"], b["lat"]))
        way = [at(p) for p in leg["punkter"]]
        for p, q in ((here, way[0]), (way[-1], there)):
            if math.dist(p, q) > 4:
                _trace(d, [p, q], "[1.5 2.5] 0", 1.6)
        if len(way) > 1:
            _trace(d, way, width=2.6)
    for r in stops:
        _number(d, *at(world(r["lon"], r["lat"])), r)
    _scale(d, box, _width(area))
    y = box[3] + 34
    rows = len(legs) + 1 + ("egen" in route)
    row = min(19.0, (d.bottom - y) / rows)
    most = len(legs) if row >= 9.5 else int((d.bottom - y) / 9.5) - 2 - ("egen" in route)
    row, size = max(row, 9.5), 9.5 if row >= 12 else 8.0
    for n, leg in enumerate(legs[:most]):
        a, b = by[leg["från"]], by[leg["till"]]
        first = "Start" if route["start"] and not n else str(a["nr"])
        d.text(d.x0, y, f"{first} till {b['nr']}", size, bold=True)
        d.text(d.x0 + 62, y, say(leg["meter"]), size, bold=True)
        d.text(d.x0 + 106, y, minutes(leg["meter"]), size - 1, color=GREY)
        told = ", ".join(v for v in (b.get("text", "").strip("! "), b["nära"]) if v)
        d.text(d.x0 + 186, y, told, size - 0.5, width=d.x1 - d.x0 - 186)
        y += row
    if most < len(legs):
        d.text(d.x0, y, f"Och {len(legs) - most} sträckor till.", size, color=GREY)
        y += row
    d.page.draw_line((d.x0, y - row + 4), (d.x1, y - row + 4), color=LIGHT, width=0.5)
    d.text(d.x0, y, "Summa", size + 1, bold=True)
    d.text(d.x0 + 62, y, say(route["meter"]), size + 1, bold=True)
    d.text(d.x0 + 106, y, minutes(route["meter"]), size, color=GREY)
    if mine := route.get("egen"):
        more = mine["meter"] - route["meter"]
        said = " - ".join("Start" if route["start"] and not n else str(nr)
                          for n, nr in enumerate(mine["ordning"]))  # fmt: skip
        d.text(d.x0, y + row, f"Din ordning ({said}): {say(mine['meter'])}, "
               f"{say(more)} längre." if more >= 7.5 else
               f"Din ordning ({said}) är lika lång.", size, width=d.x1 - d.x0)  # fmt: skip


def _unclear(d: Pages, said: list[str], theme: Theme | None) -> None:
    d.bar(d.ref.title, "Rita om det på kartan, så kommer ett nytt ärende")
    y = TOP + 18
    for line in said[:12]:
        d.page.draw_circle((d.x0 + 3, y - 3.5), 1.6, fill=BLACK)
        d.text(d.x0 + 12, y, line, 10.5, width=d.x1 - d.x0 - 12)
        y += 18
    y += 16
    d.text(d.x0, y, "Tecken som går att använda", 12, bold=True)
    signs = [("ring", "Ring: hämta en detaljkarta där"), ("linje", "Streck: hur långt är det?")]
    if theme:
        signs = [(s, f"{theme.symbol(s)}: {theme.symboler[s]['text']}") for s in theme.symboler]
        signs.append(("linje", "Fråga: hur långt är det?"))
    for what, text in signs:
        y += 24
        symbol(d, what, d.x0 + 12, y - 4)
        d.text(d.x0 + 34, y, text, 10.5)


def with_question(answers: bytes, master: bytes, pages: list, what: str) -> bytes:
    """The answers with the pages that were drawn on before them, as they were printed:
    with the ink put back on them, question and answer are one document."""
    doc, source = pymupdf.open("pdf", answers), pymupdf.open("pdf", master)
    carried = json.loads(doc.embfile_get(EMBEDDED))
    for n, page in enumerate(pages):
        doc.insert_pdf(source, from_page=page.number, to_page=page.number, start_at=n,
                       links=False, annots=False)  # fmt: skip
    more = len(pages)
    for n, page in enumerate(pages):
        p = doc[n]
        x0, _, x1, y1 = page.box
        wide = p.rect.width
        # what leads nowhere here goes: the bar along the top, the tabs, the small grid
        for rect in ((0, 0, wide, TOP - 3), (x1 + 1, 0, wide, p.rect.height)):
            p.draw_rect(pymupdf.Rect(rect), color=None, fill=WHITE)
        if cells := page.info.get("rutor"):
            side = cells * 17 + 1
            p.draw_rect((x1 - side, y1 + 3, x1 + 1, y1 + 3.6 + side), color=None, fill=WHITE)
        p.insert_text((x0, 24), plain(f"Din fråga: {page.title}"), fontname="hebo", fontsize=13)
        p.insert_text((x0, 37), plain(what), fontname="helv", fontsize=7.5, color=GREY)
        button = pymupdf.Rect(x1 - 78, 12, x1, 32)
        p.draw_rect(button, color=BLACK, width=0.6)
        p.insert_text((x1 - 70, 25.5), "Visa svaret", fontname="helv", fontsize=9.5)
        p.insert_link({"kind": pymupdf.LINK_GOTO, "from": button, "page": more,
                       "to": pymupdf.Point(0, 0)})  # fmt: skip
    carried["pages"] = {str(int(n) + more): v for n, v in carried["pages"].items()}
    carried["frågor"] = [p.title for p in pages]
    doc.embfile_del(EMBEDDED)
    doc.embfile_add(EMBEDDED, json.dumps(carried, ensure_ascii=False).encode())
    return doc.tobytes(garbage=3, deflate=True)


def _grade(r: dict) -> str:
    """The exclamation marks written at a symbol."""
    return "!" * min(r.get("text", "").count("!"), 3)


def _number(d: Pages, x: float, y: float, r: dict) -> None:
    d.page.draw_circle((x, y), 8.2, color=None, fill=WHITE)
    d.page.draw_circle((x, y), 7, fill=BLACK, width=1.1)
    d.text(x, y + 2.8, str(r["nr"]), 8 if r["nr"] < 100 else 6.5, bold=True, align="center",
           color=WHITE)  # fmt: skip


def _overview(d: Pages, tiles: Tiles, records: list[dict]) -> float:
    """The map round all the symbols, with the shelter nearest each and the way there from
    it; returns where it ends."""
    shelters = [(r, f) for r in records if (f := _goal(r))]
    pts = [world(r["lon"], r["lat"]) for r in records]
    pts += [world(*r["från"]) for r in records if "från" in r]
    pts += [world(f["lon"], f["lat"]) for _, f in shelters]
    pts += [p for _, f in shelters for p in f.get("punkter", ())]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    metre = 1e-6 / _width((cx, cy, cx + 1e-6, cy))
    half = max(max(xs) - min(xs), max(ys) - min(ys), 360 * metre) / 2 * 1.2
    area = (cx - half, cy - half, cx + half, cy + half)
    box = _open(d, tiles, area, _level(area))
    k = (box[2] - box[0]) / (2 * half)

    def at(p) -> tuple[float, float]:
        return box[0] + (p[0] - area[0]) * k, box[1] + (p[1] - area[1]) * k

    taken: list[tuple[float, float]] = []
    flags = [pymupdf.Rect(x - 7, y - 7, x + 7, y + 7)
             for x, y in {at(world(f["lon"], f["lat"])) for _, f in shelters}]  # fmt: skip
    for r, f in shelters:
        if f.get("punkter"):
            _walk(d, at, at(world(r["lon"], r["lat"])), f, width=2.4)
    for r, f in shelters:
        x, y = at(world(f["lon"], f["lat"]))
        if (x, y) in taken:
            continue
        taken.append((x, y))
        sign(d.page, Place(f["lager"], 0, 0), x, y, 5.5)
        if f.get("punkter"):
            text, far = say(f["meter"]), 15 if y > at(world(r["lon"], r["lat"]))[1] else -15
            flag = _flag(d, box, *_beside(box, x, y, far, text, 9, flags), text, 9, dark=True)
            flags.append(pymupdf.Rect(flag))
            taken.append(((flag[0] + flag[2]) / 2, (flag[1] + flag[3]) / 2))
    for r in records:
        x, y = at(world(r["lon"], r["lat"]))
        if "från" in r:
            _arrow(d, at(world(*r["från"])), (x, y))
        # numbers that would lie on each other move aside, with a line to their place
        spots = [(x, y)] + [
            (x + far * math.cos(a * math.pi / 4), y + far * math.sin(a * math.pi / 4))
            for far in (18, 30, 44, 60) for a in range(8)
        ]  # fmt: skip
        free = [s for s in spots if box[0] + 10 < s[0] < box[2] - 10
                and box[1] + 10 < s[1] < box[3] - 10
                and all(math.dist(s, t) > 17 for t in taken)]  # fmt: skip
        spot = free[0] if free else (x, y)
        taken.append(spot)
        if spot != (x, y):
            d.page.draw_line((x, y), spot, color=WHITE, width=2.6)
            d.page.draw_line((x, y), spot, width=0.9)
            d.page.draw_circle((x, y), 1.8, fill=BLACK)
        _number(d, *spot, r)
    _scale(d, box, _width(area))
    return box[3]


def _arrow(d: Pages, a, b) -> None:
    far = math.dist(a, b)
    if far < 12:
        return
    ux, uy = (b[0] - a[0]) / far, (b[1] - a[1]) / far
    tip = (b[0] - ux * 9, b[1] - uy * 9)  # the number is at the end
    _trace(d, [a, tip], width=1.8)
    barbs = [(tip[0] - ux * 7 - s * uy * 4.5, tip[1] - uy * 7 + s * ux * 4.5) for s in (1, -1)]
    d.page.draw_polyline([barbs[0], tip, barbs[1]], width=1.8)


def _record(d: Pages, y: float, r: dict) -> None:
    _number(d, d.x0 + 9, y + 8, r)
    symbol(d, r["symbol"], d.x0 + 30, y + 8)
    said = " ".join(v for v in (r["typ"], r.get("text", "").strip("! "), _grade(r)) if v)
    d.text(d.x0 + 44, y + 7, said, 10, bold=True, width=122)
    means = [r.get("betyder", "")] + ([f"{say(r['meter'])} bort"] if "meter" in r else [])
    d.text(d.x0 + 44, y + 16, ", ".join(v for v in means if v), 8, color=GREY, width=122)
    shelter = _goal(r)
    d.text(d.x0 + 172, y + (7 if shelter else 11), r["nära"], 10, width=d.x1 - d.x0 - 172 - 56)
    if shelter:
        d.text(d.x0 + 172, y + 16, _told(shelter), 8, color=GREY, width=d.x1 - d.x0 - 228)
    d.text(d.x1, y + 11, r.get("grad", ""), 10, bold=True, align="right")
    d.page.draw_line((d.x0, y + LIST - 2), (d.x1, y + LIST - 2), color=LIGHT, width=0.5)


def _told(f: dict) -> str:
    """The place in a few words."""
    room = f", {f['platser']} platser" if f["platser"] else ""
    return f"{layer(f['lager']).one} {say(f['meter'])}{room}"


def _goal(r: dict) -> dict | None:
    """What a symbol's way goes to: the nearest shelter, or the nearest place of one's own."""
    found = r.get("närmast", ())
    return next((f for f in found if f["lager"] == SHELTER),
                next((f for f in found if layer(f["lager"]).own), None))  # fmt: skip


def _walk(d: Pages, at, here, f: dict, dash=None, width=3.0) -> None:
    """The way from ``here`` to a place: along the streets, and dotted to and from them."""
    way = [at(p) for p in f["punkter"]]
    for a, b in ((here, way[0]), (way[-1], at(world(f["lon"], f["lat"])))):
        if math.dist(a, b) > 4:
            _trace(d, [a, b], "[1.5 2.5] 0", 1.6)
    _trace(d, way, dash, width)


def _near(d: Pages, tiles: Tiles, r: dict) -> None:
    """The ways from a symbol to the nearest shelters, and how far the rest is."""
    found = r["närmast"]
    ways = [f for f in found if f["lager"] == SHELTER] or [_goal(r) or found[0]]
    here = world(r["lon"], r["lat"])
    pts = np.array([here, *(p for f in ways for p in f["punkter"])])
    (x0, y0), (x1, y1) = pts.min(0), pts.max(0)
    metre = 1e-6 / _width((x0, y0, x0 + 1e-6, y0))
    half = max(x1 - x0, y1 - y0, 300 * metre) / 2 * 1.25
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    area = (cx - half, cy - half, cx + half, cy + half)
    box = _open(d, tiles, area, _level(area))
    k = (box[2] - box[0]) / (2 * half)

    def at(p) -> tuple[float, float]:
        return box[0] + (p[0] - area[0]) * k, box[1] + (p[1] - area[1]) * k

    d.bar(d.ref.title, f"Nära {r['nära']}" if r.get("nära") else "Vägen dit, till fots")
    for f, dash in reversed(list(zip(ways, DASHES, strict=False))):
        _walk(d, at, at(here), f, dash)
    spots = [at(world(f["lon"], f["lat"])) for f in ways]
    taken = [pymupdf.Rect(x - 7, y - 7, x + 7, y + 7) for x, y in (*spots, at(here))]
    for f, (x, y) in zip(ways, spots, strict=True):
        sign(d.page, Place(f["lager"], 0, 0), x, y, 6.0)
    for f, (x, y) in zip(ways, spots, strict=True):  # shelters may lie wall to wall
        text, far = say(f["meter"]), 16 if y > at(here)[1] else -16
        flag = _flag(d, box, *_beside(box, x, y, far, text, 10.0, taken), text, dark=True)
        taken.append(pymupdf.Rect(flag))
    _number(d, *at(here), r)
    _scale(d, box, _width(area))
    y = box[3] + 36
    most = int((d.bottom - y) / 11.5) + 1
    left, found = found[most - 1 :] if len(found) > most else [], found[: most - bool(found[most:])]
    row = min(22.0, (d.bottom - y) / (len(found) + bool(left)))
    for f in found:
        place, dash = Place(f["lager"], 0, 0), None
        sign(d.page, place, d.x0 + 1.2 + breadth(place, 4.8), y - 3.5, 4.8)
        name = layer(f["lager"]).name
        d.text(d.x0 + 18, y, name, 10, bold=True, width=70)
        if f in ways and len(ways) > 1:
            dash = DASHES[ways.index(f)]
            d.page.draw_line((d.x0 + 88, y - 3.5), (d.x0 + 112, y - 3.5), width=2.4, dashes=dash)
        d.text(d.x0 + 120, y, say(f["meter"]), 11, bold=True)
        d.text(d.x0 + 165, y, minutes(f["meter"]), 8.5, color=GREY)
        room = f"{f['platser']} platser" if f["platser"] else f["namn"]
        if f["namn"] and f.get("egen") and f["platser"]:
            room = f"{f['namn']}, {room}"
        said = ", ".join(v for v in (room, f["nära"]) if v)
        d.text(d.x0 + 232, y, said, 9, width=d.x1 - d.x0 - 232)
        if f.get("gator") and row > 18:
            d.text(d.x0 + 18, y + 9, "Gå " + " - ".join(f["gator"]), 8, color=GREY,
                   width=d.x1 - d.x0 - 18)  # fmt: skip
        y += row
    if left:
        d.text(d.x0 + 18, y, f"Och {len(left)} slag till, se terminalfönstret.", 8.5, color=GREY)


def _level(area) -> int:
    """How much of the map is drawn: house numbers close by, large roads far away."""
    wide = _width(area)
    steps = ((800, 2), (1700, 1), (12_000, 0), (100_000, 3), (300_000, 4), (900_000, 5))
    return next((level for most, level in steps if wide < most), 6)


def _answer(d: Pages, tiles: Tiles, a: dict) -> dict:
    area = a["area"]
    box = _open(d, tiles, area, _level(area))
    k = (box[2] - box[0]) / (area[2] - area[0])

    def at(p) -> tuple[float, float]:
        return box[0] + (p[0] - area[0]) * k, box[1] + (p[1] - area[1]) * k

    asked = a.get("fråga") or ("Hur långt är det?" if a["typ"] == "linje" else "Hur lång är vägen?")
    d.bar(d.ref.title, f"Du frågade: {asked}")
    ways = [np.array([at(p) for p in w["punkter"]]) for w in a["vägar"]]
    for w, dash in reversed(list(zip(ways, DASHES, strict=False))):
        _trace(d, w, dash)
    start, end = at(a["från"]), at(a["till"])
    if a["typ"] == "linje":
        _trace(d, [start, end], "[2 3] 0", 1.4)
        _flag(d, box, (start[0] + end[0]) / 2, (start[1] + end[1]) / 2, say(a["rakt"]), 8.5)
    tags = []
    for n, w in enumerate(ways):
        if len(ways) > 1:  # where it is farthest from the other way
            p = w[int(np.array([np.hypot(*(ways[1 - n] - q).T).min() for q in w]).argmax())]
            text = f"Väg {n + 1}: {say(a['vägar'][n]['meter'])}"
        else:
            p, text = w[len(w) // 2], f"Din väg: {say(a['vägar'][n]['meter'])}"
        side = 1 if p[0] >= (start[0] + end[0]) / 2 else -1
        rect = _flag(d, box, p[0] + side * 38, p[1], text, 10, dark=True)
        if tags and pymupdf.Rect(rect).intersects(tags[0]["rect"]):
            rect = _flag(d, box, p[0] + side * 38, tags[0]["rect"][3] + 12, text, 10, dark=True)
        tags.append({"väg": n + 1, "rect": list(rect)})
    up = -1 if start[1] <= end[1] else 1
    for (x, y), name, way in ((start, a["namn"][0], up), (end, a["namn"][1], -up)):
        d.page.draw_circle((x, y), 5.5, color=None, fill=WHITE)
        d.page.draw_circle((x, y), 4, fill=BLACK)
        _flag(d, box, x, y + way * 15, name)
    _scale(d, box, _width(area))
    tight = any(a.get("närmast", ()))  # a row more to fit
    y = box[3] + (36 if tight else 40)
    if a["typ"] == "linje":
        _row(d, y, "[2 3] 0", 1.5, "Fågelvägen", a["rakt"], " till ".join(a["namn"]))
        y += 24 if tight else 28
    for n, (w, dash) in enumerate(zip(a["vägar"], DASHES, strict=False)):
        label = f"Väg {n + 1}" if len(ways) > 1 else "Din väg" if a["typ"] == "väg" else "Vägen"
        _row(d, y, dash, 3, label, w["meter"], minutes(w["meter"]))
        d.text(d.x0 + 44, y + 14, " - ".join(w["gator"]), 9, width=d.x1 - d.x0 - 44)
        y += 36 if tight else 40
    close = [(n, f) for n, f in zip(a["namn"], a.get("närmast", ()), strict=False) if f]
    if close:
        sign(d.page, Place(SHELTER, 0, 0), d.x0 + 6, y - 9.5, 4.8)
        said = "; ".join(f"{n}: {_told(f).removeprefix('skyddsrum ')}" for n, f in close)
        d.text(d.x0 + 44, y - 6, f"Skyddsrum närmast {said}", 9, width=d.x1 - d.x0 - 44)
        y += 12
    if len(ways) > 1:
        d.page.draw_line((d.x0, y - 8), (d.x1, y - 8), color=LIGHT, width=0.6)
        d.text(d.x0, y + 8, "Ringa in den väg du väljer på kartan.", 10.5, bold=True)
    return {"box": list(box), "area": list(area), "tags": tags,
            "vägar": [{"meter": w["meter"], "gator": w["gator"]} for w in a["vägar"]],
            "namn": a["namn"]}  # fmt: skip
