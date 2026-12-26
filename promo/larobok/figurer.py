"""Figurer som flera sidor i ett kapitel delar: samma bild på samma plats, med fler lager."""

import numpy as np

from rmink.workbook import maps
from rmink.workbook.model import MapFigure
from sidor import GRA, HO, SVART, V

# --- vattnets kretslopp ------------------------------------------------------
LB, LH = 381.0, 300.0  # landskapets mått; x börjar vid V


def moln(s, x, y, k=1.0, fyll=1.0):
    bubblor = [(-34, 4, 15), (-15, -8, 20), (10, -12, 23), (32, 2, 17), (0, 8, 17), (-20, 9, 13), (20, 10, 13)]
    for a, b, r in bubblor:
        s.cirkel(x + a * k, y + b * k, r * k + 1.3, fyll=SVART, w=0)
    for a, b, r in bubblor:
        s.cirkel(x + a * k, y + b * k, r * k, fyll=fyll, w=0)


def ytan():
    """Markens överkant från stranden till berget, i landskapets mått."""
    p = [(128, 206), (150, 197), (185, 189), (225, 180), (252, 164), (280, 132), (303, 104), (318, 92),
         (334, 101), (352, 121), (381, 134)]  # fmt: skip
    x = np.linspace(128, 381, 90)
    return list(zip(x.tolist(), np.interp(x, *zip(*p, strict=True)).tolist(), strict=True))


def vagpil(s, x, y0, y1, facit=False):
    t = np.linspace(0, 1, 40)
    pts = list(zip((x + 5 * np.sin(t * 4 * np.pi)).tolist(), (y0 + (y1 - y0) * t).tolist(), strict=True))
    pts += [(x, y1 - 8)]
    (s.fpil if facit else s.pil)(*pts)


def landskap(s, y0, lager=()):
    """Hav, land och berg med överkanten vid y0. `lager`: anga moln vind regn rinn grund."""
    def q(x, y):
        return V + x, y0 + y

    s.ruta(V, y0, V + LB, y0 + LH, fyll=1.0, w=0)
    mark = ytan()
    s.yta([q(*p) for p in mark] + [q(LB, LH), q(0, LH), q(0, 262), q(60, 252)], fyll=0.90, w=0)
    if "grund" in lager:
        s.yta([q(x, max(y + 34, 214)) for x, y in mark if x > 146] + [q(LB, 262), q(84, 262), q(76, 246), q(104, 233)],
              fyll=0.66, w=0)  # fmt: skip
    s.yta([q(0, 206), q(128, 206), q(104, 232), q(60, 252), q(0, 262)], fyll=0.72, w=0)
    s.linje(*[q(*p) for p in mark], w=2.2)
    s.linje(q(128, 206), q(104, 232), q(60, 252), q(0, 262), w=1.4)
    s.linje(q(0, 206), q(128, 206), w=1.8)
    for x, y in ((14, 218), (52, 226), (84, 217), (30, 240)):
        s.linje(q(x, y), q(x + 6, y - 3), q(x + 12, y), q(x + 18, y - 3), q(x + 24, y), w=1.0)
    # snö på toppen, hus och träd
    s.yta([q(304, 103), q(318, 92), q(333, 100), q(326, 106), q(318, 102), q(311, 109)], fyll=1.0, w=1.2)
    s.ruta(*q(196, 168), *q(216, 187), fyll=1.0, w=1.4)
    s.yta([q(192, 169), q(206, 156), q(220, 169)], fyll=0.45, w=1.2)
    for x in (160, 174, 234):
        y = float(np.interp(x, *zip(*mark, strict=True)))
        s.linje(q(x, y), q(x, y - 8), w=2)
        s.yta([q(x - 8, y - 7), q(x, y - 30), q(x + 8, y - 7)], fyll=0.55, w=1.0)
    sx, sy = q(38, 40)
    s.cirkel(sx, sy, 19, fyll=1.0, w=2)
    for a in np.linspace(0, 2 * np.pi, 12, endpoint=False):
        s.linje((sx + 25 * np.cos(a), sy + 25 * np.sin(a)), (sx + 33 * np.cos(a), sy + 33 * np.sin(a)), w=1.8)
    if "anga" in lager:
        for x in (30, 62, 94):
            vagpil(s, V + x, y0 + 198, y0 + 112)
    if "moln" in lager:
        moln(s, *q(134, 56))
    if "vind" in lager:
        s.pil(q(190, 50), q(244, 50), w=2.4, spets=11)
    if "vind" in lager:
        moln(s, *q(310, 42), 1.1, fyll=0.72 if "regn" in lager else 0.9)
    if "regn" in lager:
        for x, y in ((272, 74), (286, 80), (300, 72), (330, 74), (344, 84), (358, 76), (279, 98), (350, 104), (364, 100)):
            s.linje(q(x, y), q(x - 4, y + 12), w=1.8)
    if "rinn" in lager:
        s.pil(*[q(x, y - 7) for x, y in mark if 132 < x < 158][::-1], w=2.6, spets=10)
        s.pil(*[q(x, y - 7) for x, y in mark if 246 < x < 296][::-1], w=2.6, spets=10)
    if "grund" in lager:
        s.pil(q(344, 148), q(344, 176), w=2.2, spets=9)
        s.pil(q(290, 238), q(236, 243), w=2.2, spets=9)
        s.pil(q(190, 246), q(136, 248), w=2.2, spets=9)
    s.ruta(V, y0, V + LB, y0 + LH, w=1.6)
    return q


def ord_(s, x, y, text, size=13):
    """Ett ord på vit botten i en bild."""
    from sidor import bredd

    b = bredd(text, size, True)
    s.ruta(x - b / 2 - 4, y - size, x + b / 2 + 4, y + 4, fyll=1.0, w=0.8, rund=3)
    s.skriv(x, y, text, size, True, mitt=True)


# --- Sverigekartan ------------------------------------------------------------
LANDSDELAR = ["Norrland", "Svealand", "Götaland"]


class Karta:
    def __init__(self, x0, y0, x1, y1):
        self.box = (x0, y0, x1, y1)
        self.fig = MapFigure(lakes=list(maps.sverige().lakes))
        self.vy = maps.view_of(self.fig, self.box)
        self.m = maps.sverige()

    def rita(self, s, fyll=None, sjoar=True, granser=False):
        fyll = fyll or {}
        for d in LANDSDELAR:
            for namn in maps.landsdel(d):
                for ring in self.m.landskap[namn].rings:
                    a = maps.clipped_area(self.vy.page(ring), self.box)
                    if len(a) > 2:
                        f = fyll.get(d, 1.0)
                        s.yta(a.tolist(), fyll=f, w=0.6, farg=f)
        if granser:
            for p in self.granser():
                s.linje(*p.tolist(), w=1.3, farg=0.25)
        for p in maps.outline(self.vy, self.box):
            s.linje(*p.tolist(), w=1.3)
        if sjoar:
            for p in maps.lake_paths(self.fig, self.vy, self.box):
                s.yta(p.tolist(), fyll=0.35 if sjoar == "morka" else 1.0, w=0.8)

    def granser(self):
        """Bara gränserna mellan landsdelarna."""
        namn = list(self.m.landskap)
        ut = []
        for arc, (a, b) in zip(self.m.arcs, self.m.sides, strict=True):
            if a == 0 or b == 0:  # 0 är havet och grannländerna
                continue
            if self.m.landskap[namn[a - 1]].landsdel != self.m.landskap[namn[b - 1]].landsdel:
                ut.append(self.vy.page(arc))
        return ut

    def stad(self, namn):
        x, y = self.vy.page(np.array(self.m.city(namn)))
        return float(x), float(y)

    def mitt(self, d):
        """En punkt inne i landsdelen, för dess namn."""
        p = [self.vy.page(np.array(self.m.landskap[n].anchor)) for n in
             {"Norrland": ["Lappland", "Ångermanland"], "Svealand": ["Dalarna", "Värmland", "Västmanland"],
              "Götaland": ["Småland"]}[d]]  # fmt: skip
        return float(np.mean([a[0] for a in p])), float(np.mean([a[1] for a in p]))


def yta_km2(d) -> float:
    ut = 0.0
    for namn in maps.landsdel(d):
        for r in maps.sverige().landskap[namn].rings:
            ut += abs(float(np.sum(r[:-1, 0] * r[1:, 1] - r[1:, 0] * r[:-1, 1]))) / 2
    return ut


def person(s, x, y, h=34.0, fyll=0.25):
    s.cirkel(x, y - h * 0.84, h * 0.15, fyll=fyll, w=0)
    s.ruta(x - h * 0.17, y - h * 0.66, x + h * 0.17, y - h * 0.26, fyll=fyll, w=0, rund=4)
    s.ruta(x - h * 0.14, y - h * 0.32, x - h * 0.02, y, fyll=fyll, w=0)
    s.ruta(x + h * 0.02, y - h * 0.32, x + h * 0.14, y, fyll=fyll, w=0)


__all__ = ["GRA", "HO", "LANDSDELAR", "Karta", "landskap", "moln", "ord_", "person", "vagpil", "yta_km2"]
