"""Sverige: var bor folk och varför? SO, åk 4-6.

Kartan: rmink/workbook/data/sverige.json (Lantmäteriet, Natural Earth). Ytan räknas ur den.
Folkmängd per landsdel 2024-12-31, SCB: Götaland 5 057 402, Svealand 4 341 458, Norrland 1 188 357.
SCB, tätorter 2025: alla med över 100 000 invånare ligger i den södra halvan.
"""

import numpy as np

from figurer import LANDSDELAR, Karta, ord_, person, yta_km2
from sidor import GRA, HO, NER, V, Bok, bredd

M = (V + HO) / 2
FOLK = {"Norrland": 1188357, "Svealand": 4341458, "Götaland": 5057402}
TON = {"Norrland": 0.94, "Svealand": 0.80, "Götaland": 0.64}
STADER = ["Stockholm", "Göteborg", "Malmö", "Uppsala", "Umeå", "Luleå", "Kiruna", "Östersund"]


def tiondelar(varden):
    tot = sum(varden.values())
    ut = {k: round(10 * v / tot) for k, v in varden.items()}
    assert sum(ut.values()) == 10
    return ut


def _lapp(s, x, y, text, size, sida=1):
    """Ett namn på vit botten, så att kustlinjen inte går genom det."""
    b = bredd(text, size, True)
    x0 = x if sida > 0 else x - b
    s.ruta(x0 - 2, y - size * 0.82, x0 + b + 2, y + 3, fyll=1.0, w=0, rund=2)
    s.skriv(x0, y, text, size, True)


def prick(s, k, stad, sida=1, namn=True, size=12):
    x, y = k.stad(stad)
    s.cirkel(x, y, 4.5, fyll=0.0, w=0)
    if namn:
        _lapp(s, x + sida * 9, y + 4, stad, size, sida)


def bygg() -> Bok:
    tio, yta = tiondelar(FOLK), tiondelar({d: yta_km2(d) for d in LANDSDELAR})
    assert tio == {"Norrland": 1, "Svealand": 4, "Götaland": 5}
    assert yta == {"Norrland": 6, "Svealand": 2, "Götaland": 2}
    b = Bok("Sverige", "Var bor folk och varför?", "SO · ÅK 4-6",
            "Människor bor inte jämnt utspridda i Sverige. Var bor alla, och varför just där?", [
        ("undra", "Var bor alla?"), ("se", "Kartan växer fram"), ("prova", "Fyll i kartan"),
        ("kolla", "Vilken del är störst?"), ("se", "Varför just där?"),
        ("kolla", "Varför ligger Kiruna där?"), ("prova", "Grunda en egen stad"),
        ("beratta", "Förklara för en kompis"),
    ])  # fmt: skip
    k = Karta(V, 128, HO, NER - 4)  # samma plats på alla kartsidor

    # tio platser för tio personer, inne i sin landsdel
    platser = [k.stad(n) for n in ("Malmö", "Göteborg", "Växjö", "Jönköping", "Linköping")]
    platser += [k.stad(n) for n in ("Stockholm", "Västerås", "Karlstad", "Falun")] + [k.stad("Sundsvall")]

    # 1 Undra
    s = b.sida("undra", "undra", 1, "Var bor alla?",
               "Tänk att hela Sverige är tio personer. Rita tio prickar på kartan där du tror att de bor.")
    k.rita(s, sjoar=False)
    for x, y in platser:
        t = np.linspace(0, 2 * np.pi, 14)
        for r in (4.5, 2.5):
            s.fstreck(*zip((x + r * np.cos(t)).tolist(), (y + r * np.sin(t)).tolist(), strict=True), w=3)
    s.ftext(V, 330, "Ungefär så här:", 7.5)
    for i, d in enumerate(LANDSDELAR):
        s.ftext(V, 352 + 20 * i, f"{d} {tio[d]}", 7.5)

    # 2 Se
    def se(s, i):
        if i == 0:
            k.rita(s, sjoar=False)
        elif i == 1:
            k.rita(s, sjoar="morka")
            for namn, dx, dy in (("Vänern", -58, 14), ("Vättern", 62, 22), ("Mälaren", 84, -14)):
                x, y = k.vy.page(k.m.lakes[namn]).mean(0)
                s.linje((x, y), (x + dx * 0.72, y + dy * 0.8), w=1.0)
                _lapp(s, x + dx * 0.76, y + dy * 0.8 + 4, namn, 13, dx)
        else:
            k.rita(s, TON if i < 4 else {}, granser=True)
            if i == 2:
                for d in LANDSDELAR:
                    ord_(s, *k.mitt(d), d, 14)
            if i == 3:
                vanster = ("Göteborg", "Malmö", "Kiruna", "Östersund")
                for namn in STADER:
                    prick(s, k, namn, -1 if namn in vanster else 1)
            if i == 4:
                for x, y in platser:
                    person(s, x, y + 14, 32)
                for d, y in (("Norrland", 230), ("Svealand", 388), ("Götaland", 460)):
                    s.skriv(V, y, str(tio[d]), 30, True)
                    s.skriv(V, y + 16, d, 13)

    b.serie("karta", 2, [
        ("Det här är Sverige", "Landet är långt och smalt. Kartan ligger kvar när du bläddrar."),
        ("Här är de stora sjöarna", "Tre av de största ligger ganska nära varandra, i södra halvan."),
        ("Tre landsdelar", "Norrland är mer än halva Sverige. Svealand och Götaland är ungefär lika stora."),
        ("Städerna", "Alla städer med fler än 100 000 invånare ligger i södra halvan av landet."),
        ("Om Sverige var tio personer", "Då skulle fem bo i Götaland, fyra i Svealand och en i Norrland."),
    ], se)  # fmt: skip

    # 3 Prova
    s = b.sida("fyll", "prova", 3, "Fyll i kartan", "Skriv namnet på varje landsdel. Sätt sedan en prick för "
               "varje stad och skriv dess första bokstav.")  # fmt: skip
    k.rita(s, granser=True)
    lista = ["Stockholm", "Göteborg", "Malmö", "Umeå", "Kiruna"]
    s.skriv(V, 166, "Landsdelar", 13, True)
    for i, d in enumerate(LANDSDELAR):
        s.skriv(V, 186 + 18 * i, d, 13)
    s.skriv(V, 256, "Städer", 13, True)
    for i, n in enumerate(lista):
        s.skriv(V, 276 + 18 * i, n, 13)
    for d in LANDSDELAR:
        s.ftext(k.mitt(d)[0], k.mitt(d)[1], d, 7.5, mitt=True)
    for n in lista:
        x, y = k.stad(n)
        t = np.linspace(0, 2 * np.pi, 14)
        s.fstreck(*zip((x + 3 * np.cos(t)).tolist(), (y + 3 * np.sin(t)).tolist(), strict=True), w=4)
        s.ftext(x + (8 if n in ("Stockholm", "Umeå", "Kiruna") else -14), y + 4, n[0], 8.5)

    # 4 Kolla
    def rutor(text, folk=False):
        def rita(s):
            y = s.y + 14
            for d in LANDSDELAR:
                s.skriv(V, y + 22, d, 14, True)
                for i in range(yta[d]):
                    s.ruta(V + 82 + i * 38, y, V + 114 + i * 38, y + 32, fyll=TON[d] - 0.1, w=1.4)
                if folk:
                    for i in range(tio[d]):
                        person(s, V + 98 + i * 38, y + 72, 34)
                y += 88 if folk else 54
            s.text((V, y + 4, HO, y + 60), text, 15, True, mitt=True)
        return rita

    b.kolla("storst", 4, "Vilken landsdel är störst till ytan?", [
        ("Götaland", False, "Flest bor där, men ...",
         "I Götaland bor flest människor. Men frågan handlar om ytan. Rutorna visar hur stor plats varje "
         "landsdel tar.", rutor("Rutor är yta, figurer är människor.", True)),
        ("Svealand", False, "Huvudstaden ligger där",
         "Stockholm är Sveriges största stad. Men en stor stad gör inte landsdelen stor. Jämför "
         "rutorna.", rutor("En ruta är en tiondel av Sverige.")),
        ("Norrland", True, "Ja, Norrland är störst!",
         "Norrland är ungefär sex tiondelar av Sveriges yta. Ändå bor bara ungefär en av tio där.",
         rutor("Mycket plats, få människor.", True)),
    ], text="Tänk på kartan. Tryck på ditt svar.")  # fmt: skip

    # 5 Se: ett skäl per bild, på samma karta
    kx = Karta(V + 150, 128, HO, NER - 4)
    skal = [("Åker", "platt mark"), ("Hav", "hamnar"), ("Älv", "vatten och kraft"), ("Malm", "gruvor")]

    def ikon(s, j, x, y):
        s.ruta(x, y, x + 58, y + 58, fyll=1.0, w=1.6, rund=8)
        if j == 0:
            for i in range(4):
                s.linje((x + 8 + 14 * i, y + 50), (x + 18 + 7 * i, y + 26), w=2)
            s.linje((x + 6, y + 26), (x + 52, y + 26), w=1.4)
            s.cirkel(x + 42, y + 15, 6, w=1.6)
        elif j == 1:
            s.yta([(x + 10, y + 34), (x + 48, y + 34), (x + 41, y + 45), (x + 17, y + 45)], fyll=0.4)
            s.ruta(x + 22, y + 24, x + 36, y + 34, fyll=0.8)
            s.linje((x + 29, y + 24), (x + 29, y + 12), w=1.8)
            s.linje((x + 6, y + 50), (x + 16, y + 47), (x + 26, y + 50), (x + 36, y + 47), (x + 50, y + 50), w=1.6)
        elif j == 2:
            t = np.linspace(0, 1, 20)
            for d in (0, 13):
                s.linje(*zip((x + 18 + d + 7 * np.sin(6 * t) + 6 * t).tolist(), (y + 8 + 42 * t).tolist(), strict=True), w=2)
        else:
            s.yta([(x + 6, y + 48), (x + 28, y + 12), (x + 52, y + 48)], fyll=0.8)
            s.ruta(x + 22, y + 32, x + 36, y + 48, fyll=0.0, w=0)

    def varfor(s, i):
        fyll = {}
        kx.rita(s, fyll)
        for j in range(i + 1):
            y = 150 + 88 * j
            ikon(s, j, V, y)
            s.skriv(V + 68, y + 27, skal[j][0], 16, True)
            s.skriv(V + 68, y + 43, skal[j][1], 12)
        if i == 0:
            for n in ("Malmö", "Linköping"):
                x, y = kx.stad(n)
                s.cirkel(x + (4 if n == "Malmö" else -4), y, 13, w=2.4)
        visa = [(), ("Göteborg", "Malmö", "Stockholm"), ("Umeå", "Luleå"), ("Kiruna",)][i]
        for n in visa:
            prick(s, kx, n, -1 if n in ("Göteborg", "Malmö", "Kiruna") else 1, size=12)

    b.serie("varfor", 5, [
        ("Där maten växer", "I söder är vintern kortare och det finns stora slätter. Där kunde många bönder "
         "få mat."),
        ("Där båtarna lägger till", "Förr var båten snabbast. Städer växte vid bra hamnar, där varor kom och "
         "for."),
        ("Där älven möter havet", "Umeå och Luleå ligger vid stora älvar. På älvarna flottades timmer ner "
         "till kusten."),
        ("Där det finns malm", "Kiruna byggdes vid ett berg med järnmalm. Där fanns arbete, fast det är långt "
         "norrut."),
    ], varfor)  # fmt: skip

    # 6 Kolla
    def kiruna(text, kust=False, norr=False):
        kk = Karta(V + 60, 170, HO - 60, NER - 62)

        def rita(s):
            kk.rita(s, granser=False)
            prick(s, kk, "Kiruna", -1)
            if kust:
                prick(s, kk, "Luleå", 1)
                x, y = kk.stad("Kiruna")
                u, v = kk.stad("Luleå")
                s.pil((x + 3, y + 7), (u - 3, v - 8), w=1.8)
                s.text((HO - 100, 205, HO, 250), "långt till\nkusten", 13)
            if norr:
                prick(s, kk, "Malmö", -1)
                s.text((HO - 100, 205, HO, 250), "kort\nsommar", 13)
                s.text((HO - 100, 430, HO, 470), "lång\nsommar", 13)
            s.text((V, 250, V + 108, 330), text, 14, True)
        return rita

    def malm(s):
        ikon(s, 3, V, 210)
        kk = Karta(V + 110, 170, HO, NER - 4)
        kk.rita(s)
        prick(s, kk, "Kiruna", -1)
        s.text((V, 280, V + 120, 330), "Arbete drar\ntill sig folk.", 15, True)

    b.kolla("kiruna", 6, "Varför ligger Kiruna så långt norrut?", [
        ("Där finns en bra hamn", False, "Titta efter havet",
         "Kiruna ligger långt in i landet. Dit kan inga havsbåtar komma. Det måste finnas ett annat skäl.",
         kiruna("Var är\nhavet?", kust=True)),
        ("Där finns bra åkermark", False, "Titta hur långt norrut",
         "Så långt norrut är sommaren kort. Där är det svårt att odla mycket mat. Vad kan man hitta i ett "
         "berg?", kiruna("Var växer\ndet bäst?", norr=True)),
        ("Där finns järnmalm", True, "Ja, för järnmalmens skull!",
         "Malmen fanns i berget, så staden fick komma till malmen. Folk flyttade dit för att arbeta.", malm),
    ])  # fmt: skip

    # 7 Prova: en påhittad ö
    s = b.sida("stad", "prova", 7, "Grunda en egen stad", "Här är en påhittad ö. Rita din stad där du tycker att "
               "den passar bäst. Skriv två skäl.")  # fmt: skip
    ox, oy = M, 262.0
    t = np.linspace(0, 2 * np.pi, 120)
    r = 1 + 0.07 * np.sin(3 * t + 1) + 0.05 * np.sin(7 * t) + 0.03 * np.cos(11 * t)
    s.ruta(V, 144, HO, 386, fyll=0.86, w=1.6)
    s.yta(list(zip((ox + 160 * r * np.cos(t)).tolist(), (oy + 98 * r * np.sin(t)).tolist(), strict=True)), fyll=1.0, w=2.2)
    for x, y, h in ((-108, -22, 44), (-82, -30, 58), (-58, -18, 40)):
        s.yta([(ox + x - 22, oy + y + 12), (ox + x, oy + y + 12 - h), (ox + x + 22, oy + y + 12)], fyll=0.72, w=1.4)
    for x, y in ((-30, -52), (-14, -62), (4, -54), (20, -66), (36, -54), (-6, -40), (18, -44)):
        s.yta([(ox + x - 7, oy + y + 8), (ox + x, oy + y - 12), (ox + x + 7, oy + y + 8)], fyll=0.5, w=0.8)
    alv = [(-74, -4), (-44, 10), (-10, 6), (24, 24), (62, 22), (104, 40), (138, 42), (166, 46)]
    s.linje(*[(ox + x, oy + y) for x, y in alv], w=7)
    s.linje(*[(ox + x, oy + y) for x, y in [*alv, (172, 47)]], w=4.4, farg=0.86)
    for i in range(6):
        s.linje((ox - 34 + 15 * i, oy + 72), (ox - 26 + 15 * i, oy + 42), w=1.6)
    for ord__, x, y in (("berg med malm", -88, 26), ("skog", 58, -60), ("åkermark", -72, 62), ("älv", 44, 14), ("hav", 158, -98)):
        s.skriv(ox + x, oy + y, ord__, 12, True, mitt=True)
    s.rader(V, 398, HO, NER - 8)
    u = np.linspace(0, 2 * np.pi, 20)
    s.fstreck(*zip((ox + 132 + 17 * np.cos(u)).tolist(), (oy + 40 + 17 * np.sin(u)).tolist(), strict=True), w=3)
    s.ftext(V + 12, 423, "Till exempel vid älvens mynning. Där finns hamn och färskt vatten, och det är nära "
            "till åkrarna. Andra platser kan vara lika bra.", 7.5, bryt=HO - V - 24)  # fmt: skip

    # 8 Berätta
    s = b.sida("beratta", "beratta", 8, "Förklara för en kompis",
               "Din kompis undrar: \"Norrland är störst. Varför bor inte flest människor där?\"\nRita och skriv.")
    y = s.y + 8
    s.ruta(V, y, HO, y + 150, w=1.4, farg=GRA, rund=5)
    s.skriv(V + 8, y + 18, "Rita här", 12, farg=GRA)
    s.rader(V, y + 164, HO, NER - 8)
    s.ftext(V + 12, y + 189, "I söder finns mer åkermark, kortare vinter och många hamnar. Därför växte städerna "
            "där. I norr bor folk mest vid kusten och där det finns arbete.", 7.5, bryt=HO - V - 24)  # fmt: skip
    b.slut("Sätt ett kryss på varje rad. Tryck på siffran om du vill göra om en station.", [
        ("Jag kan visa var de flesta bor.", 2), ("Jag kan de tre landsdelarna.", 3),
        ("Jag kan skilja på yta och folkmängd.", 4), ("Jag kan ge tre skäl till att en stad växer.", 5),
        ("Jag kan välja en bra plats för en stad.", 7),
    ])  # fmt: skip
    return b.klar()
