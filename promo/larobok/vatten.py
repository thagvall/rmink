"""Vattnets resa. NO, åk 4-6. Vad ett moln består av: SMHI:s kunskapsbank."""

import numpy as np

from figurer import landskap, moln, ord_, vagpil
from sidor import GRA, HO, NER, V, Bok

M = (V + HO) / 2
Y0 = 158.0  # landskapets överkant, samma på alla sidor


def pol(s, x, y, b, facit=False):
    t = np.linspace(0, 2 * np.pi, 60)
    r = 1 + 0.12 * np.sin(3 * t) + 0.06 * np.cos(5 * t)
    pts = list(zip((x + b * r * np.cos(t)).tolist(), (y + b * 0.28 * r * np.sin(t)).tolist(), strict=True))
    if facit:
        s.fstreck(*pts)
    else:
        s.yta(pts, fyll=0.68, w=1.8)


def glas(s, x, y, k=1.0, droppar=False, lock=False, morkt=False):
    """Ett glas vatten med is; x mitt, y botten."""
    def q(a, b):
        return x + a * k, y - b * k
    s.yta([q(-31, 78), q(31, 78), q(25, 3), q(-25, 3)], fyll=0.40 if morkt else 0.82, w=0)
    for a, b in ((-20, 62), (2, 66), (-8, 50)):
        s.ruta(*q(a, b + 14), *q(a + 15, b), fyll=1.0, w=1.2, rund=2)
    s.linje(q(-34, 100), q(-26, 0), q(26, 0), q(34, 100), w=2.4)
    s.linje(q(-34, 100), q(34, 100), w=1.4)
    if lock:
        s.ruta(*q(-40, 108), *q(40, 100), fyll=0.3, w=1.0, rund=3)
    if droppar:
        for a, b in ((-39, 70), (-37, 50), (-34, 28), (-31, 10), (39, 64), (37, 44), (34, 22), (31, 6)):
            s.cirkel(*q(a, b), 3.2 * k, fyll=1.0, w=1.3)


def bygg() -> Bok:
    b = Bok("Vattnets resa", "Vattnets resa", "NO · ÅK 4-6",
            "Vattnet i ditt glas har varit moln, regn och hav. Hur går det till?", [
        ("undra", "Vart tar pölen vägen?"), ("se", "Följ vattnet runt"), ("prova", "Rita resan själv"),
        ("kolla", "Vad är ett moln?"), ("prova", "Gör själv: det kalla glaset"),
        ("kolla", "Var kom dropparna ifrån?"), ("beratta", "Jag är en droppe"),
    ])  # fmt: skip

    # 1 Undra
    s = b.sida("undra", "undra", 1, "Vart tar pölen vägen?",
               "Klockan 8 ligger det en stor pöl på skolgården. Solen skiner hela dagen. Rita pölen "
               "klockan 11 och klockan 14.")  # fmt: skip
    y, bb = s.y + 8, (HO - V - 20) / 3
    for i, kl in enumerate(("8", "11", "14")):
        x = V + i * (bb + 10)
        s.ruta(x, y, x + bb, y + 150, w=1.4, rund=5)
        s.skriv(x + 9, y + 20, f"kl {kl}", 13, True)
        s.linje((x, y + 88), (x + bb, y + 88), w=1.2)
        pol(s, x + bb / 2, y + 116, (46, 30, 13)[i], facit=i > 0)
    y += 180
    s.skriv(V, y, "Vart tog vattnet vägen?", 14, True)
    s.rader(V, y + 10, HO, NER - 8)
    s.ftext(V + 12, y + 35, "Solen värmde pölen. Vattnet blev ånga i luften, och den syns inte. Lite "
            "vatten kan också ha runnit ner i marken.", 7.5, bryt=HO - V - 24)  # fmt: skip

    # 2 Se: samma landskap, en sak till per sida
    steg = [
        ("Solen värmer havet", "Det mesta av jordens vatten finns i havet. Solen värmer ytan. Bläddra och se "
         "vad som händer.", ()),
        ("Vattnet stiger, utan att synas", "En del av vattnet blir vattenånga och stiger. Ångan är en gas som "
         "inte syns.", ("anga",)),
        ("Ångan blir ett moln", "Högt upp är det kallt. Där blir ångan till små, små droppar. Nu kan du se "
         "vattnet igen.", ("anga", "moln")),
        ("Vinden tar med sig molnet", "Molnet blåser in över land. Vid berget pressas luften uppåt och blir "
         "ännu kallare.", ("anga", "moln", "vind")),
        ("Dropparna blir tunga", "Dropparna slår ihop sig och blir större. Till slut faller de som regn, snö "
         "eller hagel.", ("anga", "moln", "vind", "regn")),
        ("Tillbaka till havet", "Vattnet rinner i bäckar och älvar. En del sjunker ner och blir grundvatten. "
         "Sedan börjar resan om.", ("anga", "moln", "vind", "regn", "rinn", "grund")),
    ]  # fmt: skip
    namn = [None, ("Avdunstning", 74, 150), ("Kondensation", 134, 100), ("Vind", 218, 38),
            ("Nederbörd", 222, 98), None]  # fmt: skip

    def se(s, i):
        q = landskap(s, Y0, steg[i][2])
        if namn[i]:
            t, x, y = namn[i]
            ord_(s, *q(x, y), t)
        if i == 5:
            ord_(s, *q(214, 218), "Grundvatten")
            ord_(s, *q(236, 142), "Avrinning")
        # vad vattnet är just nu
        s.skriv(V, Y0 + 326, "Vattnet är nu:", 13, farg=GRA)
        nu = ["flytande", "gas", "flytande, små droppar", "flytande, små droppar", "flytande eller is", "flytande"][i]
        s.skriv(V + 92, Y0 + 326, nu, 15, True)

    b.serie("resa", 2, [(a, t) for a, t, _ in steg], se)

    # 3 Prova
    s = b.sida("rita", "prova", 3, "Rita vattnets resa",
               "Rita pilar som visar hur vattnet rör sig, hela varvet runt. Skriv sedan namnet på varje "
               "siffra.")  # fmt: skip
    q = landskap(s, 148.0)
    moln(s, *q(134, 56))
    moln(s, *q(310, 42), 1.1, fyll=0.9)
    platser = [("Avdunstning", 74, 156), ("Kondensation", 134, 60), ("Nederbörd", 318, 74), ("Avrinning", 246, 152),
               ("Grundvatten", 236, 262)]  # fmt: skip
    for i, (_, x, y) in enumerate(platser):
        s.cirkel(*q(x, y), 10, fyll=1.0, w=1.6)
        s.skriv(q(x, y)[0], q(x, y)[1] + 4.5, str(i + 1), 12.5, True, mitt=True)
    for x in (34, 104):
        vagpil(s, V + x, 148 + 198, 148 + 112, facit=True)
    s.fpil(q(190, 50), q(246, 50))
    for x in (290, 346):
        s.fpil(q(x, 74), q(x - 5, 98))
    s.fpil(q(286, 118), q(258, 150))
    s.fpil(q(180, 182), q(140, 193))
    s.fpil(q(344, 142), q(344, 176))
    s.fpil(q(214, 262), q(140, 256))
    y = 148 + 300 + 26
    for i, (t, _, _) in enumerate(platser):
        x, yy = V + (i % 2) * 196, y + i // 2 * 27
        s.skriv(x, yy, str(i + 1), 13, True)
        s.linje((x + 14, yy + 2), (x + 180, yy + 2), w=0.8, farg=GRA)
        s.ftext(x + 20, yy - 2, t, 8)

    # 4 Kolla
    def anga_bild(s):
        y = s.y + 26
        s.yta([(M - 60, y + 200), (M + 60, y + 200), (M + 70, y + 120), (M - 70, y + 120)], fyll=0.55, w=2)
        s.linje((M - 64, y + 184), (M - 96, y + 176), (M - 100, y + 140), (M - 68, y + 130), w=5)
        s.ruta(M - 60, y + 110, M + 60, y + 120, fyll=0.3, w=1.4, rund=3)
        s.cirkel(M, y + 104, 6, fyll=0.3, w=1.4)
        s.yta([(M + 68, y + 135), (M + 118, y + 108), (M + 124, y + 116), (M + 66, y + 160)], fyll=0.55, w=2)
        moln(s, M + 144, y + 62, 0.85)
        s.linje((M + 126, y + 104), (M + 136, y + 84), w=1.2, streck="[3 3] 0")
        s.skriv(M + 40, y + 60, "här syns inget:", 12, hoger=True)
        s.skriv(M + 40, y + 75, "ånga", 14, True, hoger=True)
        s.pil((M + 46, y + 68), (M + 124, y + 92), w=1.2)
        s.skriv(HO, y + 24, "små droppar", 13, True, hoger=True)

    def rok_bild(s):
        y = s.y + 20
        for x, t, u in ((V + 90, "Rök", "sot från något som brinner"), (HO - 90, "Moln", "vatten")):
            s.ruta(x - 82, y, x + 82, y + 190, w=1.4, rund=8)
            s.skriv(x, y + 158, t, 17, True, mitt=True)
            s.skriv(x, y + 177, u, 12, mitt=True)
        x = V + 90
        s.ruta(x - 14, y + 96, x + 14, y + 138, fyll=0.45, w=1.4)
        for a, c, r in ((4, 82, 11), (12, 62, 15), (24, 38, 19)):
            s.cirkel(x + a, y + c, r, fyll=0.45, w=1)
        moln(s, HO - 90, y + 66, 1.1)

    def droppar_bild(s):
        y = s.y + 110
        moln(s, V + 80, y, 1.35)
        cx, cy = HO - 96, y + 20
        s.linje((V + 100, y - 6), (cx - 60, cy - 70), w=1.0, farg=GRA)
        s.linje((V + 100, y + 6), (cx - 60, cy + 70), w=1.0, farg=GRA)
        s.cirkel(V + 100, y, 8, w=1.8)
        s.cirkel(cx, cy, 92, fyll=1.0, w=2.4)
        rng = np.random.default_rng(4)
        satt = []
        while len(satt) < 26:
            x, yy = rng.uniform(-78, 78, 2)
            if np.hypot(x, yy) < 78 and all(np.hypot(x - u, yy - v) > 20 for u, v in satt):
                satt.append((x, yy))
                s.cirkel(cx + x, cy + yy, 5.5, fyll=0.75, w=1.2)
        s.skriv(cx, cy + 112, "mycket förstorat", 12, farg=GRA, mitt=True)

    b.kolla("moln", 4, "Vad är ett moln gjort av?", [
        ("Vattenånga", False, "Ånga syns inte",
         "Vattenånga är en gas, och den är osynlig. Titta på en vattenkokare: närmast "
         "pipen syns inget. Det vita är något annat. Vad?", anga_bild),
        ("Små droppar eller iskristaller", True, "Ja, små droppar eller is!",
         "Dropparna är så små och lätta att luften håller dem uppe. Högt upp, där det är riktigt kallt, är "
         "de iskristaller.", droppar_bild),
        ("Rök", False, "Det liknar rök, men ...",
         "Rök kommer från något som brinner. Ur ett moln faller det regn. Vad måste molnet då vara gjort "
         "av?", rok_bild),
    ])  # fmt: skip

    # 5 Prova: ett försök på riktigt
    s = b.sida("glas", "prova", 5, "Gör själv: det kalla glaset",
               "1. Fyll ett torrt glas med kallt vatten och is.\n2. Ställ det på bordet i tio minuter.\n"
               "3. Titta på utsidan. Rita det du ser på det högra glaset.")  # fmt: skip
    y = s.y + 176
    for x, t in ((V + 92, "Nu"), (HO - 92, "Efter tio minuter")):
        glas(s, x, y, 1.45)
        s.skriv(x, y + 22, t, 14, True, mitt=True)
    t = np.linspace(0, 2 * np.pi, 14)
    for a, c in ((-39, 70), (-37, 50), (-34, 28), (-31, 10), (39, 64), (37, 44), (34, 22), (31, 6)):
        cx, cy = HO - 92 + a * 1.45, y - c * 1.45
        s.fstreck(*zip((cx + 4.5 * np.cos(t)).tolist(), (cy + 4.5 * np.sin(t)).tolist(), strict=True), w=2.2)
    s.skriv(V, y + 52, "Vad tror du har hänt?", 14, True)
    s.rader(V, y + 62, HO, NER - 8)
    s.ftext(V + 12, y + 87, "Glaset blev vått på utsidan. Ånga i luften kyldes av glaset och blev "
            "droppar.", 7.5, bryt=HO - V - 24)  # fmt: skip

    # 6 Kolla
    def med(text, **kw):
        def rita(s):
            y = s.y + 214
            glas(s, M, y, 1.9, droppar=True, **kw)
            s.text((V, y + 14, HO, y + 60), text, 15, True, mitt=True)
        return rita

    def ur_luften(s):
        y = s.y + 214
        glas(s, M, y, 1.9, droppar=True)
        for d in (-1, 1):
            for dy in (60, 110):
                s.pil((M + d * 168, y - dy), (M + d * 92, y - dy), w=2, spets=10)
            s.skriv(M + d * 140, y - 130, "ånga", 14, True, mitt=True)
        s.text((V, y + 14, HO, y + 60), "Precis så blir ångan ett moln.", 15, True, mitt=True)

    b.kolla("droppar", 6, "Var kom dropparna på utsidan ifrån?", [
        ("Genom glaset", False, "Prova med färg",
         "Tänk dig att du färgar vattnet mörkt med karamellfärg. Dropparna på utsidan blir ändå klara. Då "
         "kan de inte ha gått genom glaset.", med("Mörkt vatten, klara droppar.", morkt=True)),
        ("Över kanten", False, "Prova med lock",
         "Lägg ett lock på glaset. Dropparna kommer ändå. Då kan vattnet inte ha tagit vägen över kanten. "
         "Vad finns runt glaset?", med("Lock på, men lika vått.", lock=True)),
        ("Ur luften", True, "Ja, ur luften!",
         "Det finns alltid osynlig vattenånga i luften. När den möter det kalla glaset blir den till "
         "droppar. Det heter kondensation.", ur_luften),
    ])  # fmt: skip

    # 7 Berätta
    s = b.sida("beratta", "beratta", 7, "Jag är en droppe",
               "Du är en vattendroppe i havet. Rita din resa i fyra bilder och skriv en mening under varje.")
    y, bb, h = s.y + 4, (HO - V - 14) / 2, 112
    facit = ["Jag är i havet. Solen värmer mig.", "Jag blir ånga och stiger.",
             "Det är kallt. Jag blir en droppe i ett moln.", "Jag faller som regn och rinner till havet."]  # fmt: skip
    for i in range(4):
        x, yy = V + i % 2 * (bb + 14), y + i // 2 * (h + 72)
        s.ruta(x, yy, x + bb, yy + h, w=1.6, rund=6)
        s.cirkel(x + 15, yy + 15, 9.5, fyll=1.0, w=1.4)
        s.skriv(x + 15, yy + 19.5, str(i + 1), 12.5, True, mitt=True)
        for d in (26, 52):
            s.linje((x, yy + h + d), (x + bb, yy + h + d), w=0.8, farg=GRA)
        s.ftext(x + 4, yy + h + 20, facit[i], 7, bryt=bb - 8, rad=26)
    b.slut("Sätt ett kryss på varje rad. Tryck på siffran om du vill göra om en station.", [
        ("Jag kan berätta vart pölen tar vägen.", 1), ("Jag kan följa vattnet hela varvet.", 2),
        ("Jag kan orden, till exempel avdunstning.", 3), ("Jag vet vad ett moln är gjort av.", 4),
        ("Jag kan förklara det kalla glaset.", 6),
    ])  # fmt: skip
    return b.klar()
