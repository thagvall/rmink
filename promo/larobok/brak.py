"""Bråk: lika stora delar. Matematik, åk 5."""

from fractions import Fraction

import numpy as np

from sidor import BLEK, GRA, HO, LJUS, NER, SVART, V, Bok

M = (V + HO) / 2


def kaka(s, x0, y0, x1, y1, kol=1, rad=1, fyll=(), delar=True):
    """En chokladkaka i kol x rad bitar; `fyll` är de mörka bitarnas nummer."""
    s.ruta(x0, y0, x1, y1, fyll=1.0, w=2.2, rund=4)
    b, h = (x1 - x0) / kol, (y1 - y0) / rad
    for i in range(kol * rad):
        a, c = x0 + i % kol * b, y0 + i // kol * h
        if i in fyll:
            s.ruta(a + 2, c + 2, a + b - 2, c + h - 2, fyll=0.62, w=0)
            if min(b, h) > 26:  # chokladbitens fasade kant
                s.ruta(a + 8, c + 8, a + b - 8, c + h - 8, fyll=0.72, w=0, rund=2)
        if delar:
            s.ruta(a, c, a + b, c + h, w=1.6)
    s.ruta(x0, y0, x1, y1, w=2.4, rund=4)


def tarta(s, x, y, r, n, fyll=()):
    v = [-np.pi / 2 + 2 * np.pi * i / n for i in range(n + 1)]
    for i in fyll:
        t = np.linspace(v[i], v[i + 1], 24)
        s.yta([(x, y)] + [(x + r * np.cos(a), y + r * np.sin(a)) for a in t], fyll=0.68, w=0)
    s.cirkel(x, y, r, w=2.4)
    for a in v[:-1]:
        s.linje((x, y), (x + r * np.cos(a), y + r * np.sin(a)), w=1.6)


def bygg() -> Bok:
    b = Bok("Bråk", "Bråk: lika stora delar", "MATEMATIK · ÅK 5",
            "Hur kan en åttondel vara mindre än en fjärdedel, när 8 är större än 4?", [
        ("undra", "Vem får mest?"), ("se", "Dela i lika delar"), ("prova", "Skugga bråket"),
        ("kolla", "Vilket är störst?"), ("se", "Samma mängd, fler bitar"),
        ("prova", "Bråk på tallinjen"), ("kolla", "Vilka är lika mycket?"),
        ("beratta", "Förklara för en kompis"),
    ])  # fmt: skip
    x0, x1 = V + 8, HO - 8

    # 1 Undra
    s = b.sida("undra", "undra", 1, "Vem får mest choklad?",
               "Alva och Omar har varsin likadan kaka. Alva äter en tredjedel av sin. Omar äter en "
               "fjärdedel av sin.\nRita hur du tror att de delar. Skugga det de äter.")  # fmt: skip
    y = s.y + 24
    for namn, n in (("Alva", 3), ("Omar", 4)):
        s.skriv(x0, y, namn, 15, True)
        s.brak(x0 + 58, y - 5, 1, n, 13)
        kaka(s, x0, y + 16, x1, y + 98, delar=False)
        for i in range(1, n):
            x = x0 + (x1 - x0) * i / n
            s.fstreck((x, y + 16), (x, y + 98))
        s.fskugga(x0, y + 16, x0 + (x1 - x0) / n, y + 98)
        y += 132
    s.skriv(x0, y + 4, "Jag tror att ...", 13, farg=GRA)
    s.rader(x0, y + 12, x1, NER - 8)
    s.ftext(x0 + 12, y + 37, "Alva får mest. Färre delar ger större bitar.", 7.5)

    # 2 Se: samma kaka, samma plats
    ky0, ky1 = 190.0, 350.0

    def dela(s, i):
        if i == 0:
            kaka(s, x0, ky0, x1, ky1)
            s.skriv(M, ky1 + 62, "1 hel", 30, True, mitt=True)
        elif i in (1, 2):
            kaka(s, x0, ky0, x1, ky1, 4, fyll=(0,) if i == 1 else (0, 1, 2))
            for j in range(4):
                s.skriv(x0 + (x1 - x0) * (j + 0.5) / 4, ky0 - 10, str(j + 1), 13, farg=GRA, mitt=True)
            t = 1 if i == 1 else 3
            s.brak(M, ky1 + 78, t, 4, 44)
            s.pil((M + 86, ky1 + 60), (M + 28, ky1 + 60), w=1.4)
            s.skriv(M + 92, ky1 + 57, "täljaren:", 12, True)
            s.skriv(M + 92, ky1 + 72, "delar vi tar", 12)
            s.pil((M + 86, ky1 + 104), (M + 28, ky1 + 104), w=1.4)
            s.skriv(M + 92, ky1 + 101, "nämnaren:", 12, True)
            s.skriv(M + 92, ky1 + 116, "lika delar", 12)
        else:
            s.ruta(x0, ky0, x1, ky1, w=2.4, rund=4)
            snitt = [0, 0.13, 0.36, 0.62, 1.0]
            for a, c in zip(snitt, snitt[1:], strict=False):
                s.linje((x0 + (x1 - x0) * c, ky0), (x0 + (x1 - x0) * c, ky1), w=1.6)
                s.skriv(x0 + (x1 - x0) * (a + c) / 2, (ky0 + ky1) / 2 + 9, "?", 26, True, mitt=True)
            s.text((V, ky1 + 34, HO, ky1 + 100), "Fyra delar, men inga fjärdedelar.", 19, True, mitt=True)

    b.serie("dela", 2, [
        ("Här är en hel kaka", "Bläddra framåt och titta på kakan. Den ligger kvar på samma plats."),
        ("Dela den i fyra lika delar", "Alla delar är lika stora. Då heter varje del en fjärdedel."),
        ("Ta tre av delarna", "Kakan har fortfarande fyra lika delar. Vi tar tre av dem: tre fjärdedelar."),
        ("Är det här fjärdedelar?", "Delarna är fyra, men olika stora. Ett bråk behöver lika stora delar."),
    ], dela)  # fmt: skip

    # 3 Prova
    s = b.sida("skugga", "prova", 3, "Skugga bråket", "Skugga så stor del av varje figur som bråket säger. "
               "Vilka delar du väljer spelar ingen roll, bara antalet.")  # fmt: skip
    y = s.y + 16
    s.brak(x0 + 26, y + 36, 3, 4, 28)
    kaka(s, x0 + 80, y, x1, y + 80, 4)
    bb = (x1 - x0 - 80) / 4
    for i in range(3):
        s.fskugga(x0 + 80 + i * bb, y, x0 + 80 + (i + 1) * bb, y + 80)
    y += 104
    s.brak(x0 + 26, y + 50, 5, 8, 28)
    kaka(s, x0 + 80, y, x1, y + 108, 4, 2)
    for i in range(5):
        a, c = x0 + 80 + i % 4 * bb, y + i // 4 * 54
        s.fskugga(a, c, a + bb, c + 54)
    y += 128
    s.brak(x0 + 26, y + 52, 2, 3, 28)
    cx, cy, r = (x0 + 80 + x1) / 2, y + 56, 56
    tarta(s, cx, cy, r, 3)
    for c in np.arange(-r, r, 6.0):  # två av tre: allt utom den sista tredjedelen
        d = np.linspace(-r, r, 160)
        p = np.column_stack([cx + (d + c) / np.sqrt(2) * 1.0, cy + (c - d) / np.sqrt(2)])
        q = p - (cx, cy)
        v = (np.degrees(np.arctan2(q[:, 1], q[:, 0])) + 90) % 360
        inne = p[(np.hypot(*q.T) < r) & (v < 240)]
        if len(inne) > 3:
            hopp = np.flatnonzero(np.hypot(*np.diff(inne, axis=0).T) > 3)
            for del_ in np.split(inne, hopp + 1):
                if len(del_) > 3:
                    s.fstreck(del_[0], del_[-1], w=1.8)

    # 4 Kolla
    def jamfor(par, tips):
        def rita(s):
            y = s.y + 16
            h = 80 if len(par) == 2 else 64
            for n in par:
                s.brak(x0 + 14, y + h / 2 - 1, 1, n, 20)
                kaka(s, x0 + 42, y, x1, y + h, n, fyll=(0,))
                y += h + 18
            s.text((V, y + 4, HO, y + 60), tips, 15, True, mitt=True)
        return rita

    assert max(Fraction(1, 3), Fraction(1, 4), Fraction(1, 8)) == Fraction(1, 3)
    b.kolla("storst", 4, "Vilket bråk är störst?", [
        ((1, 8), False, "8 är störst, men bitarna?",
         "Du tittade kanske på siffran 8. Men 8 betyder att kakan delas i åtta delar. Fler delar "
         "ger mindre bitar.", jamfor((8, 3), "Vilken mörk bit är störst?")),
        ((1, 4), False, "Nära, men en är större",
         "En fjärdedel är större än en åttondel. Men det finns ett bråk till, där kakan delas i "
         "ännu färre delar.", jamfor((8, 4, 3), "Färre delar, större bitar.")),
        ((1, 3), True, "Ja, en tredjedel är störst!",
         "Kakan delas i bara tre delar. Då blir varje bit stor. Ju större nämnare, desto mindre "
         "bitar.", jamfor((3, 4, 8), "Större nämnare, mindre bitar.")),
    ])  # fmt: skip

    # 5 Se: skuggan ligger still, strecken blir fler
    def finare(s, i):
        n = (2, 4, 8)[i]
        kaka(s, x0, ky0, x1, ky1, n, fyll=range(n // 2))
        y = ky1 + 70
        xs = [M] if i == 0 else [M - 60, M + 60] if i == 1 else [M - 120, M, M + 120]
        for j, x in enumerate(xs):
            s.brak(x, y, 2**j, 2 ** (j + 1), 40)
            if j:
                s.skriv((xs[j - 1] + x) / 2, y + 12, "=", 32, True, mitt=True)
        if i:
            s.text((V, y + 56, HO, y + 100), "Täljaren och nämnaren blev båda dubbelt så stora.", 14, mitt=True)

    b.serie("finare", 5, [
        ("Halva kakan är mörk", "Titta på den mörka delen. Bläddra sedan framåt. Ändras den?"),
        ("Dela varje del i två", "Nu är det fyra delar och två är mörka. Lika mycket choklad som förut."),
        ("Dela en gång till", "Åtta delar, fyra mörka. Fortfarande precis halva kakan."),
    ], finare)  # fmt: skip

    # 6 Prova: tallinjen
    s = b.sida("tallinje", "prova", 6, "Var bor bråken?", "Tallinjen går från 0 till 1 och är delad i åtta "
               "lika delar. Dra en pil från varje bråk till rätt streck.")  # fmt: skip
    a, c, ly = x0 + 14, x1 - 14, 320.0
    s.linje((a, ly), (c, ly), w=2.4)
    for i in range(9):
        x = a + (c - a) * i / 8
        s.linje((x, ly - (16 if i in (0, 8) else 10)), (x, ly + (16 if i in (0, 8) else 10)), w=2.0)
    s.skriv(a, ly + 38, "0", 20, True, mitt=True)
    s.skriv(c, ly + 38, "1", 20, True, mitt=True)
    brak = [(3, 4), (1, 8), (1, 2), (5, 8)]
    for j, (t, n) in enumerate(brak):
        x = a + (c - a) * (j + 0.5) / 4
        s.ruta(x - 26, 180, x + 26, 238, w=1.4, rund=8)
        s.brak(x, 208, t, n, 22)
        s.fpil((x, 241), (a + (c - a) * float(Fraction(t, n)), ly - 14))
    s.skriv(V, 400, "Vilka två bråk ligger närmast varandra? Hur långt är det mellan dem?", 12.5)
    s.rader(x0, 410, x1, NER - 8)
    ord_ = sorted(Fraction(*q) for q in brak)
    avst = {(p, q): q - p for p, q in zip(ord_, ord_[1:], strict=False)}
    minst = [k for k, v in avst.items() if v == min(avst.values())]
    assert minst == [(Fraction(1, 2), Fraction(5, 8)), (Fraction(5, 8), Fraction(3, 4))]
    s.ftext(x0 + 12, 435, "1/2 och 5/8, eller 5/8 och 3/4. Båda: 1/8.", 7.5)

    # 7 Kolla
    def rad2(par, tips):
        def rita(s):
            y = s.y + 16
            for t, n in par:
                s.brak(x0 + 14, y + 44, t, n, 24)
                kaka(s, x0 + 42, y, x1, y + 90, n, fyll=range(t))
                y += 112
            s.text((V, y + 2, HO, y + 60), tips, 15, True, mitt=True)
        return rita

    assert Fraction(4, 6) == Fraction(2, 3) and Fraction(3, 4) != Fraction(2, 3) != Fraction(2, 6)

    def tva_tredjedelar(s, y):
        s.brak(x0 + 14, y + 30, 2, 3, 22)
        kaka(s, x0 + 42, y + 2, x1, y + 62, 3, fyll=(0, 1))

    b.kolla("lika", 7, "Vilket är lika mycket som 2/3?", [
        ((3, 4), False, "Plus ett gör det inte lika",
         "Du la kanske till 1 både uppe och nere. Då blir det en annan mängd. Jämför de mörka "
         "delarna.", rad2([(2, 3), (3, 4)], "3/4 är lite mer.")),
        ((4, 6), True, "Ja, 4/6 är lika mycket!",
         "Varje tredjedel har delats i två. Dubbelt så många delar, och dubbelt så många mörka.",
         rad2([(2, 3), (4, 6)], "Samma mängd, fler bitar.")),
        ((2, 6), False, "Bitarna blev mindre",
         "Det är sex delar nu, så varje bit är hälften så stor. Då räcker det inte med två. Hur "
         "många behövs?", rad2([(2, 3), (2, 6)], "2/6 är bara hälften.")),
    ], tva_tredjedelar, 78)  # fmt: skip

    # 8 Berätta
    s = b.sida("beratta", "beratta", 8, "Förklara för en kompis",
               "Din kompis säger: \"En åttondel är större än en fjärdedel, för 8 är större än 4.\"\n"
               "Rita och skriv så att kompisen förstår.")  # fmt: skip
    y = s.y + 8
    kaka(s, x0, y, x1, y + 62, delar=False)
    kaka(s, x0, y + 76, x1, y + 138, delar=False)
    for n, yy in ((8, y), (4, y + 76)):
        for i in range(1, n):
            x = x0 + (x1 - x0) * i / n
            s.fstreck((x, yy), (x, yy + 62))
        s.fskugga(x0, yy, x0 + (x1 - x0) / n, yy + 62)
    s.rader(x0, y + 154, x1, NER - 8)
    s.ftext(x0 + 12, y + 179, "8 betyder åtta delar. När kakan delas i fler delar blir varje del "
            "mindre. Därför är 1/8 mindre än 1/4.", 7.5, bryt=x1 - x0 - 24)  # fmt: skip
    b.slut("Sätt ett kryss på varje rad. Tryck på siffran om du vill göra om en station.", [
        ("Jag vet vad täljaren och nämnaren betyder.", 2), ("Jag kan skugga ett bråk.", 3),
        ("Jag kan säga vilket bråk som är störst.", 4), ("Jag kan hitta bråk som är lika mycket.", 5),
        ("Jag kan sätta ut bråk på tallinjen.", 6),
    ])  # fmt: skip
    return b.klar()
