"""Artikelkatalogen: what a household or a shared store can keep, as pages to mark.

One card per article: a drawing of the thing, its name and id, what it is for,
how much to have, how to keep it and what to mind. Beside the drawing the pen
has three places: a box for what is at home, a box for what is wanted, and five
boxes for how many. The catalogue is a document of its own, built like the
binder: a tab per product area down the right edge, a start page, an index from
A to Ö and the list of what to get.

Page keys: ``start``, ``omrade/vatten`` (``-2``, ``-3`` when it goes on),
``index`` and ``skaffa``. A place to mark is the article and the place:
``VAT-05/har`` and ``VAT-05/vill``, two fields to write a number in.
"""

from __future__ import annotations

import datetime as dt
import tomllib
from importlib import resources
from importlib.metadata import version
from pathlib import Path

import pymupdf
from pydantic import BaseModel

from rmink import brand
from rmink.beredskap import figures, symbols
from rmink.beredskap.build import (
    FOOT,
    NARROWEST,
    STRIP,
    TOP,
    T,
    W,
    _Draw,
    chunks,
)  # fmt: skip
from rmink.beredskap.load import BeredskapError
from rmink.beredskap.model import PRODUKTOMRADEN, Layout, PageRef
from rmink.devices import DeviceProfile
from rmink.forms.blocks import ANSWER, BLACK, BOX, GREY, LIGHT
from rmink.forms.build import LEFT, _link
from rmink.workbook.build import page_size

FORMAT = "rmink/artikelkatalog"
EMBEDDED = "rmink.katalog.json"
NAME = "Artikelkatalog"
CARD = 130.0  # pt, the height of an article's card
FIGURE = 72.0  # pt, the side of its drawing
SIDE = 100.0  # pt, the column with the drawing and the boxes
NUMBER = 28.0  # pt, the height of a box to write a number in
GAP = 6.0
ROW_INDEX = 13.5
SPARE = 6  # lines to write on, on the list of what to get
TEXT, PITCH = 8.0, 9.2
SHORT = {
    "vatten": "Vatten",
    "mat": "Mat",
    "varme": "Värme",
    "el": "El, ljus",
    "medicin": "Medicin",
    "hygien": "Hygien",
    "kommunikation": "Komm.",
    "verktyg": "Verktyg",
    "bransle": "Bränsle",
}
LEGENDS = {
    "start": "Tryck på ett område för att bläddra dit. Flikarna till höger finns på alla sidor.",
    "omrade": "Skriv antalet i Har och i Vill ha. Det som fattas hamnar på Att skaffa.",
    "index": "Tryck på ett namn för att gå till artikeln.",
    "skaffa": "Kryss i Köpt när den är hemma. Skriv egna saker på de prickade raderna.",
}
FIELDS = [
    ("Storlek", "storlek", 1),
    ("Till för", "till", 2),
    ("Riktmärke", "riktmarke", 2),
    ("Förvaring", "forvaring", 2),
    ("Tänk på", "tank_pa", 2),
]


class Artikel(BaseModel):
    id: str  # VAT-05: stable, so a store's item can point at it
    namn: str
    omrade: str  # a product area
    kategorier: list[str] = []
    enhet: str = "st"
    storlek: str = ""
    till: str = ""  # what it is for
    riktmarke: str = ""  # how much to have
    forvaring: str = ""
    tank_pa: str = ""
    figur: str = ""  # the drawing: "dunk:20"
    har: int | None = None  # the numbers written so far; None is not written
    vill: int | None = None

    @property
    def fattas(self) -> int:
        """How many to get: what is wanted beyond what is there."""
        return max(0, (self.vill or 0) - (self.har or 0))

    kopt: bool = False


class Katalog(BaseModel):
    format: str = FORMAT
    version: int = 1
    rmink: str = ""
    namn: str = NAME
    artiklar: list[Artikel] = []
    revision: int = 1
    built: dt.date | None = None
    device: str = "rm2"
    layout: Layout = Layout()

    def i(self, area: str) -> list[Artikel]:
        return [a for a in self.artiklar if a.omrade == area]

    def artikel(self, id: str) -> Artikel | None:
        return next((a for a in self.artiklar if a.id == id), None)


def text() -> str:
    return resources.files("rmink.beredskap").joinpath("data/artiklar.toml").read_text("utf-8")


def area_key(name: str) -> str:
    """The product area ``name`` means: its key, its name or the start of either."""
    want = name.strip().lower()
    for key, label in PRODUKTOMRADEN.items():
        if want in (key, label.lower()) or (want and label.lower().startswith(want)):
            return key
    raise BeredskapError(
        f"Okänt produktområde {name!r}. Välj bland: {', '.join(PRODUKTOMRADEN.values())}"
    )


def load(path: Path | None = None, omrade: str | None = None, today: dt.date | None = None):
    """The catalogue in ``path``, or the one that comes with rmink; ``omrade`` keeps one area."""
    try:
        data = tomllib.loads(path.read_text("utf-8") if path else text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise BeredskapError(f"Kan inte läsa {path}: {e}") from e
    data.setdefault("built", today or dt.date.today())
    try:
        katalog = Katalog.model_validate(data)
    except ValueError as e:
        raise BeredskapError(f"Fel i katalogens data: {e}") from e
    seen: set[str] = set()
    for a in katalog.artiklar:
        if a.id in seen:
            raise BeredskapError(f"Artikeln {a.id} finns två gånger")
        seen.add(a.id)
        if a.omrade not in PRODUKTOMRADEN:
            raise BeredskapError(f"{a.id} {a.namn}: okänt produktområde {a.omrade!r}")
    if omrade:
        key = area_key(omrade)
        katalog.artiklar = katalog.i(key)
    return katalog


def ids() -> set[str]:
    """The ids of the articles that come with rmink."""
    return {a["id"] for a in tomllib.loads(text()).get("artiklar", [])}


def wrap(text: str, width: float, size: float, lines: int) -> tuple[list[str], bool]:
    """``text`` in at most ``lines`` lines of ``width``; and whether some of it was left out."""
    out: list[str] = []
    line = ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if W(trial, size) <= width or not line:
            line = trial
            continue
        out.append(line)
        line = word
    if line:
        out.append(line)
    if len(out) <= lines:
        return out, False
    kept = out[:lines]
    kept[-1] = kept[-1].rstrip(".,: ") + " …"
    return kept, True


def sort_key(name: str) -> str:
    """Swedish order: å, ä and ö come last."""
    return name.lower().replace("å", "{").replace("ä", "|").replace("ö", "}")


class _Pages(_Draw):
    """The binder's bar, buttons and boxes, with the catalogue's tabs and foot."""

    def __init__(self, katalog: Katalog, doc: pymupdf.Document, width: float, height: float):
        self.p = katalog
        self.doc = doc
        self.w, self.h = width, height
        self.x0, self.x1 = LEFT, width - STRIP - 8
        self.bottom = height - FOOT
        self.index = {ref.key: n for n, ref in enumerate(katalog.layout.pages)}
        self.first = {}
        for ref in katalog.layout.pages:
            self.first.setdefault(ref.kind, ref.key)
        self.links = []
        self.page = None
        self.ref = None
        self.today = katalog.built or dt.date.today()
        self.cut: list[str] = []  # the texts that did not fit their card

    def neighbours(self) -> tuple[str | None, str | None]:
        keys = [r.key for r in self.p.layout.pages]
        i = keys.index(self.ref.key)
        return (keys[i - 1] if i else None, keys[i + 1] if i + 1 < len(keys) else None)

    def strip(self) -> None:
        tabs = [
            ("Start", "start", "katalog"),
            *((SHORT[a], f"omrade/{a}", a) for a in PRODUKTOMRADEN),
            ("A–Ö", "index", "index"),
            ("Skaffa", "skaffa", "inventering"),
        ]
        high = min(46.0, (self.h - 22 - TOP) / len(tabs))
        y = TOP + 6
        for label, kind, icon in tabs:
            here = self.ref.kind == kind
            first = self.first.get(kind)
            self.button(
                (self.w - STRIP - 2, y, self.w - 2, y + high - 3), label, first,
                here and self.ref.key == first, size=6.5, icon=icon,
            )  # fmt: skip
            if here and self.ref.key != first:
                self.page.draw_line((self.w - STRIP - 2, y + high - 2), (self.w - 2, y + high - 2),
                                    color=BLACK, width=2)  # fmt: skip
            y += high

    def foot(self) -> None:
        name = f"{self.p.namn} r{self.p.revision:02d}"
        T(self.page, self.x1, self.h - 5, name, 7, color=GREY, align="right")
        legend = LEGENDS.get(self.ref.kind.split("/")[0], "")
        T(self.page, self.x0 + 22, self.h - 9, legend, 7.5, color=GREY,
          width=self.x1 - self.x0 - 26 - W(name, 7) - 8)  # fmt: skip
        brand.stamp(self.page, brand.LEFT, self.h - 3 - brand.MINI, brand.MINI)


# --- the card ---------------------------------------------------------------


def _card(d: _Pages, y: float, a: Artikel, ex: bool = False) -> None:
    page = d.page
    ink = GREY if ex else BLACK
    if ex:
        d.example(y, y + CARD - 3)
    # the drawing, and under it the places for the pen
    fx = d.x0 + (SIDE - 8 - FIGURE) / 2
    page.draw_rect((d.x0, y + 3, d.x0 + SIDE - 8, y + 3 + FIGURE + 2), color=LIGHT, width=0.4,
                   fill=(1, 1, 1))  # fmt: skip
    figures.draw(page, a.figur, fx, y + 4, FIGURE, a.omrade, ink=ink)
    by = y + FIGURE + 18
    half = (SIDE - 8 - GAP) / 2
    for n, (field, label) in enumerate((("har", "Har"), ("vill", "Vill ha"))):
        x = d.x0 + n * (half + GAP)
        rect = (x, by, x + half, by + NUMBER)
        T(page, x, by - 3.5, label, 7.5, color=ink)
        T(page, x + half, by - 3.5, a.enhet, 7, color=GREY, align="right")
        page.draw_rect(rect, color=GREY if ex else BLACK, width=0.8, fill=(1, 1, 1))
        value = getattr(a, field)
        if value is not None:
            T(page, x + half / 2, by + NUMBER - 8, str(value), 15, bold=True,
              color=GREY if ex else ANSWER, align="center")  # fmt: skip
        if not ex:
            d.zone(id=f"{a.id}/{field}", what=f"{a.namn}: {label.lower()}, antal {a.enhet}",
                   kind="write", rect=rect)  # fmt: skip
    # the words
    tx = d.x0 + SIDE
    tw = d.x1 - tx
    if not ex:
        T(page, d.x1 - 2, y + 13, a.id, 8, color=GREY, align="right")
    T(page, tx, y + 14, a.namn, 11, bold=True, color=ink, width=tw - W(a.id, 8) - 8)
    x = tx
    for tag in a.kategorier:
        wide = W(tag, 7) + 8
        if x + wide > d.x1:
            break
        page.draw_rect((x, y + 19, x + wide, y + 29), color=LIGHT, width=0.5, radius=0.3)
        T(page, x + 4, y + 26.5, tag, 7, color=GREY)
        x += wide + 4
    yy = y + 40
    for label, field, most in FIELDS:
        value = getattr(a, field)
        if not value:
            continue
        lines, cut = wrap(value, tw - 44, TEXT, most)
        if cut and not ex:
            d.cut.append(f"{a.id} {label}")
        T(page, tx, yy, label, 7, color=GREY)
        for line in lines:
            T(page, tx + 44, yy, line, TEXT, color=ink)
            yy += PITCH
        yy += 1.5
    page.draw_line((d.x0, y + CARD - 2), (d.x1, y + CARD - 2), color=LIGHT, width=0.4)


EXAMPLE = Artikel(
    id="EXEMPEL",
    namn="Vattendunk 10 liter",
    omrade="vatten",
    kategorier=["förvaring", "bära"],
    storlek="10 liter, väger cirka 10 kg full",
    till="Kortet säger vad saken är till för, hur mycket som behövs och vad man ska tänka på.",
    riktmarke="Här: 2 i Har och 4 i Vill ha. Två dunkar finns hemma och två fattas.",
    tank_pa="Det som fattas står på sidan Att skaffa i nästa varv.",
    har=2,
    vill=4,
    figur="dunk:10",
)


# --- the pages --------------------------------------------------------------


def _start(d: _Pages) -> None:
    k, page = d.p, d.page
    areas = [a for a in PRODUKTOMRADEN if k.i(a)]
    d.bar(
        "Artikelkatalogen",
        f"{len(k.artiklar)} artiklar i {len(areas)} produktområden · det som är bra att ha hemma",
    )
    y = TOP + 4
    gap = 6.0
    wide = (d.x1 - d.x0 - 2 * gap) / 3
    for n, area in enumerate(PRODUKTOMRADEN):
        x = d.x0 + (n % 3) * (wide + gap)
        yy = y + (n // 3) * 58
        rect = pymupdf.Rect(x, yy, x + wide, yy + 52)
        count = len(k.i(area))
        on = d.link(rect, d.first.get(f"omrade/{area}"))
        ink = BLACK if on else LIGHT
        page.draw_rect(rect, color=ink, width=0.9 if on else 0.4, radius=0.08)
        symbols.draw(page, area, x + 19, yy + 26, 10, color=ink, width=1.1)
        T(page, x + 37, yy + 24, PRODUKTOMRADEN[area], 9.5, bold=True, color=ink, width=wide - 40)
        T(page, x + 37, yy + 36, f"{count} artiklar" if count != 1 else "1 artikel", 7.5,
          color=GREY if on else LIGHT)  # fmt: skip
    y += 3 * 58 + 6
    y = d.head(y, "Så här märker du", "Raden är ett exempel och läses inte.")
    _card(d, y, EXAMPLE, ex=True)
    y += CARD + 8
    half = (d.x1 - d.x0 - gap) / 2
    d.button((d.x0, y, d.x0 + half, y + 28), "A–Ö: alla artiklar", d.first.get("index"),
             icon="index", body=True)  # fmt: skip
    d.button((d.x0 + half + gap, y, d.x1, y + 28), "Att skaffa", d.first.get("skaffa"),
             icon="inventering", body=True)  # fmt: skip
    y += 44
    for line in (
        "Uppgifterna är allmänna råd. Följ alltid det som står på förpackningen.",
        "Riktmärkena utgår från en vecka, och från 3 liter vatten per person och dygn.",
        "Börja med det ni redan har hemma, och fyll på lite i taget.",
    ):
        if y + 10 < d.bottom:
            T(page, d.x0, y, line, 8, color=GREY, width=d.x1 - d.x0)
            y += 11


def _omrade(d: _Pages, area: str, rows: list[Artikel], part: int, parts: int) -> None:
    count = len(d.p.i(area))
    title = PRODUKTOMRADEN[area] + (f" ({part})" if part > 1 else "")
    note = f"{count} artiklar" + (f" · sidan {part} av {parts}" if parts > 1 else "")
    d.bar(title, note, up=("A–Ö", d.first.get("index")))
    y = TOP + 2
    for a in rows:
        _card(d, y, a)
        y += CARD


def _skaffa(d: _Pages) -> None:
    k, page = d.p, d.page
    wanted = [a for a in k.artiklar if a.fattas]
    d.bar("Att skaffa", f"{len(wanted)} artiklar fattas", up=("Start", d.first.get("start")))
    y = TOP + 4
    T(page, d.x0, y + 9, "Artikel", 7.5, color=GREY)
    T(page, d.x1 - 96, y + 9, "Fattas", 7.5, color=GREY)
    T(page, d.x1 - BOX - 30, y + 9, "Köpt", 7.5, color=GREY)
    y += 14
    if not wanted:
        d.example(y, y + 44, label=False)
        T(page, d.x0 + 6, y + 16, "Inget är valt än.", 10, bold=True, color=GREY)
        T(page, d.x0 + 6, y + 29, "Skriv antal i Har och Vill ha på en artikel. När katalogen har "
          "lästs står artikeln här,", 8, color=GREY, width=d.x1 - d.x0 - 12)  # fmt: skip
        T(page, d.x0 + 6, y + 39, "med antalet som fattas och en ruta att bocka när den är köpt.",
          8, color=GREY, width=d.x1 - d.x0 - 12)  # fmt: skip
        y += 52
    for a in wanted:
        if y + 24 > d.bottom - SPARE * 26:
            break
        figures.draw(page, a.figur, d.x0, y + 1, 20, a.omrade)
        T(page, d.x0 + 26, y + 14, a.namn, 9.5, bold=True, width=d.x1 - d.x0 - 150)
        T(page, d.x1 - 96, y + 14, f"{a.fattas} {a.enhet}", 9.5)
        d.choice(f"{a.id}/kopt", f"{a.namn}: köpt", [("kopt", d.x1 - BOX - 4, y + 3)],
                 chosen=("kopt",) if a.kopt else ())  # fmt: skip
        page.draw_line((d.x0, y + 23), (d.x1, y + 23), color=LIGHT, width=0.4)
        y += 24
    y = d.head(y + 6, "Eget", "Skriv det som inte finns i katalogen.")
    for n in range(1, SPARE + 1):
        d.write(f"skaffa/ny{n}", f"Att skaffa: egen rad {n}", (d.x0, y, d.x1 - BOX - 14, y + 24),
                hint="vad och hur många")  # fmt: skip
        d.choice(f"skaffa/ny{n}/kopt", f"Att skaffa: egen rad {n}, köpt",
                 [("kopt", d.x1 - BOX - 4, y + 5)])  # fmt: skip
        y += 26


def page_plan(katalog: Katalog, height: float) -> list[tuple[PageRef, tuple]]:
    room = height - FOOT - TOP - 2
    out: list[tuple[PageRef, tuple]] = [(PageRef(kind="start", key="start", title="Start"), ())]
    per = max(1, int(room // CARD))
    for area, label in PRODUKTOMRADEN.items():
        found = katalog.i(area)
        if not found:
            continue
        parts = chunks(found, per, per)
        for n, rows in enumerate(parts):
            key = f"omrade/{area}" + (f"-{n + 1}" if n else "")
            ref = PageRef(kind=f"omrade/{area}", key=key, title=label)
            out.append((ref, (area, rows, n + 1, len(parts))))
    rows = sorted(katalog.artiklar, key=lambda a: sort_key(a.namn))
    per_col = max(1, int((room - 4) // ROW_INDEX))
    for n, part in enumerate(chunks(rows, 2 * per_col, 2 * per_col)):
        key = "index" + (f"-{n + 1}" if n else "")
        out.append((PageRef(kind="index", key=key, title="A–Ö"), (part, per_col)))
    out.append((PageRef(kind="skaffa", key="skaffa", title="Att skaffa"), ()))
    return out


def build_pdf(katalog: Katalog, device: DeviceProfile) -> bytes:
    """The catalogue as PDF bytes; sets its layout."""
    width, height = page_size(device)
    if width < NARROWEST:
        raise ValueError(f"Sidorna på {device.key} är för smala för katalogen")
    plan = page_plan(katalog, height)
    katalog.layout = Layout(pages=[ref for ref, _ in plan])
    katalog.layout.nav = [(0.0, 0.0, width, TOP - 4), (width - STRIP - 4, 0.0, width, height)]
    where = {a.id: ref.key for ref, args in plan if ref.kind.startswith("omrade/") for a in args[1]}
    doc = pymupdf.open()
    d = _Pages(katalog, doc, width, height)
    for ref, args in plan:
        d.start(ref)
        if ref.kind == "start":
            _start(d)
        elif ref.kind == "index":
            _index_page(d, *args, where)
        elif ref.kind == "skaffa":
            _skaffa(d)
        else:
            _omrade(d, *args)
        d.strip()
        d.foot()
    if d.cut:
        raise ValueError("Texten ryms inte på kortet: " + ", ".join(d.cut))
    for number, rect, key in d.links:
        _link(doc[number], rect, d.index[key])
    doc.set_toc([[1, ref.title, n + 1] for n, ref in enumerate(katalog.layout.pages)])
    katalog.rmink = version("rmink")
    katalog.device = device.key
    doc.embfile_add(EMBEDDED, katalog.model_dump_json().encode())
    return doc.tobytes(garbage=3, deflate=True)


def _index_page(d: _Pages, rows: list[Artikel], per: int, where: dict[str, str]) -> None:
    d.bar("Alla artiklar A–Ö", f"{len(d.p.artiklar)} artiklar", up=("Start", d.first.get("start")))
    page = d.page
    gap = 14.0
    wide = (d.x1 - d.x0 - gap) / 2
    for n, a in enumerate(rows):
        x = d.x0 + (n // per) * (wide + gap)
        y = TOP + 4 + (n % per) * ROW_INDEX
        d.link((x, y, x + wide, y + ROW_INDEX - 1), where.get(a.id))
        symbols.draw(page, a.omrade, x + 5, y + 6, 4, width=0.7)
        T(page, x + 14, y + 9.5, a.namn, 8.5, width=wide - 14 - 44)
        T(page, x + wide, y + 9.5, a.id, 7, color=GREY, align="right")
        page.draw_line((x, y + ROW_INDEX - 1), (x + wide, y + ROW_INDEX - 1), color=LIGHT,
                       width=0.3)  # fmt: skip


def embedded(pdf: bytes) -> Katalog:
    """The catalogue a PDF carries."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return Katalog.model_validate_json(doc.embfile_get(EMBEDDED))
