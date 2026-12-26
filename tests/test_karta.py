"""rmink karta: a small town in a map file, a map of it, ink on the map, and the answers."""

import gzip
import io
import json
import math
import struct
import urllib.error
import zipfile
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from typer.testing import CliRunner

from rmink import cli, transport
from rmink.devices import get_device
from rmink.karta import fetch, hand, own, places, read, sverige, theme, workflow
from rmink.karta.streets import Streets, length
from rmink.karta.tiles import KartaError, Tiles, lonlat, world
from rmink.model import Page, Stroke
from rmink.package.rmdoc import UuidFactory
from rmink.transport import FolderTransport, TransportError
from rmink.writer.rm_v6 import write_page

DEVICE = get_device("rm2")
LON, LAT = 18.0245, 59.3327  # about the middle of a tile at zoom 15


# --- a map file with a grid of streets -----------------------------------------------------


def varint(n):
    out = bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out)


def number(tag, n):
    return varint(tag << 3) + varint(n)


def part(tag, data):
    return varint(tag << 3 | 2) + varint(len(data)) + data


def zigzag(n):
    return n * 2 if n >= 0 else -n * 2 - 1


def tile(lines):
    """A vector tile with ``lines``: (name, kind, bridge, points in 0-4096)."""
    keys, values, features = ["name", "kind", "is_bridge"], [], b""
    for name, kind, bridge, pts in lines:
        tags = []
        for k, v in enumerate((name, kind, bridge)):
            if v:
                value = number(7, 1) if v is True else part(1, v.encode())
                tags += [k, len(values)]
                values.append(value)
        cmds, at = [9], (0, 0)
        for n, p in enumerate(pts):
            if n == 1:
                cmds.append((len(pts) - 1) << 3 | 2)
            cmds += [zigzag(p[0] - at[0]), zigzag(p[1] - at[1])]
            at = p
        geometry = b"".join(varint(c) for c in cmds)
        features += part(2, part(2, b"".join(map(varint, tags))) + number(3, 2) + part(4, geometry))
    layer = number(15, 2) + part(1, b"roads") + features
    layer += b"".join(part(3, k.encode()) for k in keys)
    layer += b"".join(part(4, v) for v in values) + number(5, 4096)
    return part(3, layer)


def hilbert(z, x, y):
    from rmink.karta.tiles import tile_id

    return tile_id(z, x, y)


STREETS = [
    ("Norra gatan", "major_road", False, [(500, 1000), (3500, 1000)]),
    ("Södra gatan", "medium_road", False, [(500, 3000), (3500, 3000)]),
    ("Västra gatan", "minor_road", False, [(1000, 500), (1000, 3500)]),
    ("Östra gatan", "minor_road", False, [(3000, 500), (3000, 3500)]),
    ("Bron", "minor_road", True, [(2000, 1500), (2000, 2500)]),  # reaches no street
]


@pytest.fixture(scope="module")
def mapfile(tmp_path_factory):
    wx, wy = world(LON, LAT)
    entries = []
    for z in (14, 15):
        x, y = int(wx * 2**z), int(wy * 2**z)
        entries.append((hilbert(z, x, y), gzip.compress(tile(STREETS))))
    entries.sort()
    ids, last, offset = [], 0, 0
    for tid, _ in entries:
        ids.append(varint(tid - last))
        last = tid
    lengths = [varint(len(d)) for _, d in entries]
    offsets = []
    for _, d in entries:
        offsets.append(varint(offset + 1))
        offset += len(d)
    directory = gzip.compress(
        varint(len(entries)) + b"".join([*ids, *[varint(1)] * len(entries), *lengths, *offsets])
    )
    data = b"".join(d for _, d in entries)
    start = 127 + len(directory)
    head = b"PMTiles\x03" + struct.pack("<8Q", 127, len(directory), 0, 0, 0, 0, start, len(data))
    head = head.ljust(102, b"\0")
    head += struct.pack(
        "<4i", *(round(v * 1e7) for v in (LON - 0.02, LAT - 0.01, LON + 0.02, LAT + 0.01))
    )
    path = tmp_path_factory.mktemp("karta") / "staden.pmtiles"
    path.write_bytes(head.ljust(127, b"\0") + directory + data)
    return path


def spot(px, py):
    """A point of the tile's 4096 grid, as a place on the earth from 0 to 1."""
    n = 2**15
    wx, wy = world(LON, LAT)
    return (int(wx * n) + px / 4096) / n, (int(wy * n) + py / 4096) / n


@pytest.fixture(autouse=True)
def no_register(monkeypatch, tmp_path):
    """No test asks the authority for its shelters, or reads this computer's own sheets."""
    monkeypatch.setenv(own.ENV, str(tmp_path / "egna"))
    monkeypatch.setenv(places.ENV, "http://127.0.0.1:9/skyddsrum")


@pytest.fixture
def home(tmp_path, monkeypatch, mapfile):
    """A tablet (a folder) with the map on it, and this computer's memory of it."""
    monkeypatch.setattr(workflow, "config_dir", lambda: tmp_path / "config")
    monkeypatch.setattr(workflow, "WAIT", 0)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    via = FolderTransport(str(tmp_path / "platta"))
    (tmp_path / "platta").mkdir()
    made = workflow.new("Staden", mapfile, tmp_path / "Staden.rmdoc", centre=(LON, LAT),
                        radius_km=1.0)  # fmt: skip
    workflow.send(made, "Staden", via)
    return via


def draw(via, title, key, strokes):
    """Write ``strokes`` (points on the page) on the page ``key`` of a notebook."""
    import io
    import zipfile

    file = next(p for p in via.root.rglob("*.rmdoc") if p.stem == title)
    old = {}
    with zipfile.ZipFile(file) as zf:
        for name in zf.namelist():
            old[name] = zf.read(name)
    doc = next(n for n in old if n.endswith(".content")).removesuffix(".content")
    pdf = pymupdf.open("pdf", old[f"{doc}.pdf"])
    carried = json.loads(pdf.embfile_get(read.EMBEDDED))
    n = next(int(i) for i, p in carried["pages"].items() if p["key"] == key)
    page = json.loads(old[f"{doc}.content"])["cPages"]["pages"][n]["id"]
    k = DEVICE.dpi / 72
    ink = Page(DEVICE.width, DEVICE.height, [Stroke(np.array(s) * k) for s in strokes])
    old[f"{doc}/{page}.rm"] = write_page(ink, DEVICE, UuidFactory(1)())
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name, data in old.items():
            zf.writestr(name, data)
    file.write_bytes(out.getvalue())
    return carried["pages"][str(n)]


def on_page(info, p):
    k = (info["box"][2] - info["box"][0]) / (info["area"][2] - info["area"][0])
    return info["box"][0] + (p[0] - info["area"][0]) * k, (
        info["box"][1] + (p[1] - info["area"][1]) * k
    )


def line(a, b, n=20, wobble=0.0):
    t = np.linspace(0, 1, n)[:, None]
    p = np.array(a) * (1 - t) + np.array(b) * t
    return p + np.random.default_rng(3).normal(0, wobble, p.shape)


def info_of(via, title, key):
    reading = read.pymupdf.open("pdf", pdf_of(via, title))
    pages = json.loads(reading.embfile_get(read.EMBEDDED))["pages"]
    return next(p for p in pages.values() if p["key"] == key)


def pdf_of(via, title):
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(workflow._get(via, title))) as zf:
        return zf.read(next(n for n in zf.namelist() if n.endswith(".pdf")))


# --- the streets ---------------------------------------------------------------------------


def test_places_come_back_the_same():
    lon, lat = lonlat(*world(LON, LAT))
    assert lon == pytest.approx(LON) and lat == pytest.approx(LAT)


@pytest.fixture
def streets(mapfile):
    return Streets(Tiles(mapfile), (*spot(100, 100), *spot(4000, 4000)))


def test_ways_go_along_the_streets(streets):
    a, b = streets.metres(*spot(1000, 1000)), streets.metres(*spot(3000, 3000))
    first, second = streets.ways(a, b)
    side = math.dist(streets.metres(*spot(1000, 0)), streets.metres(*spot(3000, 0)))
    assert length(first) == pytest.approx(2 * side, rel=0.01)
    assert length(second) == pytest.approx(2 * side, rel=0.01)
    assert set(streets.along(first)) != set(streets.along(second))


def test_a_bridge_does_not_meet_the_street_it_crosses(streets):
    middle = streets.metres(*spot(2000, 2000))
    assert math.dist(streets.nodes[streets.snap(middle)], middle) > 50


def test_a_drawn_way_is_laid_on_the_streets(streets):
    corners = [spot(1000, 1000), spot(3000, 1000), spot(3000, 3000)]
    m = [streets.metres(*c) for c in corners]
    drawn = np.concatenate([line(m[0], m[1], 30, 4), line(m[1], m[2], 30, 4)])
    way = streets.follow(drawn)
    assert streets.along(way) == ["Norra gatan", "Östra gatan"]
    assert length(way) == pytest.approx(math.dist(m[0], m[1]) + math.dist(m[1], m[2]), rel=0.03)


class WithHouses:
    """The town's tiles, with house numbers at points of the grid."""

    def __init__(self, tiles, houses):
        self.tiles, self.houses = tiles, houses

    def layers(self, z, x, y):
        points = [(1, {"addr_housenumber": n}, [[p]]) for n, p in self.houses.items()]
        return self.tiles.layers(z, x, y) | {"buildings": (4096, points)}


def test_an_address_is_the_nearest_house_on_its_own_street(mapfile):
    houses = {"7": (1040, 2000), "9": (1040, 2200), "1": (1060, 1060)}  # 1 is on a corner
    n, (wx, wy) = 2**15, world(LON, LAT)
    x, y = int(wx * n) / n, int(wy * n) / n
    inside = (x + 1e-9, y + 1e-9, x + 0.99 / n, y + 0.99 / n)
    st = Streets(WithHouses(Tiles(mapfile), houses), inside)
    near = lambda *p: st.address(st.metres(*spot(*p)))  # noqa: E731
    assert near(1010, 2050) == "Västra gatan 7"
    assert near(1010, 2250) == "Västra gatan 9"
    assert near(1020, 1030) in ("Norra gatan", "Västra gatan")
    assert near(2000, 1050) == "Norra gatan"


# --- the shapes ----------------------------------------------------------------------------

BOX = [40, 40, 410, 410]


def ring(x, y, r):
    a = np.linspace(0, 2 * math.pi * 0.98, 40)
    return np.stack([x + r * np.cos(a), y + r * np.sin(a)], 1)


@pytest.mark.parametrize(
    "what, strokes",
    [
        ("kryss", [line((100, 100), (114, 113)), line((114, 100), (100, 114))]),
        ("ring", [ring(200, 200, 14)]),
        ("pil", [line((100, 100), (200, 150)),
                 np.concatenate([line((189, 151), (200, 150)), line((200, 150), (193, 141))])]),
        ("pil", [line((100, 100), (200, 150)), line((200, 150), (189, 151)),
                 line((193, 141), (200, 150))]),
        ("linje", [line((100, 100), (250, 220), wobble=0.5)]),
        ("väg", [np.concatenate([line((100, 100), (200, 100)), line((200, 100), (200, 200))])]),
    ],
)  # fmt: skip
def test_shapes(what, strokes):
    marks = read.find_marks(strokes, BOX)
    assert [m.what for m in marks] == [what]


def test_a_line_with_a_hook_where_the_pen_lifts_is_a_line():
    s = np.concatenate([line((100, 100), (180, 220)), [[179, 217], [177, 215]]])
    assert read.find_marks([s], BOX)[0].what == "linje"


# A line between two codes, A1 and A2, drawn on an rm2: the page's pixels from its middle.
DRAWN = (
    "-79,798 -81,823 -84,806 -80,796 -74,795 -67,817 "
    "|"
    "-80,810 -79,808 -70,805 -66,811 "
    "|"
    "-59,798 -58,816 -56,815 "
    "|"
    "-355,380 -339,404 -294,484 -230,574 -202,620 -192,630 -167,670 -133,711 -130,720 "
    "-120,730 -89,776 -73,795 -75,787 -80,781 "
    "|"
    "-382,351 -385,349 -384,379 -386,353 -378,352 -371,366 -370,375 -373,371 "
    "|"
    "-383,367 -387,366 -383,366 -379,360 -373,364 "
    "|"
    "-361,355 -367,352 -363,344 -360,347 -358,366 -361,374 -365,375 -366,368 -364,364 "
    "-350,370 -346,364 "
)


def test_a_code_at_the_end_of_a_line_is_no_arrowhead():
    strokes = [
        np.array([[float(v) for v in p.split(",")] for p in s.split()]) for s in DRAWN.split("|")
    ]
    strokes = [(s + [DEVICE.width / 2, 0]) * 72 / DEVICE.dpi for s in strokes]
    assert [m.what for m in read.find_marks(strokes, BOX)] == ["linje"]


# A ring 3 mm wide with A2 written beside it, drawn on an rm2.
SMALL_RING = (
    "-143,447 -151,446 -152,458 -141,470 -128,468 -122,456 -123,447 -140,439 -149,445 -150,462 "
    "-145,468 -134,469|-109,452 -107,474 -110,466 -109,446 -103,445 -95,456 -91,470 -94,469|"
    "-108,461 -95,457|-80,449 -83,454 -85,447 -79,439 -74,450 -77,476 -80,465 -66,466 -64,458"
)


def drawn(text):
    strokes = [np.array([[float(v) for v in p.split(",")] for p in s.split()])
               for s in text.split("|")]  # fmt: skip
    return [(s + [DEVICE.width / 2, 0]) * 72 / DEVICE.dpi for s in strokes]


# A cross drawn on an rm2 whose second stroke ends in a hook: the page's pixels.
HOOKED = [
    "-210 917 / -211 916 / -212 917 / -213 921 / -211 937 / -218 978 / -220 985 / -220 984 / "
    "-220 985 / -216 972 / -216 971",
    "-231 946 / -237 939 / -238 939 / -237 939 / -235 937 / -231 939 / -210 944 / -197 949 / "
    "-186 952 / -179 952 / -180 952 / -184 942",
]


def test_a_cross_with_a_hook_is_a_cross():
    ink = [np.array([[float(v) for v in p.split()] for p in s.split(" / ")]) * 72 / 226
           + [222, 0] for s in HOOKED]  # fmt: skip
    (m,) = read.find_marks(ink, BOX)
    assert m.what == "kryss" and np.abs(m.points[0] - [222 - 67, 301]).max() < 3


def square(x, y, h, strokes=1):
    c = [(x - h, y - h), (x - h + 1, y + h), (x + h, y + h - 1), (x + h - 1, y - h + 1)]
    sides = [line(c[n], c[(n + 1) % 4]) for n in range(4)]
    if strokes == 4:
        return sides
    if strokes == 2:  # down and right, then right and down
        return [np.concatenate(sides[:2]), np.concatenate([sides[3][::-1], sides[2][::-1]])]
    return [np.concatenate(sides)]


@pytest.mark.parametrize("strokes", [1, 2, 4])
@pytest.mark.parametrize("half", [6, 10, 22])
def test_a_square_is_a_square_however_it_is_drawn(strokes, half):
    (m,) = read.find_marks(square(200, 200, half, strokes), BOX)
    assert m.what == "ruta" and np.abs(m.points[0] - 200).max() < 1


@pytest.mark.parametrize("r", [6, 10, 22])
def test_a_ring_is_no_square(r):
    assert [m.what for m in read.find_marks([ring(200, 200, r)], BOX)] == ["ring"]


def test_a_square_or_a_hasty_ring_is_the_same_symbol(home):
    info = info_of(home, "Staden", "karta")
    a, b = on_page(info, spot(1000, 2000)), on_page(info, spot(3000, 2000))
    draw(home, "Staden", "karta", [*square(*a, 9), ring(*b, 9)])
    r = workflow.look(workflow.State.load("Staden"), home)
    assert [(m["symbol"], m["typ"]) for m in r.records] == [("ruta", "Önskemål")] * 2


def test_a_map_from_when_a_ring_was_a_symbol_still_has_it():
    raw = {"namn": "Gammal", "grader": ["a", "b", "c"], "symboler": {
        s: {"namn": s.upper(), "text": "x"} for s in ("kryss", "ring", "pil")}}  # fmt: skip
    old = theme.parse(raw)
    assert old.shape("ring") == old.shape("ruta") == "ring" and old.symbol("ring") == "RING"


def test_a_ring_as_small_as_a_letter_is_a_ring():
    (mark,) = read.find_marks(drawn(SMALL_RING), BOX)
    assert mark.what == "ring" and mark.unsure


def test_the_nought_in_a_number_is_no_ring():
    nought = drawn(SMALL_RING)[0]
    x, y = nought.min(0)
    one = line((x - 5, y), (x - 5, y + 10))
    assert read.find_marks([one, nought], BOX) == []


def test_claude_can_say_that_a_small_ring_is_a_letter(home):
    info = info_of(home, "Staden", "karta")
    draw(home, "Staden", "karta", [ring(*on_page(info, spot(1000, 2000)), 5)])
    client = Claude('{"märken": {"s1": {"bokstav": "ja"}}, "fråga": "O"}')
    r = workflow.look(workflow.State.load("Staden"), home, client=client)
    assert "may be a letter" in client.asked[0]["messages"][0]["content"][1]["text"]
    assert not r.records and 'du skrev "O"' in r.unclear[0]


def test_writing_is_no_symbol():
    letters = [line((100, 100), (100, 109)), line((100, 100), (106, 103)), ring(120, 105, 4)]
    assert read.find_marks(letters, BOX) == []


def test_ink_in_the_legend_is_no_symbol():
    assert read.find_marks([line((100, 450), (250, 460))], BOX) == []


# --- the rounds ----------------------------------------------------------------------------


def ask(via, key="karta"):
    info = info_of(via, "Staden", key)
    a, b = on_page(info, spot(1000, 1000)), on_page(info, spot(3000, 3000))
    draw(via, "Staden", key, [line(a, b)])
    return info


def test_a_line_is_answered_every_time_it_is_there(home):
    ask(home)
    r = workflow.look(workflow.State.load("Staden"), home)
    (a,) = r.answers
    assert a["typ"] == "linje" and len(a["vägar"]) == 2
    assert a["vägar"][0]["meter"] > a["rakt"] * 1.3
    assert r.sent == "/rmink/Karta/Staden 01"
    assert "ANTHROPIC_API_KEY" in r.notes[0]
    assert a["namn"] == ["A", "B"]
    text = pymupdf.open("pdf", pdf_of(home, "Staden 01"))[1].get_text()
    assert "Fågelvägen" in text and "Väg 2" in text
    again = workflow.look(workflow.State.load("Staden"), home)
    assert again.sent == "/rmink/Karta/Staden 02" and len(again.answers) == 1


def test_a_case_has_the_question_as_it_was_drawn_before_the_answer(home):
    ask(home)
    workflow.look(workflow.State.load("Staden"), home)
    master = read.read(home.get("/rmink/Karta/Staden"), DEVICE)
    inside = zipfile.ZipFile(io.BytesIO(home.get("/rmink/Karta/Staden 01")))
    content = json.loads(inside.read(next(n for n in inside.namelist() if ".content" in n)))
    first = content["cPages"]["pages"][0]["id"]
    ink = [n for n in inside.namelist() if n.endswith(".rm")]
    assert [inside.read(n) for n in ink if first in n] == [master.pages[0].raw]
    doc = pymupdf.open("pdf", pdf_of(home, "Staden 01"))
    assert "Din fråga: Staden" in doc[0].get_text() and "Fågelvägen" in doc[1].get_text()
    (link,) = doc[0].get_links()
    assert link["page"] == 1
    # the question's own line is not a choice on the answer
    assert "karta" not in [
        p.key for p in read.read(home.get("/rmink/Karta/Staden 01"), DEVICE).pages
    ]
    assert workflow.take_choice(workflow.State.load("Staden"), home) is None


def test_ink_that_is_no_sign_gets_a_case_that_says_so(home):
    x, y = on_page(info_of(home, "Staden", "karta"), spot(1000, 2000))
    dots = [[(x + 30 * n, y), (x + 30 * n + 0.5, y + 0.5)] for n in range(3)]
    draw(home, "Staden", "karta", dots)
    r = workflow.look(workflow.State.load("Staden"), home)
    assert not r.answers and not r.records and r.sent == "/rmink/Karta/Staden 01"
    page = pymupdf.open("pdf", pdf_of(home, "Staden 01"))[1].get_text()
    assert "Det här förstod jag inte" in page and "inget tecken" in page


def test_the_map_itself_is_never_written(home):
    ask(home)
    before = home.get("/rmink/Karta/Staden")
    workflow.look(workflow.State.load(None), home)
    assert home.get("/rmink/Karta/Staden") == before


def test_codes_name_the_ends(home):
    ask(home)
    texts = {"karta": {"koder": {"A1": "Hem"}, "fråga": "Hur långt är det?",
                       "märken": {"f1": {"från": "A1", "till": "Torget"}}}}  # fmt: skip
    r = workflow.look(workflow.State.load("Staden"), home, texts=texts)
    assert r.answers[0]["namn"] == ["A1 Hem", "Torget"]


def test_a_ring_on_the_answer_is_the_choice(home):
    ask(home)
    state = workflow.State.load("Staden")
    assert workflow.take_choice(state, home) is None
    workflow.look(state, home)
    tag = info_of(home, "Staden 01", "svar/1")["tags"][1]["rect"]
    x, y = (tag[0] + tag[2]) / 2, (tag[1] + tag[3]) / 2
    draw(home, "Staden 01", "svar/1", [ring(x, y, (tag[2] - tag[0]) / 2 + 6)])
    choice = workflow.take_choice(state, home)
    assert choice["väg"] == 2 and choice["ärende"] == "Staden 01"


def test_a_cross_is_a_record_with_its_place(home):
    info = info_of(home, "Staden", "karta")
    x, y = on_page(info, spot(1000, 2000))
    draw(home, "Staden", "karta",
         [line((x - 7, y - 7), (x + 7, y + 7)), line((x + 7, y - 7), (x - 7, y + 7))])  # fmt: skip
    texts = {"karta": {"koder": {"A1": "Lampa"}, "märken": {"s1": {"text": "A1 !!"}}}}
    r = workflow.look(workflow.State.load("Staden"), home, texts=texts)
    (m,) = r.records
    assert (m["typ"], m["betyder"], m["grad"], m["nära"]) == (
        "Incident", "Lampa", "Viktigt", "Västra gatan")  # fmt: skip
    lon, lat = lonlat(*spot(1000, 2000))
    assert m["lat"] == pytest.approx(lat, abs=1e-5) and m["lon"] == pytest.approx(lon, abs=1e-5)


class Claude:
    """Answers as the API does, and keeps what it was asked."""

    def __init__(self, text):
        self.text, self.asked, self.messages = text, [], self

    def create(self, **kw):
        from types import SimpleNamespace as NS

        self.asked.append(kw)
        usage = NS(input_tokens=1000, output_tokens=100)
        return NS(usage=usage, content=[NS(type="text", text=self.text)])


def test_claude_reads_the_handwriting(home):
    ask(home)
    said = 'Så här: {"koder": {"a2": "Sats"}, "märken": {"f1": {"från": "A2", "till": 7}}}'
    client = Claude(said)
    r = workflow.look(workflow.State.load("Staden"), home, client=client)
    assert r.answers[0]["namn"] == ["A2 Sats", "B"] and r.usd > 0 and not r.notes
    assert len(client.asked) == 1


def test_nothing_goes_to_claude_when_told_not_to(home):
    ask(home)
    client = Claude("{}")
    r = workflow.look(workflow.State.load("Staden"), home, client=client, use_claude=False)
    assert r.answers and not client.asked


def test_the_answer_comes_even_if_claude_does_not(home):
    ask(home)

    class Broken(Claude):
        def create(self, **kw):
            raise RuntimeError("ingen förbindelse")

    r = workflow.look(workflow.State.load("Staden"), home, client=Broken(""))
    assert r.answers and "ingen förbindelse" in r.notes[0]


@pytest.mark.parametrize("said", [None, [], {"koder": [1], "märken": {"f1": 3}, "fråga": 2}])
def test_what_is_not_as_asked_for_is_left_out(said):
    assert hand.clean(said) == hand.empty()


def cross(p, r=7):
    x, y = p
    return [line((x - r, y - r), (x + r, y + r)), line((x + r, y - r), (x - r, y + r))]


def test_a_case_has_what_is_on_the_map_then_and_nothing_else(home):
    info = info_of(home, "Staden", "karta")
    a, b, c = (on_page(info, spot(*p)) for p in ((1000, 2000), (3000, 2000), (2000, 1000)))
    state = workflow.State.load("Staden")
    draw(home, "Staden", "karta", [*cross(a), *cross(b)])
    assert [r["nr"] for r in workflow.look(state, home).records] == [1, 2]
    first = home.get("/rmink/Karta/Staden 01")
    draw(home, "Staden", "karta", [*cross(a), *cross(c)])  # b is rubbed out, c is new
    assert [m["nr"] for m in workflow.look(state, home).records] == [1, 2]
    page = pymupdf.open("pdf", pdf_of(home, "Staden 02"))[1].get_text()
    assert "2 märken" in page and "Västra gatan" in page and "Norra gatan" in page
    assert "Östra gatan" not in page
    assert home.get("/rmink/Karta/Staden 01") == first


def test_many_symbols_go_on_over_more_pages(mapfile):
    from rmink.karta.build import build_answers

    lon, lat = lonlat(*spot(2000, 2000))
    records = [
        {"nr": n, "symbol": "kryss", "typ": "Incident", "text": "!" * (n % 4), "nära": f"Gatan {n}",
         "lat": lat + n % 7 * 1e-5, "lon": lon}
        for n in range(1, 41)
    ]  # fmt: skip
    doc = pymupdf.open("pdf", build_answers(Tiles(mapfile), "Svar", [], records, DEVICE))
    text = "".join(p.get_text() for p in doc)
    assert len(doc) > 1 and all(f"Gatan {n}" in text for n in range(1, 41))
    assert "40 märken" in doc[0].get_text()


# --- themes and folders ---------------------------------------------------------------------


def test_a_theme_names_the_symbols_and_prints_its_codes(home, mapfile, tmp_path):
    made = workflow.new("Trygg", mapfile, tmp_path / "t.rmdoc", centre=(LON, LAT), radius_km=1.0,
                        theme="trygghet")  # fmt: skip
    workflow.send(made, "Trygg", home)
    page = pymupdf.open("pdf", pdf_of(home, "Trygg"))[0].get_text()
    assert all(word in page for word in ("Otryggt", "Behov", "Sjukvård", "V1", "A2"))
    info = info_of(home, "Trygg", "karta")
    draw(home, "Trygg", "karta", [ring(*on_page(info, spot(1000, 2000)), 14)])
    texts = {"karta": {"märken": {"s1": {"text": "V1 !!!"}}}}
    (r,) = workflow.look(workflow.State.load("Trygg"), home, texts=texts).records
    assert (r["typ"], r["betyder"], r["grad"]) == ("Behov", "Vatten", "Akut")


def test_a_theme_of_your_own(mapfile, tmp_path):
    raw = (theme._files() / "trygghet.toml").read_text("utf-8")
    file = tmp_path / "bygg.toml"
    file.write_text(raw.replace("Otryggt", "Avvikelse"), "utf-8")
    assert theme.load(str(file)).symbol("kryss") == "Avvikelse"
    assert {"allman", "trygghet"} <= set(theme.names())
    for name in theme.names():
        theme.load(name)


@pytest.mark.parametrize(
    "old, new, says",
    [
        ("egna = [", 'egna = ["A3", "A4", ', "får inte plats"),
        ('V1 = "Vatten"', 'vatten = "Vatten"', "ingen kod"),
        ('V1 = "Vatten"', 'A1 = "Vatten"', "två gånger"),
        ('"apotek"', '"bio"', "okänt lager bio"),
        ('"Akut"]', "]", "tre texter"),
        ("[symboler.pil]", "[symboler.streck]", "symboler ska ha"),
        ('namn = "Trygghet"', "namn = 3", "ska vara en text"),
        ('namn = "Trygghet"', "namn = ", "gick inte att läsa"),
        ("grader =", "farg = 1\ngrader =", "okänt fält"),
        ("grader =", 'rutt = "ja"\ngrader =', "rutt ska vara true eller false"),
        ("grader =", "privat = 1\ngrader =", "privat ska vara true eller false"),
    ],
)
def test_a_theme_that_is_wrong_is_said_so(tmp_path, old, new, says):
    raw = (theme._files() / "trygghet.toml").read_text("utf-8")
    assert old in raw
    file = tmp_path / "fel.toml"
    file.write_text(raw.replace(old, new, 1), "utf-8")
    with pytest.raises(KartaError, match=says):
        theme.load(str(file))


def test_an_unknown_theme(tmp_path):
    with pytest.raises(KartaError, match="trygghet"):
        theme.load("finnsinte")


def test_a_map_straight_under_rmink_is_found_and_answered_in_karta(home):
    ask(home)
    (home.root / "rmink/Karta/Staden.rmdoc").rename(home.root / "rmink/Staden.rmdoc")
    r = workflow.look(workflow.State.load("Staden"), home)
    assert r.sent == "/rmink/Karta/Staden 01"


def test_a_map_from_before_the_themes_is_still_read(home, monkeypatch):
    parse = json.loads
    monkeypatch.setattr(
        read.json, "loads",
        lambda s: {k: v for k, v in d.items() if k != "tema"}
        if isinstance(d := parse(s), dict) else d,
    )  # fmt: skip
    ask(home)
    assert workflow.look(workflow.State.load("Staden"), home).answers


def test_a_missing_folder_over_the_cable_is_not_called_sleep(home, tmp_path):
    class Cable(FolderTransport):
        def ls(self, path="/"):
            if "Karta" in path:
                raise transport.NotFoundError(path)
            return super().ls(path)

        def mkdir(self, path):
            if "Karta" in path:
                raise TransportError(f'Skapa mappen "{path}" på plattan först.')

    with pytest.raises(KartaError, match="^Skapa mappen"):
        workflow.send(tmp_path / "Staden.rmdoc", "Staden", Cable(str(tmp_path / "platta")))


def test_a_map_removed_on_the_tablet_is_forgotten_and_known_again_if_it_returns(
    home, mapfile, tmp_path
):
    made = workflow.new("Byn", mapfile, tmp_path / "Byn.rmdoc", centre=(LON, LAT), radius_km=1.0)
    workflow.send(made, "Byn", home)
    ask(home)
    workflow.look(workflow.State.load("Staden"), home)
    file = next(home.root.rglob("Staden.rmdoc"))
    file.rename(tmp_path / "undan")
    states, gone = workflow.present(home)
    assert [s.name for s in states] == ["Byn"] and gone == ["Staden"]
    assert workflow.present(home)[1] == []  # said once
    assert [s.name for s in workflow.State.every()] == ["Byn"]
    (tmp_path / "undan").rename(file)
    states, gone = workflow.present(home)
    assert {s.name for s in states} == {"Byn", "Staden"} and not gone
    assert workflow.State.load("Staden").number == 1


def test_nothing_is_forgotten_when_the_tablet_sleeps_or_shows_nothing(home):
    class Asleep:
        def ls(self, path):
            raise TransportError("sover")

    class Empty:
        def ls(self, path):
            return []

    for via in (Asleep(), Empty()):
        states, gone = workflow.present(via)
        assert [s.name for s in states] == ["Staden"] and not gone


def test_every_map_is_watched(home, mapfile, tmp_path):
    made = workflow.new("Byn", mapfile, tmp_path / "Byn.rmdoc", centre=(LON, LAT), radius_km=1.0)
    workflow.send(made, "Byn", home)
    workflow.new("Borta", mapfile, tmp_path / "Borta.rmdoc", centre=(LON, LAT), radius_km=1.0)
    ask(home)
    seen = list(workflow.watch(workflow.State.every(), home, 0, rounds=3))
    assert [s for s in seen if isinstance(s, str)] == [
        '"Borta" är borttagen på plattan och vaktas inte längre.'
    ]
    assert [r.name for r in seen if not isinstance(r, str)] == ["Staden"]


def test_two_places_on_the_same_stretch_do_not_go_by_its_corner(mapfile):
    st = Streets(Tiles(mapfile), (*spot(0, 0), *spot(4095, 4095)))
    a, b = st.metres(*spot(1200, 1000)), st.metres(*spot(1500, 1000))
    assert length(st.ways(a, b)[0]) == pytest.approx(math.dist(a, b), rel=0.01)


# --- places laid out from the start ---------------------------------------------------------


def shelter(number, at, room=60, status=3):
    """One of the register's shelters, as its service gives them."""
    from rmink.karta.tiles import lonlat

    return {
        "geometry": {"type": "MultiPoint", "coordinates": [list(lonlat(*spot(*at)))]},
        "properties": {"name": number, "numberofoccupants": room, "status": status,
                       "additionallocationdescription": "Kvarteret 1",
                       "beginlifespanversion": "20261218"},
    }  # fmt: skip


SHELTERS = [
    shelter("1-1", (1500, 1010), 60),
    shelter("2-2", (2950, 2000), 120),
    shelter("3-3", (1100, 1010), 30, status=7),  # nearer, but limited for now
]


@pytest.fixture
def register(monkeypatch):
    """The service with the shelters, two at a time."""
    import http.server
    import threading
    import urllib.parse

    asked = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            asked.append(q)
            at = int(q["startIndex"])
            body = json.dumps({"numberMatched": 3, "features": SHELTERS[at : at + 2]}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv(places.ENV, f"http://127.0.0.1:{server.server_port}/items")
    yield asked
    server.shutdown()


@pytest.fixture
def safe(home, register, mapfile, tmp_path):
    made = workflow.new("Trygg", mapfile, tmp_path / "Trygg.rmdoc", centre=(LON, LAT),
                        radius_km=1.0, theme="trygghet")  # fmt: skip
    workflow.send(made, "Trygg", home)
    return home


def text_of(via, title, key):
    doc = pymupdf.open("pdf", pdf_of(via, title))
    pages = json.loads(doc.embfile_get(read.EMBEDDED))["pages"]
    return doc[next(int(n) for n, p in pages.items() if p["key"] == key)].get_text()


def test_the_shelters_are_fetched_in_parts_and_laid_out(safe, register):
    assert [q["startIndex"] for q in register] == ["0", "2"]
    west, south, east, north = (float(v) for v in register[0]["bbox"].split(","))
    assert west < LON < east and south < LAT < north
    kept = json.loads(workflow.State.load("Trygg").shelters.read_text("utf-8"))
    assert kept["datum"] == "2026-12-18" and len(kept["skyddsrum"]) == 3
    assert "Gå närmare för att se skyddsrum" in text_of(safe, "Trygg", "karta")
    close = text_of(safe, "Trygg", "del/5")
    assert "Tomt: stängt eller begränsat" in close and "MCF 2026-12-18" in close
    assert workflow.State.load("Trygg").theme == "trygghet"


def test_a_cross_gets_the_ways_to_the_nearest_shelters(safe):
    x, y = on_page(info_of(safe, "Trygg", "karta"), spot(1050, 1000))
    draw(safe, "Trygg", "karta", cross((x, y)))
    r = workflow.look(workflow.State.load("Trygg"), safe)
    near = r.records[0]["närmast"]
    assert [f["platser"] for f in near] == [60, 120]  # not the one that is limited
    # along the streets, not as the crow flies
    assert near[0]["meter"] == pytest.approx(
        math.dist(
            *((p[0] * metre(), p[1] * metre()) for p in (spot(1050, 1000), spot(1500, 1000)))
        ),
        rel=0.02,
    )
    doc = pymupdf.open("pdf", pdf_of(safe, "Trygg 01"))
    assert "punkter" not in json.dumps(json.loads(doc.embfile_get(read.EMBEDDED))["utmärkt"])
    doc.delete_page(0)  # the question
    assert "skyddsrum" in doc[0].get_text() and "Nära 1 Otryggt" in doc[1].get_text()
    assert "120 platser" in doc[1].get_text()
    # the first page shows the shelter it names, and the way there
    first = doc[0].get_text()
    assert "Triangeln är skyddsrummet" in first and "Från 1 till skyddsrum: Norra gatan" in first
    assert first.count("70 m") == 2 and "Gå Norra gatan" in doc[1].get_text()


def test_shelters_wall_to_wall_have_labels_apart(safe):
    """Two shelters in one house: how far it is to each can be read on both pages."""
    kept = workflow.State.load("Trygg").shelters
    data = json.loads(kept.read_text("utf-8"))
    first = next(v for v in data["skyddsrum"] if v["platser"] == 60)
    twin = {**first, "platser": 61, "lat": first["lat"] - 0.00004}
    data["skyddsrum"] = [first, twin]
    kept.write_text(json.dumps(data), "utf-8")
    draw(safe, "Trygg", "karta", cross(on_page(info_of(safe, "Trygg", "karta"), spot(1050, 1000))))
    r = workflow.look(workflow.State.load("Trygg"), safe)
    assert [f["platser"] for f in r.records[0]["närmast"]] == [60, 61]
    page = pymupdf.open("pdf", pdf_of(safe, "Trygg 01"))[2]
    black = [v["rect"] for v in page.get_drawings() if v["fill"] == (0, 0, 0)]
    flags = [r for r in black if r.height > 12 and r.width > 24]
    assert len(flags) == 2 and not flags[0].intersects(flags[1])


@pytest.mark.parametrize("at", [(100, 100), (3, 3), (197, 3), (197, 197), (3, 197)])
def test_a_label_moves_aside_for_what_is_there(at):
    from rmink.karta.build import _beside, _flag_box

    box, taken = (0, 0, 200, 200), []
    for _ in range(4):
        r = pymupdf.Rect(_flag_box(box, *_beside(box, *at, 16, "100 m", 10, taken), "100 m"))
        assert r in pymupdf.Rect(box) and not any(r.intersects(t) for t in taken)
        taken.append(r)


def metre():
    from rmink.karta.tiles import EARTH

    return EARTH * math.cos(math.radians(LAT))


def test_what_lies_under_the_pen_is_here(safe):
    draw(safe, "Trygg", "karta", square(*on_page(info_of(safe, "Trygg", "karta"),
                                                 spot(1500, 1010)), 9))  # fmt: skip
    r = workflow.look(workflow.State.load("Trygg"), safe)
    assert r.records[0]["typ"] == "Behov"
    first = pymupdf.open("pdf", pdf_of(safe, "Trygg 01"))[1].get_text()
    assert "skyddsrum här, 60 platser" in first and "0 m," not in first


def test_a_line_names_the_shelter_nearest_each_end(safe):
    info = info_of(safe, "Trygg", "karta")
    draw(safe, "Trygg", "karta", [line(on_page(info, spot(1000, 1000)),
                                       on_page(info, spot(3000, 3000)))])  # fmt: skip
    (a,) = workflow.look(workflow.State.load("Trygg"), safe).answers
    assert [f["platser"] for f in a["närmast"]] == [60, 120]
    page = pymupdf.open("pdf", pdf_of(safe, "Trygg 01"))[1]
    (where,) = page.search_for("Skyddsrum närmast A")
    (choose,) = page.search_for("Ringa in den väg")
    assert where.y1 <= choose.y0 + 2 and choose.y1 < page.rect.height - 20


def test_without_net_the_map_is_made_with_the_shelters_from_before(safe, mapfile, tmp_path,
                                                                   monkeypatch):  # fmt: skip
    monkeypatch.setenv(places.ENV, "http://127.0.0.1:9/skyddsrum")
    said = []
    again = dict(output=tmp_path / "x.rmdoc", centre=(LON, LAT), radius_km=1.0, tell=said.append)
    workflow.new("Trygg", mapfile, theme="trygghet", **again)
    assert "förut används" in said[-1]
    workflow.new("Ny", mapfile, theme="trygghet", **again)
    assert "utan skyddsrum" in said[-1] and not workflow.State.load("Ny").shelters.exists()


def test_a_register_that_has_changed_is_said_so(tmp_path, monkeypatch, register):
    monkeypatch.setitem(SHELTERS[0], "geometry", None)
    monkeypatch.setitem(SHELTERS[1], "geometry", None)
    monkeypatch.setitem(SHELTERS[2], "geometry", None)
    x, y = world(LON, LAT)
    with pytest.raises(KartaError, match="bytt form"):
        places.fetch_shelters((x - 1e-5, y - 1e-5, x + 1e-5, y + 1e-5), tmp_path / "s.json")
    with pytest.raises(KartaError, match="för stor"):
        places.fetch_shelters((x - 1e-2, y - 1e-2, x + 1e-2, y + 1e-2), tmp_path / "s.json")


def test_places_in_the_map_file_are_found(tmp_path):
    point = b"".join(varint(v) for v in (9, zigzag(1000), zigzag(1000)))
    layer = part(1, b"pois") + number(15, 2) + number(5, 4096)
    for value in (1, 2):
        tags = b"".join(map(varint, (0, 0, 1, value)))
        layer += part(2, part(2, tags) + number(3, 1) + part(4, point))
    layer += part(3, b"name") + part(3, b"kind")
    layer += b"".join(part(4, part(1, v)) for v in (b"Apoteket", b"pharmacy", b"bench"))
    data = gzip.compress(tile(STREETS) + part(3, layer))
    wx, wy = world(LON, LAT)
    tid = hilbert(15, int(wx * 2**15), int(wy * 2**15))
    fetch._write(tmp_path / "p.pmtiles", [(tid, 1, len(data), 0)], data, (17, 59, 19, 60), [15], 1)
    tiles = Tiles(tmp_path / "p.pmtiles")
    laid = places.collect(tiles, (*spot(0, 0), *spot(4095, 4095)), ["skyddsrum", "apotek"])
    assert [(p.layer, p.name) for p in laid.every] == [("apotek", "Apoteket")]
    assert laid.layers == ["apotek"]  # no shelters have been fetched
    (f,) = places.near(tiles, laid, spot(1000, 2000))
    assert f["lager"] == "apotek" and 100 < f["meter"] < 200


# --- places of one's own, out of Excel ------------------------------------------------------


def workbook(path, sheets, state="visible"):
    """An Excel file with ``sheets``: {name: rows}; text is shared, numbers are numbers."""
    import zipfile
    from xml.sax.saxutils import escape

    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    shared, names, links = [], "", ""
    path.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        for n, (name, rows) in enumerate(sheets.items(), 1):
            body = ""
            for r, row in enumerate(rows, 1):
                cells = ""
                for c, v in enumerate(row):
                    if v is None:
                        continue
                    if isinstance(v, str):
                        shared.append(v)
                        v, kind = len(shared) - 1, ' t="s"'
                    else:
                        kind = ""
                    cells += f'<c r="{chr(65 + c)}{r}"{kind}><v>{v}</v></c>'
                body += f'<row r="{r}">{cells}</row>' if cells else ""
            zf.writestr(
                f"xl/worksheets/sheet{n}.xml",
                f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData></worksheet>',
            )
            names += f'<sheet name="{name}" sheetId="{n}" state="{state}" r:id="rId{n}"/>'
            links += f'<Relationship Id="rId{n}" Target="worksheets/sheet{n}.xml"/>'
        zf.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>{names}</sheets></workbook>',
        )
        zf.writestr("xl/_rels/workbook.xml.rels", f"<Relationships>{links}</Relationships>")
        words = "".join(f"<si><r><t>{escape(t)}</t></r></si>" for t in shared)
        zf.writestr("xl/sharedStrings.xml", f'<sst xmlns="{main}">{words}</sst>')


def degrees(*at):
    from rmink.karta.tiles import lonlat

    lon, lat = lonlat(*spot(*at))
    return float(lat), float(lon)


@pytest.fixture
def brunnar(tmp_path):
    """Two wells: one closed and near, one open and farther away."""
    near, far = degrees(1200, 1010), degrees(2500, 1010)
    workbook(tmp_path / "egna" / "Brunnar.xlsx", {"Blad1": [
        ["Kommunens brunnar"],
        [],
        ["Objekt", "Typ", "Latitud", "Longitud", "Status", "Kapacitet"],
        ["Brunn 1", "Brunn", *near, "Stängd", None],
        ["Brunn 2", "Brunn", *far, None, 40],
    ]})  # fmt: skip
    return tmp_path / "egna"


def test_a_mark_may_have_two_letters(home, mapfile, tmp_path):
    workbook(tmp_path / "egna" / "Lopp.xlsx", {"Blad1": [
        ["Namn", "Slag", "Lat", "Lon", "Tecken"],
        ["Starten", "Start och mål", *degrees(1200, 1010), "sm."],
        ["Tältet", "Vätska", *degrees(2500, 1010), "v"],
    ]})  # fmt: skip
    assert own.describe(own.load()) == ["Start och mål (SM): 1", "Vätska (V): 1"]
    made = workflow.new("Tecken", mapfile, tmp_path / "t.rmdoc", centre=(LON, LAT), radius_km=1.0)
    workflow.send(made, "Tecken", home)
    page = text_of(home, "Tecken", "karta")
    assert "SM" in page and "Start och mål" in page


def test_a_sheet_is_read_by_what_its_columns_are_called(brunnar):
    sheets = own.load()
    assert not sheets.wrong and [r.name for r in sheets.rows] == ["Brunn 1", "Brunn 2"]
    assert [(r.open, r.room) for r in sheets.rows] == [(False, 0), (True, 40)]
    assert sheets.rows[1].at == pytest.approx(spot(2500, 1010))
    assert own.describe(sheets) == ["Brunn (R): 2"]  # B is the fire stations'


def test_what_cannot_be_read_is_said_with_its_row(tmp_path):
    egna = tmp_path / "egna"
    workbook(egna / "Fel.xlsx", {"Blad1": [
        ["Namn", "Lat", "Lon", "Adress", "Ort"],
        ["Exempel: x", 1, 2],
        ["a", 1.5, 2.5],
        ["b", "hej", "18"],
        ["c", None, None, "Storgatan 3"],
        ["d", None, None, "Storgatan", "Staden"],
        ["e"],
        ["f", "59,3327", "18,0245"],
    ]})  # fmt: skip
    (egna / "gammal.xls").write_bytes(b"x")
    (egna / "trasig.xlsx").write_bytes(b"x")
    (egna / "~$Fel.xlsx").write_bytes(b"x")
    workbook(egna / "tom.xlsx", {"Blad1": [["Hej"], ["x"]]})
    sheets = own.load()
    assert [(r.name, r.kind) for r in sheets.rows] == [("f", "Fel")]
    said = "\n".join(sheets.wrong)
    for text in ("rad 3: koordinaterna ligger inte i Sverige", "rad 4: koordinaterna är inte tal",
                 "rad 5: orten saknas", "rad 6: adressen", "rad 7: koordinater eller adress saknas",
                 "gammal.xls: spara", "trasig.xlsx: gick inte", "tom.xlsx: hittar"):  # fmt: skip
        assert text in said, text
    assert len(sheets.wrong) == 8


def test_coordinates_are_taken_however_they_are_written(tmp_path):
    egna = tmp_path / "egna"
    egna.mkdir()
    (egna / "a.csv").write_text("Namn;N;E\na;6580822;674032\nb;674 032;6 580 822\n", "cp1252")
    (egna / "b.csv").write_text("Objekt,Koordinater (WGS84)\nc,\"59.330231, 18.059190\"\n"
                                'd,"59,330231 18,059190"\n', "utf-8")  # fmt: skip
    sheets = own.load()
    assert not sheets.wrong and [r.name for r in sheets.rows] == ["a", "b", "c", "d"]
    for r in sheets.rows:  # checked against PROJ
        assert r.at == pytest.approx(world(18.0591897, 59.3302312), abs=2e-9)


def test_kinds_rmink_knows_join_the_public_ones_and_the_rest_get_a_letter():
    row = lambda kind, sign="": own.Row("", "", kind, (0, 0), sign=sign)  # noqa: E731
    keys = own.layer_keys([row("Skyddsrum"), row("matbutik"), row("Brunn"), row("brunn"),
                           row("Reservkraft"), row("Trygghetspunkt", "R")])  # fmt: skip
    assert keys["skyddsrum"] == "skyddsrum" and keys["matbutik"] == "mat"
    signs = {places.layer(k).name: places.layer(k).sign for k in keys.values()}
    assert signs["Trygghetspunkt"] == "R"  # the one asked for
    assert len({s for n, s in signs.items() if n != "Skyddsrum"}) == 4


def test_an_address_is_found_in_the_map_file_alone(tmp_path):
    def points(name, items, keys):
        layer, values = part(1, name) + number(15, 2) + number(5, 4096), []
        for at, about in items:
            tags = b""
            for k, v in about.items():
                tags += varint(keys.index(k)) + varint(len(values))
                values.append(v)
            point = b"".join(varint(v) for v in (9, zigzag(at[0]), zigzag(at[1])))
            layer += part(2, part(2, tags) + number(3, 1) + part(4, point))
        layer += b"".join(part(3, k.encode()) for k in keys)
        return part(3, layer + b"".join(part(4, part(1, v.encode())) for v in values))

    houses = points(b"buildings", [((1500, 1080), {"addr_housenumber": "5"}),
                                   ((1500, 3080), {"addr_housenumber": "5"})],
                    ["addr_housenumber"])  # fmt: skip
    town = points(b"places", [((2000, 2000), {"name": "Staden"})], ["name"])
    data = gzip.compress(tile(STREETS) + houses + town)
    wx, wy = world(LON, LAT)
    tid = hilbert(15, int(wx * 2**15), int(wy * 2**15))
    fetch._write(tmp_path / "p.pmtiles", [(tid, 1, len(data), 0)], data, (17, 59, 19, 60), [15], 1)
    (tmp_path / "egna").mkdir()
    (tmp_path / "egna" / "Lokaler.csv").write_text(
        "Namn;Adress;Ort\na;Södra gatan 5;Staden\nb;Södra gatan 9;123 45 Staden\n"
        "c;Norra gatan 5, Staden;\nd;Norra gatan 5;Byn\n", "utf-8")  # fmt: skip
    area = (*spot(0, 0), *spot(4095, 4095))
    laid, lost = own.lay(own.load(), Tiles(tmp_path / "p.pmtiles"), area)
    assert [p.name for p in laid] == ["a", "c"]
    assert (laid[0].x, laid[0].y) == pytest.approx(spot(1500, 3080), abs=1e-9)
    assert len(lost) == 2 and "i Byn" in lost[0] and "Södra gatan 9" in lost[1]


def test_ones_own_places_are_laid_out_and_found_near(home, brunnar, mapfile, tmp_path):
    said = []
    made = workflow.new("Egen", mapfile, tmp_path / "e.rmdoc", centre=(LON, LAT), radius_km=1.0,
                        tell=said.append)  # fmt: skip
    workflow.send(made, "Egen", home)
    assert said == ["2 av 2 egna platser ligger på kartan."]
    page = text_of(home, "Egen", "karta")
    assert "Brunn" in page and "Tomt: stängt" in page
    x, y = on_page(info_of(home, "Egen", "karta"), spot(1050, 1000))
    draw(home, "Egen", "karta", cross((x, y)))
    r = workflow.look(workflow.State.load("Egen"), home)
    (f,) = r.records[0]["närmast"]
    assert f["namn"] == "Brunn 2" and f["egen"] and f["platser"] == 40  # the near one is closed
    first = pymupdf.open("pdf", pdf_of(home, "Egen 01"))[1].get_text()
    assert "Från 1 till brunn: Norra gatan" in first


def test_a_part_of_town_keeps_its_name_among_the_marks():
    """A mark on the very place of the name moves the name, and does not remove it."""
    from rmink.karta import draw as drawing

    class Town:
        def layers(self, z, x, y, want=None):
            mine = (z, x, y) == (14, *(int(v * 2**14) for v in world(LON, LAT)))
            about = {"kind": "neighbourhood", "kind_detail": "suburb", "name": "Holmen"}
            return {"places": (4096, [(1, about, [[(2000, 2000)]])])} if mine else {}

    n = 2**14
    at = [(int(v * n) + 2000 / 4096) / n for v in world(LON, LAT)]
    half = 0.5 / n
    area = (at[0] - half, at[1] - half, at[0] + half, at[1] + half)
    key = places.own_layer("Brunn", "R")
    laid = places.Places([key], [places.Place(key, *at, "Brunn 1", own=True)])
    doc = pymupdf.open()
    page = doc.new_page(width=445, height=594)
    canvas = _canvas(page)
    m = drawing.Map(canvas, Town(), (42, 47, 409, 414), area, 0, laid)
    m.draw()
    canvas.commit()
    (name,) = page.search_for("Holmen")
    (mark,) = [w for w in page.get_text("words") if w[4] == "R"]
    assert not name.intersects(pymupdf.Rect(mark[:4]))


def _canvas(page):
    from rmink import pages

    return next(v for v in vars(pages).values()
                if isinstance(v, type) and hasattr(v, "draw_polyline"))(page)  # fmt: skip


def test_a_map_from_before_the_sheet_answers_with_it(home, brunnar):
    x, y = on_page(info_of(home, "Staden", "karta"), spot(1050, 1000))
    draw(home, "Staden", "karta", cross((x, y)))
    r = workflow.look(workflow.State.load("Staden"), home)
    assert [f["namn"] for f in r.records[0]["närmast"]] == ["Brunn 2"]


def test_ones_own_places_are_not_in_the_picture_that_is_sent_away(home, brunnar, mapfile,
                                                                  tmp_path):  # fmt: skip
    import io

    from PIL import Image

    made = workflow.new("Egen", mapfile, tmp_path / "e.rmdoc", centre=(LON, LAT), radius_km=1.0)
    workflow.send(made, "Egen", home)
    info = info_of(home, "Egen", "karta")
    p = on_page(info, spot(2000, 2000))
    draw(home, "Egen", "karta", cross(p))
    reading = read.read(workflow._get(home, "Egen"), DEVICE)
    page = reading.pages[0]
    png = read.picture(reading, page, {"s1": page.marks[0]})
    shot = np.array(Image.open(io.BytesIO(png)).convert("L"))
    k = 150 / 72
    x0, y0, x1, y1 = (int(v * k) for v in info["box"])
    over = shot[y0:y1, x0:x1].copy()
    assert over.min() < 100  # the cross is there
    cx, cy = int(p[0] * k) - x0, int(p[1] * k) - y0
    over[cy - 30 : cy + 30, cx - 30 : cx + 30] = 255
    assert over.min() == 255  # and nothing else: no map, no wells
    assert shot[y1 + 4 : y1 + int(44 * k), x0:x1].min() == 255  # nor what they are called


def test_ones_own_places_do_not_leave_through_the_tools(home, brunnar, monkeypatch):
    pytest.importorskip("mcp")
    from rmink import mcp_server

    x, y = on_page(info_of(home, "Staden", "karta"), spot(1050, 1000))
    draw(home, "Staden", "karta", cross((x, y)))
    monkeypatch.setattr(workflow, "way", lambda via: home)
    said = mcp_server.answer_karta(texts={}, name="Staden")
    assert said["sent_as"] and "Brunn" not in json.dumps(said, ensure_ascii=False)


def test_the_template_is_put_in_the_folder_and_holds_nothing(tmp_path):
    r = CliRunner().invoke(cli.app, ["karta", "platser", "--mall"])
    assert r.exit_code == 0 and "Egna platser.xlsx" in r.output, r.output
    sheets = own.load()
    assert sheets.files == ["Egna platser.xlsx"] and not sheets.rows and not sheets.wrong
    (tmp_path / "egna" / own.TEMPLATE).write_bytes(b"min egen")
    r = CliRunner().invoke(cli.app, ["karta", "platser", "--mall"])
    assert "ändrades inte" in r.output
    assert (tmp_path / "egna" / own.TEMPLATE).read_bytes() == b"min egen"


def test_a_list_to_start_from_is_written_once_and_read_back(tmp_path):
    items = [("Holmens skola", "school", (1000, 1100)), ("Holmens skola", "school", (1020, 1100)),
             ("", "toilets", (3000, 3000)), ("Bänk & bord", "bench", (500, 500)),
             ("S:t Olofs kyrka", "place_of_worship", (2000, 900)),
             ("Moskén", "place_of_worship", (2000, 3100))]  # fmt: skip
    layer = part(1, b"pois") + number(15, 2) + number(5, 4096)
    values = []
    for name, kind, at in items:
        values += [name or "-", kind]
        tags = b"".join(map(varint, (*((0, len(values) - 2) if name else ()), 1, len(values) - 1)))
        point = b"".join(varint(v) for v in (9, zigzag(at[0]), zigzag(at[1])))
        layer += part(2, part(2, tags) + number(3, 1) + part(4, point))
    layer += part(3, b"name") + part(3, b"kind")
    layer += b"".join(part(4, part(1, v.encode())) for v in values)
    data = gzip.compress(tile(STREETS) + part(3, layer))
    wx, wy = world(LON, LAT)
    tid = hilbert(15, int(wx * 2**15), int(wy * 2**15))
    fetch._write(tmp_path / "p.pmtiles", [(tid, 1, len(data), 0)], data, (17, 59, 19, 60), [15], 1)
    tiles, area = Tiles(tmp_path / "p.pmtiles"), (*spot(0, 0), *spot(4095, 4095))
    path = own.start_list(tiles, area, "Holmen")
    assert path == tmp_path / "egna" / "Holmen platser.xlsx"
    sheets = own.load()
    assert not sheets.wrong
    assert {(r.name, r.kind) for r in sheets.rows} == {
        ("Holmens skola", "Skola"), ("Toalett", "Toalett"), ("S:t Olofs kyrka", "Kyrka"),
        ("Moskén", "Trossamfund")}  # fmt: skip
    toilet = next(r for r in sheets.rows if r.kind == "Toalett")
    assert toilet.at == pytest.approx(spot(3000, 3000), abs=2e-8)
    assert own.start_list(tiles, area, "Holmen") is None  # never written over
    assert own.start_list(tiles, area, "Grannen") is None  # all of it is in the first


def test_a_map_from_before_gets_its_list_once(sweden, monkeypatch):
    code = here(3)
    draw(sweden, "Sverige", f"s{code}", [ring(*at_town(sweden, code), 6)])
    (made,) = workflow.look(workflow.State.load("Sverige"), sweden).maps
    assert made.listed
    asked = []
    monkeypatch.setattr(own, "start_list", lambda tiles, area, name, laid=(): asked.append(name))
    made.listed = False
    made.save()
    workflow.start_lists(workflow.State.every(), print)
    workflow.start_lists(workflow.State.every(), print)
    assert asked == [made.name]  # nor for a map made from a file of one's own


# --- Sweden, and maps fetched from the net ---------------------------------------------------


def with_town(name, at, people):
    """The streets' tile with a town in it."""
    places = part(1, b"places") + number(15, 2) + number(5, 4096)
    point = b"".join(varint(v) for v in (9, zigzag(at[0]), zigzag(at[1])))
    tags = b"".join(map(varint, (0, 0, 1, 1, 2, 2)))
    places += part(2, part(2, tags) + number(3, 1) + part(4, point))
    places += b"".join(part(3, k) for k in (b"name", b"kind", b"population"))
    places += part(4, part(1, name.encode())) + part(4, part(1, b"locality"))
    places += part(4, number(5, people))
    return tile(STREETS) + part(3, places)


@pytest.fixture(scope="module")
def planet(tmp_path_factory):
    """The world: the same town in one tile of every zoom, and a file that is served in parts."""
    import http.server
    import re
    import threading

    from rmink.karta import fetch

    path = tmp_path_factory.mktemp("varlden") / "varlden.pmtiles"
    wx, wy = world(LON, LAT)
    entries, blob, zooms = [], b"", [6, 7, 8, 10, 12, 14, 15]
    for z in zooms:
        data = gzip.compress(with_town("Staden", (2000, 2000), 50_000))
        entries.append((hilbert(z, int(wx * 2**z), int(wy * 2**z)), 1, len(data), len(blob)))
        blob += data
    fetch._write(path, sorted(entries), blob, (-180, -85, 180, 85), zooms, len(entries))
    whole = path.read_bytes()

    class Handler(http.server.BaseHTTPRequestHandler):
        asked: list = []

        def log_message(self, *args):
            pass

        def do_GET(self):
            self.asked.append(self.path)
            found = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
            if self.path != "/varlden.pmtiles" or not found:
                self.send_error(404)
                return
            a, b = (int(v) for v in found.groups())
            self.send_response(206)
            self.end_headers()
            self.wfile.write(whole[a : b + 1])

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/varlden.pmtiles"
    server.shutdown()


@pytest.fixture
def sweden(home, planet, monkeypatch, tmp_path):
    """The map of Sweden on the tablet, its tiles fetched from the world."""
    monkeypatch.setenv(fetch.ENV, planet)
    other = workflow.State.load("Staden")
    other.centre = []
    other.save()
    made = workflow.new_sverige(tmp_path / "Sverige.rmdoc", theme="trygghet")
    workflow.send(made, "Sverige", home)
    return home


def here(depth):
    """The number of the page of Sweden with the town on it."""
    wx, wy = world(LON, LAT)
    every = sverige.squares() | sverige.closer(Tiles(workflow._data() / "sverige.pmtiles"))
    return next(c for c, a in every.items()
                if len(c) == depth and a[0] <= wx <= a[2] and a[1] <= wy <= a[3])  # fmt: skip


def at_town(via, code):
    info = info_of(via, "Sverige", f"s{code}")
    return on_page(info, world(LON, LAT))


def test_the_squares_are_those_with_sweden_in_them():
    codes = sverige.squares()
    assert "" in codes and 150 < len(codes) < 300
    for lon, lat, inside in ((18.07, 59.33, True), (18.3, 57.64, True), (20.2, 67.86, True),
                             (10.0, 64.5, False), (25.0, 60.2, False)):  # fmt: skip
        x, y = world(lon, lat)
        found = [c for c, a in codes.items()
                 if len(c) == 3 and a[0] <= x <= a[2] and a[1] <= y <= a[3]]  # fmt: skip
        assert bool(found) == inside, (lon, lat)


def test_a_town_has_pages_closer_by_and_a_button_to_them(sweden, planet):
    every = sverige.closer(Tiles(workflow._data() / "sverige.pmtiles"))
    code = next(c for c in every if len(c) == 5)
    info = info_of(sweden, "Sverige", f"s{code}")
    assert 5000 < _width_of(info) < 9000 and info["depth"] == 5
    doc = pymupdf.open("pdf", pdf_of(sweden, "Sverige"))
    (index,) = [p for p in doc if "Tryck på en stad" in p.get_text()]
    (button,) = index.search_for("Staden")
    link = next(k for k in index.get_links() if pymupdf.Rect(k["from"]).intersects(button))
    assert f"{code[:4]} Staden" in doc[link["page"]].get_text()


def _width_of(info):
    return (info["area"][2] - info["area"][0]) * metre()


def test_the_largest_towns_go_first_when_there_is_no_room_for_all(monkeypatch):
    spots = [(100_000 - n, f"Stad {n}", world(13.5 + n % 10 / 2, 56.5 + n // 10 / 2))
             for n in range(60)]  # fmt: skip
    monkeypatch.setattr(sverige, "towns", lambda *_: spots)
    every = sverige.closer(None)
    monkeypatch.setattr(sverige, "TOWNS", ((15_000, 3000, 10, 5), (45_000, 1500, 6, 7)))
    few = sverige.closer(None)
    assert [sum(len(c) == n for c in few) for n in (4, 5)] == [5, 7] and set(few) <= set(every)
    x, y = spots[0][2]
    assert any(a[0] <= x <= a[2] and a[1] <= y <= a[3] for a in few.values())


def test_a_ring_on_the_page_of_a_town_is_the_middle_of_the_map(sweden):
    code = here(4)
    x, y = at_town(sweden, code)
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 8)])
    (made,) = workflow.look(workflow.State.load("Sverige"), sweden).maps
    assert made.centre == pytest.approx([LON, LAT], abs=0.002)


def test_distances_over_the_round_earth():
    assert sverige.metres((18.0686, 59.3293), (11.9746, 57.7089)) == pytest.approx(398e3, rel=0.01)


def test_tiles_come_out_of_the_world_as_they_were(planet, tmp_path):
    big = Tiles(fetch.Remote(planet))
    wx, wy = world(LON, LAT)
    key = (15, int(wx * 2**15), int(wy * 2**15))
    out = tmp_path / "del.pmtiles"
    fetch.extract(big, [key, (15, 0, 0)], (17, 59, 19, 60), out)
    small = Tiles(out)
    assert small.layers(*key) == big.layers(*key) and small.layers(15, 0, 0) == {}
    assert small.bounds == (17, 59, 19, 60)
    with pytest.raises(KartaError, match="ingen karta"):
        fetch.extract(big, [(15, 0, 0)], (0, 0, 1, 1), tmp_path / "tom.pmtiles")


def test_an_archive_with_very_many_tiles(tmp_path):
    rng = np.random.default_rng(2)
    ids = sorted(set(rng.integers(1, 10**9, 30_000).tolist()))
    entries = [(tid, 1, 1 + n % 900, n * 1000) for n, tid in enumerate(ids)]
    fetch._write(tmp_path / "x.pmtiles", entries, b"", (0, 0, 1, 1), [15], len(ids))
    t = Tiles(tmp_path / "x.pmtiles")
    assert 127 + t.root_len <= 16_384
    assert all(t.find(tid) == (at, n) for tid, _, n, at in entries[::97])


def test_the_newest_map_of_the_world_is_looked_up(planet, monkeypatch):
    import datetime as dt

    monkeypatch.delenv(fetch.ENV, raising=False)
    asked, real = [], fetch.Remote

    class Days(fetch.Remote):
        def piece(self, at, n):
            asked.append(self.url.rsplit("/", 1)[1])
            if "20261217" not in self.url:
                raise urllib.error.HTTPError(self.url, 404, "", {}, None)
            return real(planet).piece(at, n)

    monkeypatch.setattr(fetch, "Remote", Days)
    fetch.world_map(dt.date(2026, 12, 19))
    assert asked[:3] == ["20261219.pmtiles", "20261218.pmtiles", "20261217.pmtiles"]


def test_a_ring_on_sweden_fetches_a_map_that_is_watched_too(sweden):
    code = here(3)
    assert code in info_of(sweden, "Sverige", f"s{code}")["title"]
    x, y = at_town(sweden, code)
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 6)])
    said, seen = [], []
    for n, r in enumerate(workflow.watch(workflow.State.load("Sverige"), sweden, 0, rounds=6,
                                         tell=said.append)):  # fmt: skip
        seen.append(r)
        if not n:  # ask something on the map that came
            (made,) = r.maps
            assert made.name == "Staden 2"  # there is one called Staden on this computer
            info = info_of(sweden, "Staden 2", "karta")
            a, b = on_page(info, spot(500, 500)), on_page(info, spot(3500, 3500))
            draw(sweden, "Staden 2", "karta", [line(a, b)])
    assert seen[1].sent == "/rmink/Karta/Staden 2 01"
    assert any("Hämtar" in s for s in said)
    made = workflow.State.load("Staden 2")
    assert made.theme == "trygghet" and made.centre[1] == pytest.approx(LAT, abs=0.01)
    again = workflow.look(workflow.State.load("Sverige"), sweden)
    assert again.empty and "redan en karta" in again.notes[0]


def test_a_second_ring_at_the_same_place_fetches_nothing(sweden):
    code = here(3)
    x, y = at_town(sweden, code)
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 6)])
    state = workflow.State.load("Sverige")
    assert workflow.look(state, sweden).maps
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 7)])
    r = workflow.look(state, sweden)
    assert not r.maps and "finns redan" in r.notes[0]
    next(sweden.root.rglob("Staden 2.rmdoc")).unlink()  # removed on the tablet
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 8)])
    assert [m.name for m in workflow.look(state, sweden).maps] == ["Staden 2"]
    assert sweden.get("/rmink/Karta/Staden 2")


def test_a_ring_from_too_far_away_is_said_so(sweden):
    x, y = at_town(sweden, here(1))
    draw(sweden, "Sverige", f"s{here(1)}", [ring(x, y, 12)])
    state = workflow.State.load("Sverige")
    r = workflow.look(state, sweden)
    assert "gå närmare" in r.unclear[0] and r.sent == "/rmink/Karta/Sverige 01"


def test_a_ring_waits_for_the_net(sweden, monkeypatch, planet):
    code = here(3)
    x, y = at_town(sweden, code)
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 6)])
    monkeypatch.setenv(fetch.ENV, "http://127.0.0.1:9/borta.pmtiles")
    monkeypatch.setattr(fetch.time, "sleep", lambda _: None)
    state = workflow.State.load("Sverige")
    seen = list(workflow.watch(state, sweden, 0, rounds=4))
    assert len(seen) == 1 and "väntar tills datorn har nät" in seen[0].notes[0]
    monkeypatch.setenv(fetch.ENV, planet)
    assert workflow.look(state, sweden).maps


def test_a_fetched_map_that_does_not_arrive_is_made_again(sweden, monkeypatch):
    code = here(3)
    x, y = at_town(sweden, code)
    draw(sweden, "Sverige", f"s{code}", [ring(x, y, 6)])
    state, send = workflow.State.load("Sverige"), workflow.send

    def away(*args):
        raise KartaError("Plattan svarar inte.")

    monkeypatch.setattr(workflow, "send", away)
    with pytest.raises(TransportError):
        workflow.look(state, sweden)
    monkeypatch.setattr(workflow, "send", send)
    assert workflow.look(state, sweden).maps[0].name == "Staden 2"


def test_a_line_on_sweden_is_the_distance(sweden):
    info = info_of(sweden, "Sverige", "s")
    a, b = (on_page(info, world(*p)) for p in ((18.07, 59.33), (11.97, 57.71)))
    draw(sweden, "Sverige", "s", [line(a, b)])
    (r,) = workflow.look(workflow.State.load("Sverige"), sweden).answers
    assert r["rakt"] == pytest.approx(398e3, rel=0.02) and r["vägar"] == []
    page = pymupdf.open("pdf", pdf_of(sweden, "Sverige 01"))[1].get_text()
    assert "Fågelvägen" in page and "km" in page


def test_a_map_that_has_not_changed_is_not_fetched_again(home):
    fetched = []

    class Stamped(FolderTransport):
        stamps = "1"

        def stamp(self, path):
            return self.stamps if path == "/rmink/Karta/Staden" else None

        def get(self, path):
            fetched.append(path)
            return super().get(path)

    via = Stamped(str(home.root))
    state = workflow.State.load("Staden")
    list(workflow.watch(state, via, 0, rounds=6))
    assert len(fetched) == 2
    ask(home)
    via.stamps = "2"
    assert [r.sent for r in workflow.watch(state, via, 0, rounds=3)]


def test_sweden_from_the_command_line(home, planet, monkeypatch, tmp_path):
    monkeypatch.setenv(fetch.ENV, planet)
    via = f"folder:{tmp_path / 'platta'}"
    args = ["karta", "sverige", "--tema", "trygghet", "-o", str(tmp_path / "S.rmdoc"), "--send",
            "--via", via]  # fmt: skip
    r = CliRunner().invoke(cli.app, args)
    assert r.exit_code == 0 and "/rmink/Karta/Sverige" in r.output, r.output
    args[3] = "finnsinte"
    assert CliRunner().invoke(cli.app, args).exit_code == 1


# --- a tablet that comes and goes ----------------------------------------------------------


class Sleepy:
    """A transport that does not answer for a number of calls."""

    name = "sleepy"

    def __init__(self, via, asleep):
        self.via, self.asleep = via, asleep

    def __getattr__(self, name):
        getattr(self.via, name)  # what the transport cannot do, this one cannot either

        def call(*args, **kw):
            if self.asleep > 0:
                self.asleep -= 1
                raise TransportError("Plattan svarar inte")
            return getattr(self.via, name)(*args, **kw)

        return call


def test_a_round_is_tried_again_when_the_tablet_sleeps(home):
    ask(home)
    assert workflow.look(workflow.State.load("Staden"), Sleepy(home, 3)).sent


def test_a_tablet_that_stays_away_is_said_so_and_nothing_is_lost(home):
    ask(home)
    with pytest.raises(KartaError, match="Väck den"):
        workflow.look(workflow.State.load("Staden"), Sleepy(home, 99))
    assert workflow.State.load("Staden").number == 0
    assert workflow.look(workflow.State.load("Staden"), home).answers


def test_watching_makes_a_case_when_something_is_drawn_not_when_it_is_rubbed_out(home):
    info = info_of(home, "Staden", "karta")
    a, b = (on_page(info, spot(*p)) for p in ((1000, 2000), (3000, 2000)))
    steps = {1: [*cross(a), *cross(b)], 4: cross(a), 7: [], 10: cross(b)}
    seen, rounds = [], 0

    class Pen(FolderTransport):
        def stamp(self, path):
            nonlocal rounds
            if path.endswith("/Staden"):
                rounds += 1
                if rounds in steps:
                    draw(home, "Staden", "karta", steps[rounds])
                return str(rounds)
            return None

    for r in workflow.watch(workflow.State.load("Staden"), Pen(str(home.root)), 0, rounds=14):
        seen.append((r.sent, len(r.records)))
    assert seen == [("/rmink/Karta/Staden 01", 2), ("/rmink/Karta/Staden 02", 1)]


def test_watching_waits_for_the_pen_and_lives_through_sleep(home):
    ask(home)
    seen = list(workflow.watch(workflow.State.load("Staden"), Sleepy(home, 2), 0, rounds=6))
    assert "försöka" in seen[0] and seen[1] == "Plattan svarar igen."
    (r,) = seen[2:]
    assert r.sent == "/rmink/Karta/Staden 01"


def test_watching_stops_when_the_map_is_gone(home):
    state = workflow.State.load("Staden")
    for file in home.root.rglob("Staden.rmdoc"):
        file.unlink()
    with pytest.raises(KartaError):
        list(workflow.watch(state, home, 0, rounds=2))


def test_new_fields_from_the_tablet_are_not_warned_about_every_time(caplog):
    import logging

    log = logging.getLogger("rmscene.tagged_block_reader")
    with caplog.at_level(logging.WARNING):
        log.warning("Some data has not been read. The data may have been written using ...")
        log.warning("Something else")
    assert [r.message for r in caplog.records] == ["Something else"]
    with caplog.at_level(logging.DEBUG):
        log.warning("Some data has not been read. The data may have been written using ...")
    assert len(caplog.records) == 2


# --- the commands --------------------------------------------------------------------------


def test_the_commands(home, mapfile, tmp_path):
    run = lambda *a: CliRunner().invoke(cli.app, [str(v) for v in a])  # noqa: E731
    via = f"folder:{tmp_path / 'platta'}"
    made = run("karta", "ny", "Byn", "--kartdata", mapfile, "--mitt", f"{LAT},{LON}", "--radie", 1,
               "--tema", "trygghet", "-o", tmp_path / "Byn.rmdoc", "--send",
               "--via", via)  # fmt: skip
    assert made.exit_code == 0 and "/rmink/Karta/Byn" in made.output, made.output
    assert workflow.State.load("Byn").theme == "trygghet"
    assert "Inget är ritat" in run("karta", "svara", "Byn", "--via", via).output
    ask(home)
    said = run("karta", "svara", "Staden", "--via", via, "--utan-claude")
    assert said.exit_code == 0 and "fågelvägen" in said.output and "väg 2" in said.output
    assert json.loads(run("karta", "lista", "Staden").output)[0]["ärenden"] == 1
    assert run("karta", "svara", "Ingen", "--via", via).exit_code == 1
    assert run("karta", "ny", "X", "--kartdata", tmp_path / "Byn.rmdoc").exit_code == 1
    assert run("karta", "ny", "X", "--kartdata", mapfile, "--mitt", "0,0").exit_code == 1


def test_a_notebook_that_is_no_map_is_said_so(home, tmp_path):
    with pytest.raises(KartaError, match="ingen karta"):
        read.read(b"inte en fil", DEVICE)


def test_the_tools_for_claude(home, monkeypatch):
    from rmink import mcp_server

    monkeypatch.setattr(transport, "default", lambda: home)
    ask(home)
    summary, image = mcp_server.read_karta("Staden")
    assert json.loads(summary)["sidor"][0]["sida"] == "karta" and image
    said = mcp_server.answer_karta({"karta": {"märken": {"f1": {"från": "Hem"}}}}, "Staden")
    assert said["svar"][0]["från"] == "Hem" and len(said["svar"][0]["vägar"]) == 2


# --- what a home is near, and a round of visits --------------------------------------------


def with_places(tmp_path, items):
    """A map file with the streets and ``items``: (name, kind, where in the tile)."""
    layer = part(1, b"pois") + number(15, 2) + number(5, 4096)
    values = []
    for name, kind, at in items:
        values += [name, kind]
        tags = b"".join(map(varint, (0, len(values) - 2, 1, len(values) - 1)))
        point = b"".join(varint(v) for v in (9, zigzag(at[0]), zigzag(at[1])))
        layer += part(2, part(2, tags) + number(3, 1) + part(4, point))
    layer += part(3, b"name") + part(3, b"kind")
    layer += b"".join(part(4, part(1, v.encode())) for v in values)
    data = gzip.compress(tile(STREETS) + part(3, layer))
    wx, wy = world(LON, LAT)
    tid = hilbert(15, int(wx * 2**15), int(wy * 2**15))
    fetch._write(tmp_path / "p.pmtiles", [(tid, 1, len(data), 0)], data, (17, 59, 19, 60), [15], 1)
    return Tiles(tmp_path / "p.pmtiles"), (*spot(0, 0), *spot(4095, 4095))


def test_a_home_gets_the_way_to_the_school_and_the_rest_that_is_near(tmp_path):
    tiles, area = with_places(tmp_path, [
        ("Holmens skola", "school", (3000, 1100)), ("Solen", "kindergarten", (1100, 3000)),
        ("Centralen", "station", (3000, 2900)), ("Boken", "library", (1000, 600)),
        ("Macken", "fuel", (2500, 1000))])  # fmt: skip
    laget = theme.load("laget")
    assert not laget.rutt and "skyddsrum" not in laget.lager
    laid = places.collect(tiles, area, laget.lager)
    assert {p.layer for p in laid.every} == {"skola", "forskola", "station", "bibliotek"}
    found = places.near(tiles, laid, spot(1000, 1000))
    assert [f["lager"] for f in found] == ["skola", "forskola", "station", "bibliotek"]
    school = found[0]
    assert school["namn"] == "Holmens skola" and school["gator"] == ["Norra gatan"]
    signs = [places.layer(k).sign for k in places.LAYERS]
    assert len(set(signs)) == len(signs)
    # the list to start from leaves out what the theme shows anyway
    own.start_list(tiles, area, "Holmen", tuple(laget.lager))
    assert {r.kind for r in own.load().rows} == {"Drivmedel"}


def test_a_round_takes_the_places_in_the_shortest_order(streets, monkeypatch):
    spots = [streets.metres(*spot(*p)) for p in ((1000, 1000), (3000, 3000), (3000, 1000),
                                                 (2000, 1000))]  # fmt: skip
    side = math.dist(spots[0], spots[2])
    order, ways = streets.round(spots)
    assert order == [0, 3, 2, 1]
    far = sum(length(ways[min(a, b), max(a, b)]) for a, b in zip(order, order[1:], strict=False))
    assert far == pytest.approx(2 * side, rel=0.01)
    # without a place to start from it begins at an end, and many places are not all tried
    assert streets.round(spots[1:], fixed=False)[0] in ([0, 1, 2], [2, 1, 0])
    monkeypatch.setattr("rmink.karta.streets.EVERY", 2)
    assert streets.round(spots)[0] == [0, 3, 2, 1]
    assert streets.round(spots[1:], fixed=False)[0] in ([0, 1, 2], [2, 1, 0])


def stop(symbol, at, text=""):
    lon, lat = lonlat(*spot(*at))
    return {"symbol": symbol, "typ": symbol, "lon": float(lon), "lat": lat, "text": text,
            "nära": "", "nr": 0}  # fmt: skip


def test_the_round_of_a_case_numbers_the_visits_in_its_order(mapfile):
    tiles = Tiles(mapfile)
    far, near = stop("kryss", (3000, 3000), "1"), stop("kryss", (2000, 1000), "2 N1")
    start, moved = stop("ruta", (1000, 1000)), stop("pil", (3000, 2000))
    records = [far, moved, near, start]
    route = read.round_of(tiles, records)
    assert [r["nr"] for r in (start, near, far, moved)] == [1, 2, 3, 4] and records[0] is start
    assert route["start"] and [(s["från"], s["till"]) for s in route["sträckor"]] == [
        (1, 2),
        (2, 3),
    ]
    assert route["sträckor"][0]["gator"] == ["Norra gatan"]
    assert route["meter"] == pytest.approx(sum(s["meter"] for s in route["sträckor"]))
    # the order written at the crosses is the other way round, and longer
    assert route["egen"]["ordning"] == [1, 3, 2] and route["egen"]["meter"] > route["meter"]
    assert read.round_of(tiles, [stop("kryss", (1000, 1000))]) is None
    assert "egen" not in read.round_of(tiles, [stop("kryss", (1000, 1000)),
                                              stop("kryss", (3000, 1000), "!!")])  # fmt: skip


def test_a_theme_with_a_round_answers_with_it_first(home, mapfile, tmp_path, monkeypatch):
    made = workflow.new("Vård", mapfile, tmp_path / "v.rmdoc", centre=(LON, LAT), radius_km=1.0,
                        theme="hemtjanst")  # fmt: skip
    workflow.send(made, "Vård", home)
    assert "Utgångspunkt" in text_of(home, "Vård", "karta")
    info = info_of(home, "Vård", "karta")
    a, b, c, d = (on_page(info, spot(*p)) for p in ((1000, 1000), (3000, 3000), (3000, 1000),
                                                    (2000, 1000)))  # fmt: skip
    draw(home, "Vård", "karta", [*cross(b), *square(*a, 9), *cross(c), *cross(d)])
    client = Claude("{}")  # where someone lives is not shown to Claude, whoever asks
    r = workflow.look(workflow.State.load("Vård"), home, client=client)
    assert not client.asked and r.private and not r.notes
    assert [m["typ"] for m in r.records] == ["Utgångspunkt", "Besök", "Besök", "Besök"]
    assert [m["nära"] for m in r.records][1:3] == ["Norra gatan"] * 2
    legs = r.route["sträckor"]
    assert [(s["från"], s["till"]) for s in legs] == [(1, 2), (2, 3), (3, 4)]
    doc = pymupdf.open("pdf", pdf_of(home, "Vård 01"))
    carried = json.loads(doc.embfile_get(read.EMBEDDED))
    assert (
        carried["rutt"]["meter"] == r.route["meter"]
        and "punkter" not in carried["rutt"]["sträckor"][0]
    )
    page = next(p.get_text() for p in doc if "Dagens rutt" in p.get_text())
    assert "3 besök" in page and "Summa" in page and "Start till 2" in page
    assert workflow.State.load("Vård").theme == "hemtjanst"
    from rmink import mcp_server

    monkeypatch.setattr(transport, "default", lambda: home)
    (summary,) = mcp_server.read_karta("Vård")
    assert "privat" in json.loads(summary)["obs"]
    said = mcp_server.answer_karta({}, "Vård")
    assert said["utmärkt"][0] == {"nr": 1, "typ": "Utgångspunkt"} and said["rutt"]["meter"] > 0


def test_a_theme_without_a_round_has_none(home):
    info = info_of(home, "Staden", "karta")
    a, b = (on_page(info, spot(*p)) for p in ((1000, 2000), (3000, 2000)))
    draw(home, "Staden", "karta", [*cross(a), *cross(b)])
    r = workflow.look(workflow.State.load("Staden"), home)
    assert r.route is None and len(r.records) == 2
    assert not any("Dagens rutt" in p.get_text()
                   for p in pymupdf.open("pdf", pdf_of(home, "Staden 01")))  # fmt: skip


def test_a_stretch_of_ones_own_is_drawn_on_every_page_it_crosses(home, mapfile, tmp_path):
    folder = tmp_path / "egna"
    folder.mkdir()
    (a, b), (c, d) = lonlat(*spot(1000, 1500)), lonlat(*spot(3000, 1500))
    (folder / "Banan.gpx").write_text(
        '<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Banan</name><trkseg>'
        f'<trkpt lat="{b}" lon="{a}"/><trkpt lat="{d}" lon="{c}"/></trkseg></trk></gpx>',
        "utf-8",
    )
    way = {"type": "LineString", "coordinates": [[float(a), b], [float(a), b - 0.001]]}
    point = {"type": "Point", "coordinates": [float(a), b]}
    features = [{"type": "Feature", "properties": {}, "geometry": g} for g in (way, point)]
    (folder / "led.geojson").write_text(json.dumps({"features": features}))
    (folder / "trasig.gpx").write_text("<gpx><trk>", "utf-8")
    (folder / "tom.gpx").write_text("<gpx/>", "utf-8")
    sheets = own.load()
    assert [(v.name, len(v.points)) for v in sheets.lines] == [("Banan", 2), ("led", 2)]
    side = math.dist(*(Streets(Tiles(mapfile), (*spot(100, 100), *spot(4000, 4000))).metres(*p)
                       for p in (spot(1000, 1500), spot(3000, 1500))))  # fmt: skip
    assert sheets.lines[0].metres == pytest.approx(side, rel=0.01)
    assert sorted(w.split(":")[0] for w in sheets.wrong) == ["tom.gpx", "trasig.gpx"]
    said = []
    made = workflow.new("Lopp", mapfile, tmp_path / "l.rmdoc", centre=(LON, LAT), radius_km=1.0,
                        tell=said.append)  # fmt: skip
    assert any(s.startswith("Egen sträcka på kartan: Banan") for s in said)
    workflow.send(made, "Lopp", home)
    doc = pymupdf.open("pdf", pdf_of(home, "Lopp"))
    with_it = [n for n, p in enumerate(doc) if "Banan" in p.get_text()]
    # the whole map, the part it goes through and its close-ups, but not every page
    assert with_it[0] == 0 and 3 <= len(with_it) < len(doc) - 1
    assert all(b"[7 3] 0 d" in doc[n].read_contents() for n in with_it)
    assert not any(b"[7 3] 0 d" in p.read_contents() for n, p in enumerate(doc) if n not in with_it)
    assert read.read(workflow._get(home, "Lopp"), DEVICE).own  # the map is veiled for Claude


def test_a_map_needs_no_file_of_ones_own(planet, home, tmp_path, monkeypatch):
    """With only a middle the ground round it is fetched, once."""
    from typer.testing import CliRunner

    from rmink import cli

    def ny(*more):
        out = str(tmp_path / "Hemma.rmdoc")
        return CliRunner().invoke(cli.app, ["karta", "ny", "Hemma", "-o", out, *more])

    monkeypatch.setenv(fetch.ENV, planet)
    here = f"{LAT},{LON}"
    made = ny("--mitt", here, "--radie", "1")
    assert made.exit_code == 0, made.output
    state = workflow.State.load("Hemma")
    assert Path(state.tiles).is_file() and Path(state.tiles).name.endswith("_1.pmtiles")
    monkeypatch.setenv(fetch.ENV, "http://127.0.0.1:9/borta.pmtiles")
    assert ny("--mitt", here, "--radie", "1").exit_code == 0  # it is here already
    without = ny()
    assert without.exit_code == 1 and "--mitt" in without.output
    assert "högst 5 km" in ny("--mitt", here, "--radie", "9").output


def test_the_start_files_name_nothing_on_one_computer():
    files = sorted((Path(__file__).parents[1] / "exempel" / "karta").glob("*/*.command"))
    assert len(files) == 5
    for file in files:
        text = file.read_text(encoding="utf-8")
        assert "ClaudeProjects" not in text and "$HOME/rmink" not in text
        assert 'PY="$TREE/.venv/bin/python"' in text


# Drawn on the tablet: the last side runs on past the corner, and comes back.
TAILED = [
    [(256.9, 322.7), (256.2, 322.1), (255.8, 327.3), (255.4, 331.0), (254.9, 334.2), (254.5, 335.0),
     (254.8, 332.1), (254.5, 331.7)],
    [(254.4, 325.0), (254.5, 323.5), (255.3, 322.6), (256.5, 322.3), (259.3, 321.6), (263.0, 321.7),
     (263.1, 321.9), (262.5, 329.2), (262.5, 332.9), (262.8, 336.0), (262.7, 338.0), (261.9, 336.8),
     (260.7, 335.7), (257.7, 334.5), (254.9, 334.7), (250.9, 335.2), (251.7, 335.2), (253.2, 336.0),
     (254.3, 335.6)],
]  # fmt: skip


def test_the_side_of_a_square_may_run_past_its_corner():
    (mark,) = read.find_marks([np.array(s) for s in TAILED], BOX)
    assert mark.what == "ruta" and np.abs(mark.points[0] - [258, 329]).max() < 4


@pytest.mark.parametrize("h", [7, 12, 20])
@pytest.mark.parametrize("strokes", [
    [[(0, 0), (0, 2)], [(1, 0), (1, 2)], [(0, 1), (1, 1)]],  # H
    [[(0, 0), (0, 2)], [(0, 0), (1, 0), (1, 1), (0, 1)]],  # P
    [[(0, 0), (0, 2)], [(0, 0), (1, 0), (1, 1), (0, 1), (1, 2)]],  # R
    [[(0, 0), (0, 2)], [(0, 0), (0.9, 0.5), (0, 1), (1, 1.5), (0, 2)]],  # B
    [[(0, 2), (0.5, 0), (1, 2)], [(0.2, 1.2), (0.8, 1.2)]],  # A
    [[(0, 0), (0, 1), (1, 1)], [(0.8, 0), (0.8, 2)]],  # 4
    [[(0, 0), (0, 2), (1, 2)], [(0, 0), (1, 0)], [(0, 1), (0.8, 1)]],  # E
    [[(0, 0), (0, 2), (1, 2)], [(1.6, 0), (1.6, 2)]],  # L1
    [[(0, 0), (1, 0), (0, 2), (1, 2)], [(0.2, 1), (0.8, 1)]],  # Z
])  # fmt: skip
def test_writing_is_no_square(strokes, h):
    ink = [np.concatenate([line(np.array(a) * h / 2 + 200, np.array(b) * h / 2 + 200)
                           for a, b in zip(s, s[1:], strict=False)]) for s in strokes]  # fmt: skip
    assert "ruta" not in [m.what for m in read.find_marks(ink, BOX)]
