"""Places of one's own, out of Excel sheets: what no public source has.

Every .xlsx and .csv file in one folder is read each time a map is made or answered, so
a change in Excel is there the next time. Nothing in them is sent anywhere: an address is
looked up in the map file, and the picture that handwriting is read from has no map on it
(see :func:`rmink.karta.read.picture`).

A row needs a place: coordinates (degrees or SWEREF 99 TM, in either order), or a street
address with its town. The other columns may be missing.
"""

from __future__ import annotations

import csv
import datetime as dt
import functools
import io
import json
import math
import os
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

import numpy as np

from rmink.devices import config_dir
from rmink.karta.places import LAYERS, SHELTER, Line, Place, own_layer, pois
from rmink.karta.streets import Streets, _nearest
from rmink.karta.tiles import KartaError, Tiles, lonlat, world

ENV = "RMINK_EGNA_PLATSER"  # the folder with the sheets
TEMPLATE = "Egna platser.xlsx"
EXAMPLE = "exempel:"  # a name that starts so is the template's own row
MOST = 20_000  # rows in a sheet
LARGEST = 50_000_000  # bytes a part of a workbook may unpack to
SWEDEN = (10.0, 55.0, 24.5, 69.5)
FAR = 60.0  # metres from a street that a house with its number may stand

COLUMNS = {
    "namn": "namn name benämning objekt objektnamn beteckning",
    "slag": "slag typ kategori lager objekttyp",
    "lat": "lat latitud latitude breddgrad",
    "lon": "lon long lng longitud longitude längdgrad",
    "n": "n nord north northing x sweref_n swerefn",
    "e": "e ö öst east easting y sweref_e swerefe",
    "koord": "koordinat koordinater position gps",
    "adress": "adress gatuadress besöksadress address",
    "ort": "ort postort stad tätort",
    "antal": "antal platser kapacitet antal_platser",
    "öppet": "öppet status i_drift",
    "tecken": "tecken bokstav symbol",
}
ALIASES = {alias: name for name, every in COLUMNS.items() for alias in every.split()}
CLOSED = {"nej", "n", "no", "0", "falskt", "false", "stängd", "stängt", "ur drift", "avstängd",
          "begränsad", "begränsat"}  # fmt: skip


@dataclass
class Row:
    """A place as it stands in a sheet."""

    where: str  # the file and the row, for whoever corrects it
    name: str
    kind: str
    at: tuple[float, float] | None  # 0 to 1
    address: str = ""
    town: str = ""
    room: int = 0
    open: bool = True
    sign: str = ""


@dataclass
class Sheets:
    rows: list[Row] = field(default_factory=list)
    wrong: list[str] = field(default_factory=list)  # what could not be read, and why
    files: list[str] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)  # from .gpx and .geojson files


def folder() -> Path:
    named = os.environ.get(ENV)
    return Path(named).expanduser() if named else config_dir() / "karta" / "platser"


# --- the sheets ----------------------------------------------------------------------------

MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _xlsx(data: bytes) -> list[tuple[str, list[list[str]]]]:
    """The visible sheets of a workbook as text, read without any library for it."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:

        def part(name: str):
            if zf.getinfo(name).file_size > LARGEST:
                raise ValueError("arket är för stort")
            text = zf.read(name)
            if b"<!DOCTYPE" in text[:2000]:
                raise ValueError("filen har ett innehåll som inte hör hemma i ett ark")
            return ElementTree.fromstring(text)

        def words(node) -> str:  # not the reading aids (rPh) that some sheets have
            return "".join(t.text or "" for path in (f"{MAIN}t", f"{MAIN}r/{MAIN}t")
                           for t in node.findall(path))  # fmt: skip

        names = set(zf.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = [words(si) for si in part("xl/sharedStrings.xml")]
        targets = {r.get("Id"): r.get("Target", "") for r in part("xl/_rels/workbook.xml.rels")}
        out = []
        for sheet in part("xl/workbook.xml").iter(f"{MAIN}sheet"):
            target = targets.get(sheet.get(f"{REL}id"), "")
            path = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
            if sheet.get("state", "visible") != "visible" or path not in names:
                continue
            rows: list[list[str]] = []
            for row in part(path).iter(f"{MAIN}row"):
                number = int(row.get("r") or len(rows) + 1)
                if number > MOST:
                    raise ValueError(f"arket har fler än {MOST} rader")
                rows += [[] for _ in range(number - len(rows))]
                cells = rows[number - 1]
                for cell in row.iter(f"{MAIN}c"):
                    col = len(cells)
                    if letters := re.match(r"[A-Z]+", cell.get("r") or ""):
                        col = functools.reduce(
                            lambda n, c: n * 26 + ord(c) - 64, letters.group(0), 0
                        ) - 1  # fmt: skip
                    value, kind = cell.findtext(f"{MAIN}v") or "", cell.get("t")
                    if kind == "s" and value:
                        value = shared[int(value)]
                    elif kind == "inlineStr":
                        value = words(cell.find(f"{MAIN}is"))
                    elif kind == "e":
                        value = ""
                    if col < 200:
                        cells += [""] * (col + 1 - len(cells))
                        cells[col] = value.strip()
            out.append((sheet.get("name", ""), rows))
        return out


def _csv(data: bytes) -> list[tuple[str, list[list[str]]]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", "replace")
    head = text[:4000]
    mark = max(";\t,", key=head.count)
    rows = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text), delimiter=mark)]
    if len(rows) > MOST:
        raise ValueError(f"filen har fler än {MOST} rader")
    return [("", rows)]


def _header(rows: list[list[str]]) -> tuple[int, dict[str, int]] | None:
    """The row with the names of the columns, and where each one is."""
    for n, row in enumerate(rows[:20]):
        found: dict[str, int] = {}
        for i, text in enumerate(row):
            key = re.sub(r"\s*[(\[].*$", "", text.lower()).strip(" :*")
            if name := ALIASES.get(key.replace(" ", "_")):
                found.setdefault(name, i)
        if (
            {"lat", "lon"} <= found.keys()
            or {"n", "e"} <= found.keys()
            or ({"koord", "adress"} & found.keys())
        ):
            return n, found
    return None


# --- where a row is ------------------------------------------------------------------------


def from_sweref(north: float, east: float) -> tuple[float, float]:
    """SWEREF 99 TM to longitude and latitude (Gauss-Krüger, the GRS 80 ellipsoid)."""
    axis, flat = 6378137.0, 1 / 298.257222101
    e2, n = flat * (2 - flat), flat / (2 - flat)
    round_ = axis / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    xi, eta = north / (0.9996 * round_), (east - 500_000) / (0.9996 * round_)
    deltas = (n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96, n**2 / 48 + n**3 / 15, 17 * n**3 / 480)
    x, y = xi, eta
    for k, delta in enumerate(deltas, 1):
        x -= delta * math.sin(2 * k * xi) * math.cosh(2 * k * eta)
        y -= delta * math.cos(2 * k * xi) * math.sinh(2 * k * eta)
    phi = math.asin(math.sin(x) / math.cosh(y))
    s2 = math.sin(phi) ** 2
    e4, e6 = e2**2, e2**3
    lat = phi + math.sin(phi) * math.cos(phi) * (
        (e2 + e4 + e6) - (7 * e4 + 17 * e6) / 6 * s2 + 224 * e6 / 120 * s2**2
    )
    return 15 + math.degrees(math.atan2(math.sinh(y), math.cos(x))), math.degrees(lat)


def _number(text: str) -> float:
    return float(re.sub(r"[\s\u00a0°]", "", text).replace(",", "."))


def place_of(a: float, b: float) -> tuple[float, float]:
    """Longitude and latitude of two numbers: the larger is always the northward one."""
    north, east = max(a, b), min(a, b)
    if 6_100_000 < north < 7_700_000 and 200_000 < east < 950_000:
        east, north = from_sweref(north, east)
    if not (SWEDEN[0] <= east <= SWEDEN[2] and SWEDEN[1] <= north <= SWEDEN[3]):
        raise ValueError("koordinaterna ligger inte i Sverige")
    return east, north


def _pair(text: str) -> tuple[float, float]:
    """Two numbers in one cell: "59.33, 18.02", "59,33 18,02" or "6580822 674032"."""
    found = re.findall(r"\d+(?:[.,]\d+)?", text)
    if len(found) != 2:
        raise ValueError(f'koordinaten "{text}" gick inte att läsa')
    return _number(found[0]), _number(found[1])


def _rows(title: str, sheet: str, rows: list[list[str]], out: Sheets, several: bool) -> bool:
    if not (head := _header(rows)):
        return False
    first, cols = head
    for n, row in enumerate(rows[first + 1 :], first + 2):

        def cell(name: str, row=row) -> str:
            i = cols.get(name, -1)
            return row[i] if 0 <= i < len(row) else ""

        if not any(row) or cell("namn").lower().startswith(EXAMPLE):
            continue
        where = f"{title}{f', {sheet}' if several else ''}, rad {n}"
        try:
            at = None
            if cell("lat") and cell("lon"):
                at = place_of(_number(cell("lat")), _number(cell("lon")))
            elif cell("n") and cell("e"):
                at = place_of(_number(cell("n")), _number(cell("e")))
            elif cell("koord"):
                at = place_of(*_pair(cell("koord")))
            address, _, town = cell("adress").partition(",")
            town = re.sub(r"^\s*[\d\s]+", "", cell("ort") or town).strip()
            if at is None and not address.strip():
                raise ValueError("koordinater eller adress saknas")
            if at is None and not town:
                raise ValueError("orten saknas till adressen")
            if at is None and not re.search(r"\d", address):
                raise ValueError(f'adressen "{address.strip()}" har inget husnummer')
        except ValueError as e:
            said = str(e)
            if "could not convert" in said:
                said = "koordinaterna är inte tal"
            out.wrong.append(f"{where}: {said}.")
            continue
        room = re.match(r"\d+", re.sub(r"[\s\u00a0]", "", cell("antal")))
        kind = cell("slag") or (sheet if several else Path(title).stem)
        out.rows.append(Row(
            where, cell("namn"), kind.strip(), world(*at) if at else None, address.strip(), town,
            int(room.group(0)) if room else 0, cell("öppet").lower() not in CLOSED,
            "".join(c for c in cell("tecken") if c.isalnum())[:2].upper(),  # one letter or two
        ))  # fmt: skip
    return True


def load() -> Sheets:
    """Every row of every sheet in the folder."""
    out, where = Sheets(), folder()
    if not where.is_dir():
        return out
    for path in sorted(where.iterdir()):
        if path.name.startswith((".", "~$")) or not path.is_file():
            continue
        ending = path.suffix.lower()
        if ending == ".xls":
            out.wrong.append(f"{path.name}: spara den som .xlsx i Excel.")
        if ending in (".gpx", ".geojson"):
            try:
                found = _lines(path)
                out.lines += found
                out.files.append(path.name)
                if not found:
                    out.wrong.append(f"{path.name}: hittar ingen sträcka i filen.")
            except (OSError, ElementTree.ParseError, ValueError, KeyError, TypeError) as e:
                out.wrong.append(f"{path.name}: gick inte att läsa ({e}).")
            continue
        if ending not in (".xlsx", ".xlsm", ".csv"):
            continue
        try:
            sheets = (_csv if ending == ".csv" else _xlsx)(path.read_bytes())
            usable = [s for s in sheets if _header(s[1])]
            for sheet, rows in usable:
                _rows(path.name, sheet, rows, out, len(usable) > 1)
            if not usable:
                out.wrong.append(f"{path.name}: hittar ingen rad med rubriker. Det behövs Lat och "
                                 "Lon, eller Adress och Ort.")  # fmt: skip
            out.files.append(path.name)
        except (OSError, zipfile.BadZipFile, ElementTree.ParseError, KeyError, IndexError,
                ValueError, csv.Error) as e:  # fmt: skip
            out.wrong.append(f"{path.name}: gick inte att läsa ({e}).")
    return out


def _lines(path: Path) -> list[Line]:
    """The stretches of a GPX file (tracks and routes) or a GeoJSON file (LineString and
    MultiLineString), each with its name, or the file's."""
    if path.stat().st_size > LARGEST:
        raise ValueError("filen är för stor")
    out: list[Line] = []

    def add(name: str, pairs) -> None:
        pts = [world(lon, lat) for lon, lat in pairs
               if SWEDEN[0] <= lon <= SWEDEN[2] and SWEDEN[1] <= lat <= SWEDEN[3]]  # fmt: skip
        if len(pts) > 1:
            out.append(Line(name.strip() or path.stem, pts))

    if path.suffix.lower() == ".gpx":

        def tag(e) -> str:
            return e.tag.rsplit("}", 1)[-1]

        root = ElementTree.fromstring(path.read_bytes())
        for whole in root:
            if tag(whole) not in ("trk", "rte"):
                continue
            name = next((e.text or "" for e in whole if tag(e) == "name"), "")
            parts = [s for s in whole if tag(s) == "trkseg"] or [whole]
            for seg in parts:
                add(name, [(float(p.get("lon")), float(p.get("lat")))
                           for p in seg if tag(p) in ("trkpt", "rtept")])  # fmt: skip
        return out
    data = json.loads(path.read_text("utf-8"))
    features = data.get("features", [data]) if isinstance(data, dict) else []
    for f in features:
        g = f.get("geometry", f) or {}
        name = str((f.get("properties") or {}).get("name") or "")
        some = {"LineString": [g.get("coordinates")], "MultiLineString": g.get("coordinates")}
        for coords in some.get(g.get("type"), []) or []:
            add(name, [(float(c[0]), float(c[1])) for c in coords])
    return out


# --- on a map ------------------------------------------------------------------------------


def layer_keys(rows: list[Row]) -> dict[str, str]:
    """The layer of each kind in the sheets. One that rmink has goes there, the rest get a
    letter: the one in the column Tecken, or the first in its name that is free."""
    known = {v.name.lower(): k for k, v in LAYERS.items()}
    known |= {v.one: k for k, v in LAYERS.items()} | {k: k for k in LAYERS}
    used = {v.sign for v in LAYERS.values()}
    kinds: dict[str, tuple[str, str]] = {}
    for r in rows:
        low = r.kind.lower()
        kinds[low] = (kinds.get(low, (r.kind, ""))[0], kinds.get(low, ("", ""))[1] or r.sign)
    out = {low: known[low] for low in kinds if low in known}
    own = sorted((low, *kinds[low]) for low in kinds if low not in known)
    used |= {sign for _, _, sign in own if sign}
    for low, name, sign in own:
        if not sign:
            letters = [c for c in name.upper() if c.isalnum()]
            rest = "CDEFGHIJKLNOQRTUWXYZÅÄÖ123456789"
            sign = next((c for c in [*letters, *rest] if c not in used), letters[0])
            used.add(sign)
        out[low] = own_layer(name[:1].upper() + name[1:], sign)
    return out


def _towns(tiles: Tiles, area) -> set[str]:
    from rmink.karta.fetch import covering

    out = set()
    for z, x, y in covering(area, 15):
        for _, props, _ in tiles.layers(z, x, y).get("places", (4096, []))[1]:
            if name := props.get("name"):
                out.add(str(name).lower())
    return out


def lay(sheets: Sheets, tiles: Tiles, area, towns=()) -> tuple[list[Place], list[str]]:
    """The places on the ground of a map, and what to say about addresses that are not there.
    ``towns`` are names of the town round it, besides those in the map file."""
    keys, out, lost = layer_keys(sheets.rows), [], []

    def put(r: Row, at) -> None:
        out.append(Place(keys[r.kind.lower()], *at, r.name, r.room, r.open, own=True))

    for r in sheets.rows:
        if r.at and area[0] <= r.at[0] <= area[2] and area[1] <= r.at[1] <= area[3]:
            put(r, r.at)
    addresses = [r for r in sheets.rows if not r.at]
    if addresses:
        here = _towns(tiles, area) | {t.lower() for t in towns if t}
        other = [r for r in addresses if r.town.lower() not in here]
        addresses = [r for r in addresses if r.town.lower() in here]
        if other:
            named = ", ".join(sorted({r.town for r in other})[:4])
            lost.append(f"{len(other)} med adress i {named}: orten hör inte till den här kartan.")
    if addresses:
        found = _houses(tiles, area, {r.address.lower() for r in addresses})
        for r in addresses:
            if at := found.get(r.address.lower()):
                put(r, at)
            else:
                lost.append(f"{r.where}: {r.address}, {r.town} finns inte i kartdatan.")
    return out, lost


def _houses(tiles: Tiles, area, addresses: set[str]) -> dict[str, tuple[float, float]]:
    """Where these addresses are: the house with the number that is nearest its street."""
    wanted: dict[str, list[tuple[str, str]]] = {}
    for text in addresses:
        if m := re.match(r"(.+?)\s+(\d+\s*[a-zåäö]?)\b", text):
            wanted.setdefault(m.group(2).replace(" ", ""), []).append((text, m.group(1).strip()))
    if not wanted:
        return {}
    try:
        st = Streets(tiles, area)
    except KartaError:
        return {}
    names = np.array([name.lower() for name in st.names])
    best: dict[str, tuple[float, tuple[float, float]]] = {}
    for number, at in st.houses():
        for text, street in wanted.get(number.lower().replace(" ", ""), ()):
            mine = names == street
            if not mine.any():
                continue
            far = float(_nearest(at, st.named_a[mine], st.named_b[mine])[0].min())
            if far <= FAR and far < best.get(text, (math.inf,))[0]:
                best[text] = far, st.world(*at)
    return {text: at for text, (_, at) in best.items()}


def describe(sheets: Sheets) -> list[str]:
    """What the sheets hold, kind by kind, for the terminal."""
    from rmink.karta.places import layer

    out = []
    for low, key in sorted(layer_keys(sheets.rows).items()):
        some = [r for r in sheets.rows if r.kind.lower() == low]
        sign = layer(key).sign or ("triangel" if key == SHELTER else "")
        note = f", {n} med adress" if (n := sum(r.at is None for r in some)) else ""
        out.append(f"{layer(key).name} ({sign}): {len(some)}{note}")
    return out


# --- a list to start from ------------------------------------------------------------------

# what the map file has that a theme does not lay out: kind there -> what to call it, its sign
OTHERS = {
    "school": ("Skola", "K"),
    "library": ("Bibliotek", "L"),
    "place_of_worship": ("Kyrka", "Y"),
    "sports_centre": ("Idrott", "I"),
    "toilets": ("Toalett", "W"),
    "convenience": ("Närbutik", "N"),
    "fuel": ("Drivmedel", "D"),
    "station": ("Station", "T"),
    "ferry_terminal": ("Färjeläge", "F"),
}
SAME = 150.0  # metres: two of one name and kind this near each other are one
COLS = (("Namn", 34), ("Slag", 16), ("Lat", 11), ("Lon", 11), ("Närmaste adress", 30),
        ("Antal", 9), ("Öppet", 9), ("Tecken", 9))  # fmt: skip


def start_list(tiles: Tiles, area, name: str, laid: tuple[str, ...] = ()) -> Path | None:
    """Write a sheet with places on a new map, for its reader to go on with: schools, shops
    and the like that the map file has. None when there are none, or a sheet of that name.
    What another sheet has already is left out, and so are the kinds of the layers ``laid``:
    the map shows those anyway."""
    shown = {kind for key in laid for kind in LAYERS[key].kinds}
    path = folder() / f"{name} platser.xlsx"
    if path.exists():
        return None
    metre = 1 / (40_075_016.686 * math.cos(math.radians(lonlat(*area[:2])[1])))
    had = [(r.kind.lower(), r.at) for r in load().rows if r.at]
    rows: list[tuple[str, str, tuple[float, float], str]] = []
    for kind, called, at in pois(tiles, area, [k for k in OTHERS if k not in shown]):
        slag, sign = OTHERS[kind]
        if kind == "place_of_worship" and not re.search("kyrk|kapell", called, re.I):
            slag, sign = "Trossamfund", "J"

        def near(other, limit: float, at=at) -> bool:
            return math.dist(at, other) < limit * metre

        if any(k == slag.lower() and near(p, 30) for k, p in had):
            continue
        if any(s == slag and near(p, SAME if called and n == called else 10)
               for n, s, p, _ in rows):  # fmt: skip
            continue
        rows.append((called or slag, slag, at, sign))
    if not rows:
        return None
    try:
        st = Streets(tiles, area)
        address = [st.address(st.metres(*at)) for _, _, at, _ in rows]
    except KartaError:
        address = [""] * len(rows)
    sheet = []
    for (called, slag, at, sign), street in zip(rows, address, strict=True):
        lon, lat = lonlat(*at)
        sheet.append(
            [called, slag, round(float(lat), 6), round(float(lon), 6), street, "", "", sign]
        )
    sheet.sort(key=lambda r: (r[1], r[0]))
    _write_xlsx(path, sheet, [
        "Fyll på sist i fliken Platser, eller ändra och ta bort rader som du vill.",
        "Koordinaterna avgör var platsen hamnar. Närmaste adress är uträknad och bara till hjälp.",
        "Öppet: Nej betyder att platsen ritas tom och inte räknas som närmast.",
        "Skyddsrum, sjukvård, apotek, mat, vatten, polis och brandstation visar kartan ändå.",
        f"Källa: OpenStreetMap (© OpenStreetMap-bidragsgivare), {dt.date.today()}. Inlagt av "
        "frivilliga, så det finns luckor.",
        "rmink skapar listan en gång och ändrar den aldrig. Ta bort filen om du inte vill ha den.",
    ])  # fmt: skip
    return path


def _write_xlsx(path: Path, rows: list[list], notes: list[str]) -> None:
    """A workbook with the sheets Platser and Om listan, written without any library."""
    main = MAIN.strip("{}")
    rel = REL.strip("{}")
    kinds = "http://schemas.openxmlformats.org/package/2006"
    office = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

    def cell(n: int, r: int, value, style: int) -> str:
        at = f'r="{chr(65 + n)}{r}" s="{style}"'
        if value == "":
            return ""
        if isinstance(value, float):
            return f"<c {at}><v>{value}</v></c>"
        text = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(value)))
        return f'<c {at} t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'

    def lines(every: list[list], bold: bool) -> str:
        return "".join(
            f'<row r="{r}">' + "".join(
                cell(n, r, v, 1 if bold and r == 1 else 2 if isinstance(v, float) else 0)
                for n, v in enumerate(row)
            ) + "</row>" for r, row in enumerate(every, 1)
        )  # fmt: skip

    wide = "".join(f'<col min="{n}" max="{n}" width="{w}" customWidth="1"/>'
                   for n, (_, w) in enumerate(COLS, 1))  # fmt: skip
    table = [[title for title, _ in COLS], *rows]
    last = f"{chr(64 + len(COLS))}{len(table)}"
    files = {
        "[Content_Types].xml":
            f'<Types xmlns="{kinds}/content-types"><Default Extension="rels" ContentType='
            '"application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{office}.sheet.main+xml"/>'
            f'<Override PartName="/xl/styles.xml" ContentType="{office}.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType='
                      f'"{office}.worksheet+xml"/>' for n in (1, 2)) + "</Types>",
        "_rels/.rels":
            f'<Relationships xmlns="{kinds}/relationships"><Relationship Id="rId1" '
            f'Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml":
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            '<sheet name="Platser" sheetId="1" r:id="rId1"/>'
            '<sheet name="Om listan" sheetId="2" r:id="rId2"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels":
            f'<Relationships xmlns="{kinds}/relationships">'
            + "".join(f'<Relationship Id="rId{n}" Type="{rel}/worksheet" '
                      f'Target="worksheets/sheet{n}.xml"/>' for n in (1, 2))
            + f'<Relationship Id="rId3" Type="{rel}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml":
            f'<styleSheet xmlns="{main}"><numFmts count="1"><numFmt numFmtId="164" '
            'formatCode="0.00000"/></numFmts><fonts count="2"><font><sz val="11"/>'
            '<name val="Arial"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/>'
            '<name val="Arial"/></font></fonts><fills count="3"><fill><patternFill '
            'patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill>'
            '<patternFill patternType="solid"><fgColor rgb="FF222222"/></patternFill></fill></fills>'  # noqa: E501
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'  # noqa: E501
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
            '</cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" '
            'xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" '
            'applyFill="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" '
            'applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" '
            'xfId="0" builtinId="0"/></cellStyles></styleSheet>',
        "xl/worksheets/sheet1.xml":
            f'<worksheet xmlns="{main}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" '
            'topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{wide}</cols><sheetData>{lines(table, True)}</sheetData>'
            f'<autoFilter ref="A1:{last}"/></worksheet>',
        "xl/worksheets/sheet2.xml":
            f'<worksheet xmlns="{main}"><cols><col min="1" max="1" width="100" customWidth="1"/>'
            f'</cols><sheetData>{lines([[n] for n in notes], False)}</sheetData></worksheet>',
    }  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(f".{path.name}.del")
    with zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in files.items():
            zf.writestr(name, head + text)
    new.replace(path)
