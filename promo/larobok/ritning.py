"""Läsa en ritning. Bygg, grunden. Boden är påhittad.

Väggens skikt, symbolerna och måttreglerna: src/rmink/knowledge/data (yttervägg YV1).
"""

import numpy as np

from figurer import person
from sidor import GRA, HO, NER, V, Bok

M = (V + HO) / 2
L, B, T = 4200, 3000, 312  # bodens utvändiga mått och väggens tjocklek, mm
FX, FB = 1500, 1200  # fönstret i långsidan: avstånd från hörnet, bredd (12x12)
DY, DB = 1100, 1000  # dörren i gaveln: avstånd från hörnet, bredd (10x21)
SNITT = 1200  # här sågar vi


# --- boden på snedden -----------------------------------------------------------
class Sned:
    def __init__(self, ox, oy, k):
        self.o, self.k = (ox, oy), k

    def __call__(self, x, y, z=0.0):
        a, b = np.radians(12), np.radians(34)
        return (self.o[0] + (x * np.cos(a) + y * 0.8 * np.cos(b)) * self.k,
                self.o[1] + (x * np.sin(a) - y * 0.8 * np.sin(b) - z) * self.k)  # fmt: skip

    def block(self, s, x0, y0, x1, y1, z, topp=0.25):
        s.yta([self(x0, y0), self(x1, y0), self(x1, y0, z), self(x0, y0, z)], fyll=0.95, w=1.3)
        s.yta([self(x1, y0), self(x1, y1), self(x1, y1, z), self(x1, y0, z)], fyll=0.80, w=1.3)
        s.yta([self(x0, y0, z), self(x1, y0, z), self(x1, y1, z), self(x0, y1, z)], fyll=topp, w=1.3)


def hus(s, p, snitt=False):
    h, nock, u = 2300, 3200, 220
    s.yta([p(0, 0), p(L, 0), p(L, 0, h), p(0, 0, h)], fyll=0.96, w=1.8)
    s.yta([p(L, 0), p(L, B), p(L, B, h), p(L, B / 2, nock), p(L, 0, h)], fyll=0.82, w=1.8)
    s.yta([p(-u, -u, h - 130), p(L + u, -u, h - 130), p(L + u, B / 2, nock + 60), p(-u, B / 2, nock + 60)],
          fyll=0.55, w=1.8)  # fmt: skip
    s.linje(p(L + u, B / 2, nock + 60), p(L + u, B + u, h - 130), w=4)
    f = [p(FX, 0, 900), p(FX + FB, 0, 900), p(FX + FB, 0, 2100), p(FX, 0, 2100)]
    s.yta(f, fyll=1.0, w=2)
    s.linje(p(FX + FB / 2, 0, 900), p(FX + FB / 2, 0, 2100), w=1.6)
    s.yta([p(L, DY), p(L, DY + DB), p(L, DY + DB, 2050), p(L, DY, 2050)], fyll=0.62, w=2)
    s.cirkel(*p(L, DY + 130, 1000), 2.4, fyll=0.0, w=0)
    if snitt:
        s.linje(p(-400, 0, SNITT), p(L, 0, SNITT), p(L, B + 300, SNITT), w=3.2, streck="[9 6] 0")


def halvt(s, p):
    """Boden avsågad 1200 mm över golvet."""
    s.yta([p(0, 0), p(L, 0), p(L, B), p(0, B)], fyll=0.98, w=1.2)
    z = SNITT
    p.block(s, 0, B - T, L, B, z)
    p.block(s, 0, T, T, B - T, z)
    p.block(s, L - T, DY + DB, L, B - T, z)
    p.block(s, L - T, T, L, DY, z)
    p.block(s, 0, 0, FX, T, z)
    p.block(s, FX, 0, FX + FB, T, 900, topp=1.0)
    p.block(s, FX + FB, 0, L, T, z)


# --- planen ------------------------------------------------------------------
class Plan:
    def __init__(self, x0, y0, k):
        self.x0, self.y0, self.k = x0, y0, k

    def __call__(self, x, y):  # y uppåt i ritningen
        return self.x0 + x * self.k, self.y0 + (B - y) * self.k

    def vagg(self, s, x0, y0, x1, y1):
        a, b = self(x0, y1), self(x1, y0)
        s.ruta(*a, *b, fyll=0.45, w=1.6)

    def rita(self, s, fonster=True, dorr=True):
        for r in ((0, B - T, L, B), (0, T, T, B - T), (L - T, DY + DB, L, B - T), (L - T, T, L, DY),
                  (0, 0, FX, T), (FX + FB, 0, L, T)):  # fmt: skip
            self.vagg(s, *r)
        if fonster:
            for q in self.fonster():
                s.linje(*q, w=1.3)
        if dorr:
            for q in self.dorr():
                s.linje(*q, w=1.6)

    def fonster(self):
        return [[self(FX, y), self(FX + FB, y)] for y in (0, T / 2, T)] + [
            [self(x, 0), self(x, T)] for x in (FX, FX + FB)
        ]

    def dorr(self):
        t = np.linspace(np.pi, np.pi / 2, 30)
        g = (L - T, DY)  # gångjärnet; dörren öppnas in i rummet
        return [[self(*g), self(g[0] - DB, g[1])],
                [self(g[0] + DB * np.cos(a), g[1] + DB * np.sin(a)) for a in t]]  # fmt: skip


def matt(s, x0, x1, y, stopp, text=(), sidled=False):
    """Måttlinje med snedstreck vid stoppen (mm från x0 till x1)."""
    tot = stopp[-1]
    def q(a, d=0.0):
        u = x0 + (x1 - x0) * a / tot
        return (y + d, u) if sidled else (u, y + d)
    s.linje(q(0), q(tot), w=1.0)
    for a in stopp:
        s.linje(q(a, -7), q(a, 7), w=0.9)
        u = q(a)
        s.linje((u[0] - 4, u[1] + 4), (u[0] + 4, u[1] - 4), w=2.0)
    ut = []
    for a, c, t in zip(stopp, stopp[1:], list(text) + [None] * len(stopp), strict=False):
        m = q((a + c) / 2)
        ut.append(m)
        if t:
            s.skriv(m[0] + (8 if sidled else 0), m[1] + (4 if sidled else -6), t, 13, True, mitt=not sidled)
    return ut


# --- väggen -------------------------------------------------------------------
KV = 0.56  # pt per mm
SKIKT = [  # utifrån och in: (nyckel, namn, mm)
    ("panel", "träpanel", 22), ("luft", "luftspalt", 28), ("vind", "gips, vindskydd", 9.5),
    ("stomme", "reglar och isolering", 195), ("sparr", "ångspärr", 0),
    ("inst", "inre reglar och isolering", 45), ("gips", "gips", 12.5),
]  # fmt: skip
assert sum(m for *_, m in SKIKT) == 312


def isol(s, x0, x1, y0, y1):
    n = max(2, round((x1 - x0) / 13))
    t = np.linspace(0, n, n * 12 + 1)
    s.linje(*zip((x0 + (x1 - x0) * t / n).tolist(),
                 ((y0 + y1) / 2 - (y1 - y0) / 2 * 0.92 * np.cos(np.pi * 2 * t)).tolist(), strict=True), w=0.9, farg=0.35)  # fmt: skip


def regel(s, x0, y0, x1, y1):
    s.ruta(x0, y0, x1, y1, fyll=1.0, w=2.0)
    s.linje((x0, y0), (x1, y1), w=1.0)
    s.linje((x0, y1), (x1, y0), w=1.0)


def vagg(s, y0, med):
    """Väggen i snitt, uppifrån sett, ute överst. Ger mitten av varje skikt."""
    y, mitten = y0, {}
    reg = [V + 10, V + 10 + 600 * KV]  # 600 mm från mitt till mitt
    for nyckel, _, mm in SKIKT:
        h = mm * KV
        a, b = y, y + h
        mitten[nyckel] = (a + b) / 2
        if nyckel in med:
            if nyckel == "panel":
                for i in range(6):
                    x = V + i * (HO - V) / 6
                    s.ruta(x, a, x + (HO - V) / 6, b, fyll=0.86, w=1.4)
            elif nyckel in ("vind", "gips"):
                s.ruta(V, a, HO, b, fyll=0.72, w=1.4)
            elif nyckel == "sparr":
                s.linje((V, a), (HO, a), w=3.4, streck="[10 5] 0")
            elif nyckel in ("stomme", "inst"):
                x0, x1 = reg if nyckel == "stomme" else (M - 45 * KV / 2, None)
                w = 45 * KV
                rutor = [(x0, x0 + w)] + ([(x1, x1 + w)] if x1 else [])
                if nyckel == "inst" or "isol" in med:
                    kant = [V] + [v for r in rutor for v in r] + [HO]
                    for p, q in zip(kant[::2], kant[1::2], strict=True):
                        isol(s, p, q, a, b)
                for p, q in rutor:
                    regel(s, p, a, q, b)
        y = b
    s.skriv(V, y0 - 10, "UTE", 12, True, GRA)
    s.skriv(V, y + 20, "INNE", 12, True, GRA)
    return mitten


def bygg() -> Bok:
    b = Bok("Läsa en ritning", "Läsa en ritning", "BYGG · GRUNDEN",
            "En ritning är ett hus som någon har sågat itu. Lär dig se vad strecken betyder.", [
        ("undra", "Vad är det här?"), ("se", "Från hus till plan"), ("prova", "Rita fönster och dörr"),
        ("kolla", "Hur hög är väggen?"), ("prova", "Fyll i måtten"), ("kolla", "Vad betyder 12x12?"),
        ("se", "Väggen, skikt för skikt"), ("prova", "Namnge skikten"), ("beratta", "Förklara för en kompis"),
    ])  # fmt: skip
    k = 0.078
    plan = Plan(M - L * k / 2, 170, k)

    # 1 Undra
    s = b.sida("undra", "undra", 1, "Vad är det här?", "Det här är en ritning av en liten bod. Vad tror du att de "
               "tre siffrorna visar? Gissa, och skriv.")  # fmt: skip
    plan.rita(s)
    for i, (x, y) in enumerate(((700, B - T / 2), (FX + FB / 2, T / 2 + 330), (L - T - 830, DY + 330))):
        s.cirkel(*plan(x, y), 11, fyll=1.0, w=1.6)
        s.skriv(plan(x, y)[0], plan(x, y)[1] + 4.7, str(i + 1), 13, True, mitt=True)
    for i, t in enumerate(("Vägg.", "Fönster.", "Dörr. Bågen visar hur den öppnas.")):
        y = 444 + 34 * i
        s.skriv(V, y, str(i + 1), 15, True)
        s.linje((V + 18, y + 3), (HO, y + 3), w=0.8, farg=GRA)
        s.ftext(V + 24, y - 2, t, 8)

    # 2 Se
    p = Sned(V + 22, 366, 0.0535)

    def se(s, i):
        if i < 2:
            hus(s, p, snitt=i == 1)
            if i == 1:
                s.skriv(V, 478, "snittet: 1200 mm över golvet", 13, True)
        elif i == 2:
            halvt(s, p)
            s.skriv(V, 478, "mörkt = här gick sågen genom väggen", 13, True)
        else:
            plan.rita(s)
            s.skriv(M, 440, "PLAN", 16, True, mitt=True)
            s.skriv(M, 458, "sett rakt uppifrån", 13, mitt=True)

    b.serie("plan", 2, [
        ("Här är boden", "Den har ett fönster på långsidan och en dörr på gaveln."),
        ("Såga den itu", "Tänk dig en såg som går vågrätt genom boden, tvärs över fönstret."),
        ("Lyft bort taket", "Nu ser du rakt ner i väggarna. Där sågen gick blir det mörkt."),
        ("Titta rakt uppifrån", "Det är en planritning. Hitta fönstret och dörren igen."),
    ], se)  # fmt: skip

    # 3 Prova
    s = b.sida("symbol", "prova", 3, "Rita fönster och dörr", "Hålen är tomma. Rita ett fönster i A och en dörr i B. "
               "Dörren ska öppnas inåt.")  # fmt: skip
    plan.rita(s, False, False)
    for t, x, y in (("A", FX + FB / 2, -330), ("B", L + 230, DY + DB / 2)):
        s.skriv(plan(x, y)[0], plan(x, y)[1] + 5, t, 16, True, mitt=True)
    for q in plan.fonster()[:3]:
        s.fstreck(*q)
    for q in plan.dorr():
        s.fstreck(*q)
    s.skriv(V, 462, "Fönster: tre tunna streck i väggen.", 13)
    s.skriv(V, 482, "Dörr: ett rakt streck och en kvarts cirkel.", 13)

    # 4 Kolla
    def skala(hojd, text, vaning=0):
        def rita(s):
            y1 = s.y + 268
            kk = min(238 / max(hojd, 1800), 0.12)
            h = hojd * kk
            s.linje((V, y1), (HO, y1), w=2)
            s.ruta(M - 90, y1 - h, M + 10, y1, fyll=0.85, w=1.8)
            for i in range(vaning):
                yy = y1 - h * (i + 0.5) / vaning
                for j in range(4):
                    s.ruta(M - 80 + j * 23, yy - 5, M - 69 + j * 23, yy + 6, fyll=1.0, w=0.8)
            person(s, M + 60, y1, 1800 * kk)
            s.text((V, y1 + 12, HO, y1 + 50), text, 15, True, mitt=True)
        return rita

    def vagghojd(s, y):
        s.ruta(M - 60, y + 2, M + 60, y + 78, fyll=0.85, w=1.8)
        matt(s, y + 2, y + 78, M + 84, [0, 2400], ["2400"], sidled=True)

    b.kolla("hojd", 4, "Hur hög är väggen?", [
        ("24 meter", False, "Så högt som ett höghus",
         "Du läste kanske måttet i centimeter. Men på en byggritning står måtten i millimeter. 1000 "
         "millimeter är en meter.", skala(24000, "24 meter är ungefär åtta våningar.", 8)),
        ("2,4 meter", True, "Ja, 2,4 meter!",
         "Måtten på en byggritning står i millimeter, fast ingen skriver ut det. 2400 millimeter är 2,4 "
         "meter.", skala(2400, "Lite högre än en lång person.")),
        ("24 centimeter", False, "Den kan man kliva över",
         "Du tog kanske bort två nollor. Från millimeter till centimeter tar man bort en: 2400 mm är 240 cm.",
         skala(240, "24 centimeter når inte till knät.")),
    ], vagghojd, 92)  # fmt: skip

    # 5 Prova
    assert FX + FB + 1500 == L and DY + DB + 900 == B
    s = b.sida("matt", "prova", 5, "Fyll i måtten", "Delmåtten ska bli lika mycket som hela måttet. Vilka två mått "
               "saknas? Skriv dem på strecken.")  # fmt: skip
    pl = Plan(V + 12, 156, 0.07)
    pl.rita(s)
    x0, x1, yb, xr = pl(0, 0)[0], pl(L, 0)[0], pl(0, 0)[1], pl(L, 0)[0]
    m = matt(s, x0, x1, yb + 32, [0, FX, FX + FB, L], [str(FX), str(FB), None])
    s.linje((m[2][0] - 24, m[2][1] - 5), (m[2][0] + 24, m[2][1] - 5), w=0.8, farg=GRA)
    s.ftext(m[2][0], m[2][1] - 8, str(L - FX - FB), 9, mitt=True)
    matt(s, x0, x1, yb + 64, [0, L], [str(L)])
    m = matt(s, yb, pl(0, B)[1], xr + 20, [0, DY, DY + DB, B], [str(DY), str(DB), None], sidled=True)
    s.linje((m[2][0] + 8, m[2][1] + 7), (m[2][0] + 50, m[2][1] + 7), w=0.8, farg=GRA)
    s.ftext(m[2][0] + 10, m[2][1] + 4, str(B - DY - DB), 9)
    s.skriv(x0, yb + 88, f"Boden är {B} mm bred.", 13)
    s.skriv(V, yb + 112, "Så här räknade jag:", 13, farg=GRA)
    s.rader(V, yb + 120, HO, NER - 8, 26)
    s.ftext(V + 12, yb + 140, f"{L} - {FX} - {FB} = {L - FX - FB}", 8)
    s.ftext(V + 12, yb + 166, f"{B} - {DY} - {DB} = {B - DY - DB}", 8)

    # 6 Kolla
    def fbild(cm, text, hel=False):
        def rita(s):
            y, kk = s.y + 16, 1.35
            w = cm * kk
            s.ruta(M - w / 2, y, M + w / 2, y + (120 if hel else cm) * kk, fyll=0.92, w=2.4)
            if cm > 50:
                s.linje((M, y), (M, y + 120 * kk), w=2)
            y1 = y + 120 * kk + 26
            matt(s, M - w / 2, M + w / 2, y1, [0, cm * 10])
            s.skriv(M, y1 + 24, f"{cm * 10} mm", 15, True, mitt=True)
            s.text((V, y1 + 34, HO, y1 + 66), text, 15, True, mitt=True)
        return rita

    def marke(s, y):
        for d in (0, 10, 20):
            s.linje((M - 94, y + 14 + d), (M + 94, y + 14 + d), w=1.3)
        s.ruta(V + 20, y + 14, M - 94, y + 34, fyll=0.45, w=1.6)
        s.ruta(M + 94, y + 14, HO - 20, y + 34, fyll=0.45, w=1.6)
        s.skriv(M, y + 56, "12x12", 17, True, mitt=True)

    b.kolla("modul", 6, "Hur brett är fönstret?", [
        ("12 centimeter", False, "Det blir en smal springa",
         "Siffran 12 är inte centimeter. Fönster mäts i moduler. En modul är 100 millimeter, alltså 10 "
         "centimeter.", fbild(12, "Så brett blir 12 centimeter.", True)),
        ("144 centimeter", False, "Du räknade kanske 12 gånger 12",
         "Krysset betyder inte gånger här. Det står mellan bredden och höjden: 12 moduler brett och 12 "
         "moduler högt.", fbild(144, "Lite för brett.", True)),
        ("120 centimeter", True, "Ja, 120 centimeter!",
         "12 moduler är 12 gånger 100 millimeter. Bredden står först, sedan höjden. En dörr som är 10x21 "
         "är 1000 bred och 2100 hög.", fbild(120, "12 moduler brett, 12 moduler högt.", True)),
    ], marke, 70)  # fmt: skip

    # 7 Se
    ny = [("Reglarna bär", {"stomme"}, "Vi ser väggen rakt uppifrån. Ett kryss betyder en regel som är avsågad. De "
           "står 600 mm från varandra.", "reglar 45x195"),
          ("Isoleringen värmer", {"isol"}, "Mellan reglarna ligger mineralull. Den ritas som en våg.",
           "mineralull 195"),
          ("Gipset stoppar vinden", {"vind"}, "Skivan utanpå hindrar vinden från att blåsa in i isoleringen.",
           "utvändig gips 9,5"),
          ("Panelen tar regnet", {"panel", "luft"}, "Bakom panelen finns en luftspalt. Där torkar vattnet som tar "
           "sig in.", "träpanel 22, luftspalt 28"),
          ("Plasten stoppar fukten", {"sparr"}, "Inneluften är fuktig. Ångspärren hindrar fukten från att gå ut i "
           "väggen.", "ångspärr"),
          ("Plats för rör och el", {"inst"}, "Ett skikt till med reglar och isolering. Rören går här, så "
           "att plasten slipper hål.", "reglar 45, mineralull 45"),
          ("Gips på insidan", {"gips"}, "Sist kommer skivan du målar och tapetserar. Nu är väggen 312 mm tjock.",
           "gips 12,5")]  # fmt: skip
    yv = 202.0

    def lager(s, i):
        med = set().union(*(n[1] for n in ny[: i + 1]))
        mitten = vagg(s, yv, med)
        for nyckel in ny[i][1]:
            yy = mitten["stomme" if nyckel == "isol" else nyckel]
            s.yta([(HO + 3, yy), (HO + 15, yy - 6), (HO + 15, yy + 6)], fyll=0.0, w=0)
        s.skriv(V, 446, "Nytt:", 13, farg=GRA)
        s.skriv(V + 36, 446, ny[i][3], 16, True)
        s.skriv(V, 470, "Måtten är i millimeter.", 12, farg=GRA)

    b.serie("vagg", 7, [(r, t) for r, _, t, _ in ny], lager)

    # 8 Prova
    s = b.sida("skikt", "prova", 8, "Namnge skikten", "Skriv vad varje siffra är. Bläddra tillbaka om du "
               "vill titta igen.")  # fmt: skip
    yv2 = 146.0
    mitten = vagg(s, yv2, {"isol"} | {n for n, *_ in SKIKT})
    # siffrorna på en rad över väggen, med en linje ner i sitt skikt
    for i, (nyckel, namn, _) in enumerate(SKIKT):
        x = V + 98 + i * 38 if i != 3 else V + 98 + 3 * 38
        s.linje((x, yv2 - 10), (x, mitten[nyckel]), w=2.6, farg=1.0)
        s.linje((x, yv2 - 10), (x, mitten[nyckel]), w=1.1)
        s.cirkel(x, mitten[nyckel], 2.8, fyll=0.0, w=0)
        s.cirkel(x, yv2 - 15, 9.5, fyll=1.0, w=1.4)
        s.skriv(x, yv2 - 10.6, str(i + 1), 12, True, mitt=True)
        xx, yy = V + (i // 4) * 196, 392 + (i % 4) * 34
        s.skriv(xx, yy, str(i + 1), 14, True)
        s.linje((xx + 14, yy + 3), (xx + 184, yy + 3), w=0.8, farg=GRA)
        s.ftext(xx + 18, yy - 2, namn, 7.2)

    # 9 Berätta
    s = b.sida("beratta", "beratta", 9, "Förklara för en kompis",
               "Din kompis ser ritningen av boden och undrar: \"Var är taket?\"\nRita och skriv så att "
               "kompisen förstår.")  # fmt: skip
    y = s.y + 8
    s.ruta(V, y, HO, y + 160, w=1.4, farg=GRA, rund=5)
    s.skriv(V + 8, y + 18, "Rita här", 12, farg=GRA)
    s.rader(V, y + 174, HO, NER - 8)
    s.ftext(V + 12, y + 199, "Planen visar huset avsågat, sett uppifrån. Taket är bortlyft, annars skulle man inte "
            "se rummet. Mörkt är vägg som sågen gick igenom.", 7.5, bryt=HO - V - 24)  # fmt: skip
    b.slut("Sätt ett kryss på varje rad. Tryck på siffran om du vill göra om en station.", [
        ("Jag vet hur en plan blir till.", 2), ("Jag känner igen fönster och dörr.", 3),
        ("Jag läser mått i millimeter.", 4), ("Jag kan räkna ut ett mått som saknas.", 5),
        ("Jag kan namnge skikten i en vägg.", 7),
    ])  # fmt: skip
    return b.klar()
