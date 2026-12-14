"""A trygghetspunkt as the coordinator's binder: who is in it, what they can do
and need, what is in the stores, and how the pages of a revision lie.

The words are those of the Trygghetspunkt app: hushåll, kompetens, resurs, behov,
insats, lagerplats, saldo, målnivå, uttag. What the app does not have is added
here: members as rows of their own with a category, product areas, a minimum
level beside the target, a best-before day, and a deposit as an event.

The whole binder, with the layout of the revision it was built as, travels in
the notebook's PDF. Pages have keys: ``laget``, ``hushall``, ``kort/H1`` a
household's card, ``behov``, ``matchning``, ``lager/A`` a store, ``inventering/mat``
a product area, ``karta`` and ``kvitto``; a list that goes on over a page adds
``-2``, ``-3``. A place to mark is the thing and the place: ``H1/status``,
``H1/m2/kategori``, ``H1/forrad/vatten``, ``B3/nar``, ``A/v4/ut``.
"""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel

from rmink.forms.model import Rect, Zone

FORMAT = "rmink/beredskap"
EMBEDDED = "rmink.beredskap.json"
AREA = "Beredskap"

KATEGORIER = {
    "vuxen": "Vuxen",
    "barn": "Barn",
    "aldre": "Äldre",
    "sarskilda": "Särskilda behov",
    "djur": "Djur",
}
HUSHALL_STATUS = {"aktiv": "Aktiv", "hjalp": "Behöver hjälp", "inaktiv": "Inaktiv"}
KOMPETENSER = [
    "Sjukvård", "Första hjälpen", "Kommunikation", "IT/Teknik", "Elektronik", "Mekanik",
    "Bygg/Snickeri", "Matlagning", "Körkort", "Logistik", "Barnomsorg", "Organisering",
]  # fmt: skip
RESURSER = [
    "Generator", "Radio", "Verktyg", "Sjukvårdsmaterial", "Bil", "Större fordon",
    "Släpvagn", "Vattenförråd", "Matförråd",
]  # fmt: skip
OMRADEN = {
    "el": "El",
    "varme": "Värme",
    "vatten": "Vatten",
    "mat": "Mat",
    "medicin": "Medicin",
    "transport": "Transport",
    "omsorg": "Omsorg",
    "annat": "Annat",
}
DYGN_OMRADEN = ["el", "varme", "vatten", "mat", "medicin"]  # those counted in days
NAR = {"akut": "Akut", "idag": "I dag", "imorgon": "I morgon", "iveckan": "I veckan"}
BEHOV_STATUS = {"oppen": "Öppen", "tilldelad": "Tilldelad", "pagar": "Pågår", "klar": "Klar"}
PRODUKTOMRADEN = {
    "vatten": "Vatten",
    "mat": "Mat",
    "varme": "Värme",
    "el": "El och ljus",
    "medicin": "Medicin och sjukvård",
    "hygien": "Hygien",
    "kommunikation": "Kommunikation",
    "verktyg": "Verktyg",
    "bransle": "Bränsle",
}
ENHETER = ["st", "l", "kg", "dygn", "förp"]
STEG = {"l": 10.0}  # the step of a box for what goes in and out; other units go one at a time
MARKORER = {
    "vatten": "Vatten",
    "skydd": "Skydd",
    "sjukvard": "Sjukvård",
    "verktyg": "Verktyg",
    "el": "El",
    "nod": "Radionod",
    "varning": "Varning",
}

Kategori = Literal["vuxen", "barn", "aldre", "sarskilda", "djur"]


class Medlem(BaseModel):
    id: str
    namn: str
    kategori: Kategori = "vuxen"


class Hushall(BaseModel):
    id: str  # H1, H2 ...
    namn: str
    adress: str = ""
    x: float = 50.0  # on the app's grid: 0-100, the trygghetspunkt at 50, 50, y grows south
    y: float = 50.0
    status: Literal["aktiv", "hjalp", "inaktiv"] = "aktiv"
    medlemmar: list[Medlem] = []
    kompetenser: list[str] = []
    resurser: list[str] = []
    forrad: dict[str, float] = {}  # vatten in litres; el, varme, mat and medicin in days

    def personer(self) -> int:
        return sum(m.kategori != "djur" for m in self.medlemmar)

    def djur(self) -> int:
        return sum(m.kategori == "djur" for m in self.medlemmar)

    def antal(self) -> str:
        """'2 vuxna · 1 barn · 1 djur', as the app writes it."""
        n = {k: sum(m.kategori == k for m in self.medlemmar) for k in KATEGORIER}
        vuxna = n["vuxen"] + n["aldre"] + n["sarskilda"]
        parts = [f"{vuxna} {'vuxen' if vuxna == 1 else 'vuxna'}"] if vuxna else []
        if n["barn"]:
            parts.append(f"{n['barn']} barn")
        if n["djur"]:
            parts.append(f"{n['djur']} djur")
        return " · ".join(parts)


class Behov(BaseModel):
    id: str  # B1, B2 ...
    hushall: str
    omrade: str
    nar: str = "idag"
    dygn: float | None = None  # for how long
    status: Literal["oppen", "tilldelad", "pagar", "klar"] = "oppen"
    hur: str = ""
    hjalpare: list[str] = []  # the households that take it: an insats


class Vara(BaseModel):
    id: str  # v1, v2 ... within its store
    namn: str
    omrade: str  # a product area
    saldo: float  # what the store held when the revision was made
    enhet: str = "st"
    mal: float = 0.0  # målnivå
    minimum: float = 0.0
    bast_fore: dt.date | None = None
    steg: float = 0.0  # what one box in or out is worth; 0: by the unit
    ger: str = ""  # el, varme, vatten, mat or medicin, when it counts towards the days
    persondygn: float = 0.0  # the days one unit keeps one person
    artikel: str = ""  # its article in the catalogue: VAT-10

    def step(self) -> float:
        return self.steg or STEG.get(self.enhet, 1.0)


class Lagerplats(BaseModel):
    id: str  # A, B ...
    namn: str
    beskrivning: str = ""  # where, how to get in, who has the key
    gemensam: bool = True
    x: float = 50.0
    y: float = 50.0
    varor: list[Vara] = []


class Handelse(BaseModel):
    """Something put into a store or taken out of it."""

    id: str
    dag: dt.date
    lager: str
    vara: str
    typ: Literal["in", "ut"]
    antal: float
    vem: str = ""
    varfor: str = ""


class Markor(BaseModel):
    id: str
    kind: str  # one of MARKORER
    namn: str
    x: float
    y: float
    mangd: str = ""  # "1 000 l", "12 bäddar"


class Plats(BaseModel):
    namn: str
    x: float = 50.0
    y: float = 50.0


class Trygghetspunkt(BaseModel):
    namn: str
    kortnamn: str = ""
    adress: str = ""
    radie_km: float = 1.0
    samordnare: str = ""
    samlingsplats: Plats | None = None


class PageRef(BaseModel):
    kind: str  # laget, hushall, kort, behov, matchning, lager, inventering, karta, kvitto
    key: str
    title: str = ""


class Shown(BaseModel):
    """Where a thing is printed on a page: a line through it takes it away. On the
    map: where its symbol stands, to move it from."""

    id: str
    rect: Rect


class MapView(BaseModel):
    """The map on its page: the trygghetspunkt at the centre and the coverage
    radius ``radius`` pt from it."""

    rect: Rect
    centre: tuple[float, float]
    radius: float
    radie_km: float

    def page(self, x: float, y: float) -> tuple[float, float]:
        k = self.radius / 50
        return (self.centre[0] + (x - 50) * k, self.centre[1] + (y - 50) * k)

    def grid(self, px: float, py: float) -> tuple[float, float]:
        k = self.radius / 50
        return (50 + (px - self.centre[0]) / k, 50 + (py - self.centre[1]) / k)


class Layout(BaseModel):
    """Set by :func:`rmink.beredskap.build.build_pdf`."""

    pages: list[PageRef] = []
    zones: dict[str, list[Zone]] = {}  # by page key
    nav: list[Rect] = []  # the bar along the top and the tabs: ink there is a tap
    links: dict[str, list[Rect]] = {}  # by page key: the places in a view that lead on
    shown: dict[str, list[Shown]] = {}  # by page key
    karta: MapView | None = None


class Parm(BaseModel):
    format: str = FORMAT
    version: int = 1
    rmink: str = ""
    tp: Trygghetspunkt
    hushall: list[Hushall] = []
    behov: list[Behov] = []
    lager: list[Lagerplats] = []
    handelser: list[Handelse] = []
    markorer: list[Markor] = []
    revision: int = 1
    built: dt.date | None = None
    device: str = "rm2"
    log: list[str] = []
    layout: Layout = Layout()

    def hus(self, id: str) -> Hushall | None:
        return next((h for h in self.hushall if h.id == id), None)

    def plats(self, id: str) -> Lagerplats | None:
        return next((p for p in self.lager if p.id == id), None)

    def name(self) -> str:
        return self.tp.namn
