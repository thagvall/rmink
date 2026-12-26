"""Sidorna i ett kapitel: läroboken man skriver i.

En `Bok` är ett länkat PDF-dokument i plattans format. Varje sida har en sort:

    vägen    stigen med stationerna, att trycka på och bocka av
    undra    en fråga att gissa på före förklaringen
    se       en bild i taget, på samma plats: bläddringen är animationen
    prova    eleven ritar i bilden, facit är bläck i det dolda lagret "Facit"
    kolla    tre svar att trycka på, varje fel svar har en egen sida
    berätta  förklara med egna ord

Bygget stannar med ett fel om en text inte ryms, en länk saknar mål eller en
Kolla-fråga inte har exakt ett rätt svar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw
from rmscene.scene_items import PenColor

from rmink import brand
from rmink.devices import get_device
from rmink.drawing.font import text_paths, text_width
from rmink.model import Page as InkPage
from rmink.model import Stroke
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.workbook.build import FACIT_LAYER, page_size
from rmink.writer.rm_v6 import write_page

ENHET = get_device("rm2")
W, H = page_size(ENHET)
K = ENHET.dpi / 72
V, HO = 44.0, W - 22.0  # vänster- och högerkant: fri från plattans verktygsrad
NER = H - 52.0  # hit når innehållet
SVART, GRA, LJUS, BLEK = 0.0, 0.42, 0.80, 0.91
MINST = 12.0  # pt, minsta brödtext
ORD = 60  # flest ord i en sidas text
TUMME = 34.0  # pt, 12 mm: minsta tryckyta

SORTER = {
    "undra": "UNDRA", "se": "SE", "prova": "PROVA", "kolla": "KOLLA",
    "beratta": "BERÄTTA", "fel": "TÄNK OM", "ratt": "RÄTT", "vagen": "",
}  # fmt: skip


_FONT = {False: pymupdf.Font("helv"), True: pymupdf.Font("hebo")}


class Fel(Exception):
    pass


def g(v: float) -> tuple[float, float, float]:
    return (v, v, v)


def latin(text: str) -> str:
    try:
        text.encode("latin-1")
    except UnicodeEncodeError as e:
        raise Fel(f"tecknet {text[e.start]!r} finns inte i typsnittet: {text!r}") from e
    return text


def bredd(text: str, size: float, fet: bool = False) -> float:
    return _FONT[fet].text_length(latin(text), size)


@dataclass
class Sida:
    bok: Bok
    nyckel: str
    sort: str
    station: int
    nr: int  # sidans plats i dokumentet
    y: float = 0.0  # där texten slutade
    facit: list[tuple[np.ndarray, float]] = field(default_factory=list)  # pt

    @property
    def page(self) -> pymupdf.Page:
        # En ny sida i dokumentet gör de gamla sidobjekten ogiltiga, så hämta sidan igen.
        b = self.bok
        if b._hamtad is None or b._hamtad[:2] != (self.nr, b.doc.page_count):
            b._hamtad = (self.nr, b.doc.page_count, b.doc[self.nr])
        return b._hamtad[2]

    # --- tryckt ------------------------------------------------------------
    def skriv(self, x, y, text, size=12.0, fet=False, farg=SVART, mitt=False, hoger=False):
        b = bredd(text, size, fet)
        x = x - b / 2 if mitt else x - b if hoger else x
        if x < 4 or x + b > W - 4:
            raise Fel(f"{self.nyckel}: {text!r} går utanför sidan")
        self.page.insert_text((x, y), text, fontsize=size, fontname="hebo" if fet else "helv",
                              color=g(farg))  # fmt: skip
        return x + b

    def text(self, rect, text, size=13.0, fet=False, farg=SVART, mitt=False) -> float:
        """Bruten text; fel om den inte ryms. Ger y där den slutar."""
        r = pymupdf.Rect(rect)
        rest = self.page.insert_textbox(
            r, latin(text), fontsize=size, fontname="hebo" if fet else "helv", color=g(farg),
            align=1 if mitt else 0, lineheight=1.25,
        )  # fmt: skip
        if rest < 0:
            raise Fel(f"{self.nyckel}: texten ryms inte ({rest:.0f} pt): {text[:50]!r}")
        return r.y1 - rest

    def linje(self, *pts, w=1.2, farg=SVART, streck=None):
        self.page.draw_polyline([pymupdf.Point(*p) for p in pts], color=g(farg), width=w,
                                lineCap=1, lineJoin=1, dashes=streck)  # fmt: skip

    def yta(self, pts, fyll=None, w=1.2, farg=SVART):
        self.page.draw_polyline(
            [pymupdf.Point(*p) for p in pts], closePath=True, width=w, lineJoin=1,
            color=g(farg) if w else None, fill=None if fyll is None else g(fyll),
        )  # fmt: skip

    def ruta(self, x0, y0, x1, y1, fyll=None, w=1.2, farg=SVART, rund=0.0, streck=None):
        r = pymupdf.Rect(x0, y0, x1, y1)
        self.page.draw_rect(
            r, color=g(farg) if w else None, fill=None if fyll is None else g(fyll), width=w,
            radius=min(0.5, rund / min(r.width, r.height)) if rund else None, dashes=streck,
        )  # fmt: skip

    def cirkel(self, x, y, r, fyll=None, w=1.2, farg=SVART):
        self.page.draw_circle((x, y), r, color=g(farg) if w else None, width=w,
                              fill=None if fyll is None else g(fyll))  # fmt: skip

    def pil(self, *pts, w=1.6, farg=SVART, spets=8.0):
        self.linje(*pts, w=w, farg=farg)
        self.yta(_spets(pts, spets), fyll=farg, w=0)

    def brak(self, x, y, t, n, size=22.0, farg=SVART):
        """Bråket t/n med strecket på höjden y, mitt över x."""
        self.skriv(x, y - size * 0.22, str(t), size, True, farg, mitt=True)
        self.skriv(x, y + size * 0.90, str(n), size, True, farg, mitt=True)
        b = max(bredd(str(t), size, True), bredd(str(n), size, True)) / 2 + size * 0.14
        self.linje((x - b, y), (x + b, y), w=max(1.2, size * 0.075), farg=farg)

    def rader(self, x0, y0, x1, y1, avstand=32.0):
        """En skrivruta med linjer."""
        self.ruta(x0, y0, x1, y1, w=1.0, farg=GRA, rund=5)
        y = y0 + avstand
        while y < y1 - 8:
            self.linje((x0 + 8, y), (x1 - 8, y), w=0.5, farg=0.7)
            y += avstand

    # --- länkar ------------------------------------------------------------
    def lank(self, rect, mal: str):
        r = pymupdf.Rect(rect)
        if r.height < TUMME - 0.5 or r.width < TUMME:
            raise Fel(f"{self.nyckel}: tryckytan till {mal} är för liten ({r.width:.0f}x{r.height:.0f})")
        self.bok.lankar.append((self, r, mal))

    def knapp(self, x0, y0, x1, y1, text, mal, size=14.0, fylld=False):
        self.ruta(x0, y0, x1, y1, fyll=SVART if fylld else 1.0, w=1.4, rund=8)
        self.skriv((x0 + x1) / 2, (y0 + y1) / 2 + size * 0.35, text, size, True,
                   1.0 if fylld else SVART, mitt=True)  # fmt: skip
        self.lank((x0, y0, x1, y1), mal)

    # --- facit, bläck i det dolda lagret -----------------------------------
    def fstreck(self, *pts, w=2.6):
        self.facit.append((np.asarray(pts, float), w))

    def fpil(self, *pts, w=2.6, spets=9.0):
        self.fstreck(*pts, w=w)
        a, b, c = _spets(pts, spets)
        self.fstreck(b, a, c, w=w)

    def ftext(self, x, y, text, size=8.0, mitt=False, w=2.0, bryt: float | None = None,
              rad=32.0) -> float:
        """Facit i rminks enstreckstypsnitt, versalhöjd `size`. Ger y efter sista raden."""
        rader = [text]
        if bryt:
            rader = [""]
            for ord_ in text.split():
                prov = f"{rader[-1]} {ord_}".strip()
                if text_width(prov, size) > bryt and rader[-1]:
                    rader.append(ord_)
                else:
                    rader[-1] = prov
        for del_ in rader:
            b = text_width(del_, size)
            x0 = x - b / 2 if mitt else x
            if x0 < 4 or x0 + b > W - 4:
                raise Fel(f"{self.nyckel}: facit {del_!r} går utanför sidan")
            for p in text_paths(del_, (x0, y), size):
                self.facit.append((p, w))
            y += rad  # skrivrutornas radavstånd
        return y - rad

    def fbrak(self, x, y, t, n, size=9.0):
        self.ftext(x, y - 3.5, str(t), size, mitt=True)
        self.ftext(x, y + size + 3.5, str(n), size, mitt=True)
        self.fstreck((x - size * 0.6, y), (x + size * 0.6, y), w=2.0)

    def fskugga(self, x0, y0, x1, y1, avstand=6.0):
        """Snedstreck i en ruta."""
        for c in np.arange(x0 - (y1 - y0) + avstand, x1, avstand):
            a, b = max(c, x0), min(c + (y1 - y0), x1)
            if b - a > 1:
                self.fstreck((a, y1 - (a - c)), (b, y1 - (b - c)), w=1.8)


def _spets(pts, l):
    a, b = np.asarray(pts[-2], float), np.asarray(pts[-1], float)
    u = (b - a) / max(np.hypot(*(b - a)), 1e-6)
    n = np.array([-u[1], u[0]])
    return [tuple(b + u * l * 0.25), tuple(b - u * l * 0.8 + n * l * 0.45),
            tuple(b - u * l * 0.8 - n * l * 0.45)]  # fmt: skip


class Bok:
    def __init__(self, namn: str, rubrik: str, amne: str, fraga: str, stationer: list[tuple[str, str]]):
        """`stationer`: (sort, namn) i ordning. Sidorna läggs till med metoderna nedan."""
        self.namn, self.rubrik, self.amne, self.fraga = namn, rubrik, amne, fraga
        self.stationer = stationer
        self.doc = pymupdf.open()
        self.sidor: list[Sida] = []
        self.sist: list = []  # sidorna för rätt och fel svar, läggs sist
        self.lankar: list = []
        self._hamtad = None
        self._vagen()

    # --- grunden ------------------------------------------------------------
    def _ny(self, nyckel, sort, station) -> Sida:
        if any(s.nyckel == nyckel for s in self.sidor):
            raise Fel(f"två sidor heter {nyckel}")
        self.doc.new_page(width=W, height=H)
        s = Sida(self, nyckel, sort, station, self.doc.page_count - 1)
        self.sidor.append(s)
        return s

    def _huvud(self, s: Sida, rubrik: str, text: str, steg="", size=14.0, hoger=HO):
        etikett = SORTER[s.sort]
        x1 = V + bredd(etikett, 10, True) + 14
        s.ruta(V, 20, x1, 37, fyll=SVART, w=0, rund=4)
        s.skriv(V + 7, 32, etikett, 10, True, 1.0)
        if steg:
            s.skriv(x1 + 9, 32.5, steg, 11, farg=GRA)
        y = s.text((V, 45, hoger, 110), rubrik, 21, fet=True) + 5
        if text:
            if len(text.split()) > ORD:
                raise Fel(f"{s.nyckel}: {len(text.split())} ord, högst {ORD}")
            if size < MINST:
                raise Fel(f"{s.nyckel}: för liten text")
            y = s.text((V, y, hoger, y + 130), text, size) + 6
        s.y = y

    def sida(self, nyckel, sort, station, rubrik, text="", steg="", **kw) -> Sida:
        s = self._ny(nyckel, sort, station)
        self._huvud(s, rubrik, text, steg, **kw)
        return s

    def serie(self, nyckel, station, bilder, rita, **kw):
        """Se-sidor på rad. `bilder`: (rubrik, text); `rita(s, i)` ritar bild i på samma plats."""
        for i, (rubrik, text) in enumerate(bilder):
            s = self.sida(f"{nyckel}{i + 1}", "se", station, rubrik, text,
                          f"bild {i + 1} av {len(bilder)}", **kw)  # fmt: skip
            rita(s, i)

    def kolla(self, nyckel, station, fraga, svar, bild=None, hojd=0.0, text="Tryck på ditt svar."):
        """`svar`: (visa, rätt?, rubrik, förklaring, rita). `visa` är en text eller ett bråk (t, n)."""
        if sum(1 for a in svar if a[1]) != 1 or len(svar) != 3:
            raise Fel(f"{nyckel}: ska ha tre svar och exakt ett rätt")
        s = self.sida(nyckel, "kolla", station, fraga, text)
        y = s.y + 4
        if bild:
            bild(s, y)
            y += hojd
        h = min(108.0, (NER - y - 2 * 12) / 3)
        for i, (visa, ratt, rubrik, forklaring, rita) in enumerate(svar):
            y0 = y + i * (h + 12)
            s.ruta(V, y0, HO, y0 + h, w=1.6, rund=10)
            s.cirkel(V + 30, y0 + h / 2, 14, fyll=BLEK, w=1.2)
            s.skriv(V + 30, y0 + h / 2 + 5.5, "ABC"[i], 15, True, mitt=True)
            if isinstance(visa, tuple):
                s.brak((V + HO) / 2, y0 + h / 2, *visa, size=min(30, h * 0.34))
            else:
                s.text((V + 60, y0 + h / 2 - 12, HO - 12, y0 + h), visa, 17, fet=True)
            mal = f"{nyckel}-{'ratt' if ratt else 'fel' + 'ABC'[i]}"
            s.lank((V, y0, HO, y0 + h), mal)
            self.sist.append((mal, "ratt" if ratt else "fel", station, rubrik, forklaring, rita, nyckel))
        s.y = y + 3 * (h + 12)
        return s

    def slut(self, text, rader):
        """Självskattningen. `rader`: (jag kan ..., station att göra om)."""
        n = len(self.stationer)
        s = self.sida("slut", "beratta", n, "Hur gick det?", text)
        y = s.y + 24
        x = [HO - 150, HO - 90]
        s.skriv(x[0], y, "Säker", 12, True, mitt=True)
        s.skriv(x[1], y, "Nästan", 12, True, mitt=True)
        s.skriv(HO - 28, y, "Gör om", 12, True, mitt=True)
        y += 12
        for kan, st in rader:
            s.linje((V, y), (HO, y), w=0.6, farg=0.6)
            s.text((V, y + 12, x[0] - 22, y + 62), kan, 13)
            for cx in x:
                s.ruta(cx - 11, y + 16, cx + 11, y + 38, w=1.3, rund=3)
            s.knapp(HO - 56, y + 9, HO, y + 45, f"{st} »", f"st{st}", 14)
            y += 56
        s.linje((V, y), (HO, y), w=0.6, farg=0.6)
        s.y = y
        return s

    # --- vägen ----------------------------------------------------------------
    def _vagen(self):
        s = self._ny("vagen", "vagen", 0)
        s.skriv(V, 34, self.amne, 11, farg=GRA)
        s.skriv(V, 64, self.rubrik, 25, True)
        s.text((V, 72, HO, 112), self.fraga, 13)
        n = len(self.stationer)
        y0, steg = 134.0, min(52.0, (NER - 62 - 134) / (n - 1))
        xs = [V + 28 + 34 * (0.5 - 0.5 * np.cos(np.pi * i * 0.5)) for i in range(n)]
        t = np.linspace(0, n - 1, 12 * n)
        px = V + 28 + 34 * (0.5 - 0.5 * np.cos(np.pi * t * 0.5))
        stig = [(float(a), float(y0 + steg * b)) for a, b in zip(px, t, strict=True)]
        s.linje(*stig, w=13, farg=LJUS)
        s.linje(*stig, w=1.2, farg=1.0, streck="[5 5] 0")
        for i, (sort, namn) in enumerate(self.stationer):
            y = y0 + steg * i
            s.cirkel(xs[i], y, 15, fyll=1.0, w=2.0)
            s.skriv(xs[i], y + 5.5, str(i + 1), 15, True, mitt=True)
            s.skriv(V + 100, y - 4, SORTER[sort], 9, True, GRA)
            s.skriv(V + 100, y + 11, namn, 15, True)
            s.ruta(HO - 24, y - 12, HO, y + 12, w=1.3, rund=3)  # att bocka av
            h = max(TUMME, steg - 8) / 2
            s.lank((V, y - h, HO - 34, y + h), f"st{i + 1}")
        s.text((V, NER - 30, HO, NER + 8),
               "Tryck på en station. Bocka av när du är klar.\nFacit: öppna lagren och tänd ögat vid Facit.",
               11, farg=GRA)  # fmt: skip
        brand.signed(s.page, HO, H - 30, 16, align="right")

    # --- färdigt --------------------------------------------------------------
    def _fot(self, s: Sida, nasta: str | None):
        y0, y1 = H - 44, H - 9
        s.knapp(V, y0, V + 74, y1, "« Vägen", "vagen", 12)
        if nasta:
            s.knapp(HO - 74, y0, HO, y1, "Nästa »", nasta, 12)
        n = len(self.stationer)
        a, b = V + 100, HO - 100
        y = (y0 + y1) / 2
        s.linje((a, y), (b, y), w=1.0, farg=0.6)
        for i in range(n):
            x = a + (b - a) * i / (n - 1)
            nu, gjord = i + 1 == s.station, i + 1 < s.station
            s.cirkel(x, y, 6.5 if nu else 3.6, fyll=SVART if nu or gjord else 1.0, w=1.0)

    def klar(self):
        main = [s for s in self.sidor if s.nyckel != "vagen"]
        folj = {a.nyckel: b.nyckel for a, b in zip(main, main[1:], strict=False)}
        for s in main:
            # En Kolla-sida har inget "Nästa": svaret leder vidare.
            self._fot(s, None if s.sort == "kolla" else folj.get(s.nyckel))
        for mal, sort, station, rubrik, forklaring, rita, fraga in self.sist:
            s = self.sida(mal, sort, station, rubrik, forklaring)
            rita(s)
            if sort == "fel":
                s.knapp(V + 92, NER - 46, HO - 92, NER - 6, "Försök igen", fraga, 15, fylld=True)
            self._fot(s, folj[fraga] if sort == "ratt" else None)
        nr = {s.nyckel: i for i, s in enumerate(self.sidor)}
        for i in range(1, len(self.stationer) + 1):  # stationens första sida
            forsta = next((s for s in main if s.station == i), None)
            if forsta is None:
                raise Fel(f"station {i} har ingen sida")
            nr[f"st{i}"] = nr[forsta.nyckel]
        for s, r, mal in self.lankar:
            if mal not in nr:
                raise Fel(f"{s.nyckel}: länken till {mal} saknar mål")
            s.page.insert_link({"kind": pymupdf.LINK_GOTO, "from": r, "page": nr[mal],
                                "to": pymupdf.Point(0, 0)})  # fmt: skip
        for s in self.sidor:
            if s.sort == "fel" and not any(a is s and m == s.nyckel.rsplit("-", 1)[0] for a, _, m in self.lankar):
                raise Fel(f"{s.nyckel} leder inte tillbaka till sin fråga")
            for p, _ in s.facit:
                if p[:, 0].min() < 2 or p[:, 0].max() > W - 2 or p[:, 1].max() > NER + 2:
                    raise Fel(f"{s.nyckel}: facit utanför sidan")
        self.doc.set_toc([[1, "Vägen", 1]] + [
            [1, f"{i + 1}. {namn}", nr[f"st{i + 1}"] + 1] for i, (_, namn) in enumerate(self.stationer)
        ])  # fmt: skip
        self.doc.set_metadata({"title": self.rubrik, "creator": "rmink"})
        return self

    def skriv(self, ut: Path):
        ut.mkdir(parents=True, exist_ok=True)
        pdf = self.doc.tobytes(garbage=3, deflate=True)
        (ut / f"{self.namn}.pdf").write_bytes(pdf)
        uuids = UuidFactory(None)
        author = uuids()
        pages = []
        for s in self.sidor:
            if not s.facit:
                pages.append(RmdocPage(b""))
                continue
            p = InkPage(ENHET.width, ENHET.height, [
                Stroke(q * K, width=w, color=PenColor.BLACK, layer=FACIT_LAYER) for q, w in s.facit
            ], ["Layer 1"])  # fmt: skip
            p.hidden_layers = {FACIT_LAYER}
            pages.append(RmdocPage(write_page(p, ENHET, author), None, p.layers))
        fil = ut / f"{self.namn}.rmdoc"
        write_rmdoc(fil, self.namn, pages, [str(uuids()) for _ in pages], author, ENHET,
                    str(uuids()), pdf=pdf)  # fmt: skip
        return fil

    def bilder(self, facit: bool) -> list[Image.Image]:
        """Sidorna som de ser ut på plattan, i gråskala."""
        ut = []
        for s in self.sidor:
            px = s.page.get_pixmap(dpi=ENHET.dpi, colorspace=pymupdf.csGRAY)
            im = Image.frombytes("L", (px.width, px.height), px.samples)
            if facit:
                d = ImageDraw.Draw(im)
                for q, w in s.facit:
                    d.line([tuple(a) for a in (q * K).tolist()], fill=0, width=round(w), joint="curve")
            ut.append(im)
        return ut


def oversikt(bilder: list[Image.Image], fil: Path, kol=6, bredd_=470):
    h = round(bredd_ * H / W)
    rad = -(-len(bilder) // kol)
    ark = Image.new("L", (kol * (bredd_ + 16) + 16, rad * (h + 16) + 16), 150)
    for i, im in enumerate(bilder):
        ark.paste(im.resize((bredd_, h), Image.LANCZOS), (16 + i % kol * (bredd_ + 16), 16 + i // kol * (h + 16)))
    ark.save(fil)
