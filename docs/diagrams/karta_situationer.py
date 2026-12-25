# ruff: noqa: E501  (diagram texts read best on one line)
"""One slide of `rmink karta` in use: six people, each in a situation of their own.

    python docs/diagrams/karta_situationer.py            # writes karta/rmink-karta-situationer.drawio
    python docs/diagrams/karta_situationer.py --export   # and an .svg and a .png next to it (needs draw.io)
    python docs/diagrams/karta_situationer.py --kartor   # cut the map pieces anew out of output/*.rmdoc

The map pieces in karta/underlag/ are cut out of the example maps of Kungsholmen. The people
are made up.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build import export  # noqa: E402
from drawio import Diagram, esc  # noqa: E402
from karta import INK, _t  # noqa: E402

PIECES = HERE / "karta" / "underlag"
SIDE = 172  # a map piece and an answer page are this high on the slide
# key: the map it is cut from, how far in (0 the whole map, 1 a part, 2 a close-up), a spot on it
MAP = Path("~/ClaudeProjects/trygghetspunkt/mobile/assets/kungsholmen.pmtiles").expanduser()
# a piece with its spot in the middle: the middle part of a small map made round the spot
MIDDLE = {"forvaltning": HERE.parents[1] / "exempel" / "karta" / "forvaltning"}
CUTS = {
    "trygghet": ("Trygghet Kungsholmen", 2, 59.3345, 18.0300),
    "forvaltning": ("Förvaltning Kungsholmen", 1, 59.3329, 18.0369),
    "evenemang": ("Lopp Kungsholmen", 0, 59.3330, 18.0250),
    "laget": ("Läget Kungsholmen", 2, 59.3335, 18.0290),
    "hemtjanst": ("Hemtjänst Kungsholmen", 1, 59.3345, 18.0250),
}


def cut() -> None:
    """Cut each map piece out of its example map in output/, as a grey picture."""
    import pymupdf

    sys.path.insert(0, str(HERE.parents[1] / "src"))
    import os
    import tempfile

    from rmink.karta import workflow
    from rmink.karta.tiles import world

    PIECES.mkdir(parents=True, exist_ok=True)
    for key, (name, level, lat, lon) in CUTS.items():
        made = HERE.parents[1] / "output" / f"{name}.rmdoc"
        if key in MIDDLE:  # the places lie where four pages meet: a map of its own, not kept
            tmp = Path(tempfile.mkdtemp())
            workflow.config_dir = lambda tmp=tmp: tmp
            os.environ["RMINK_EGNA_PLATSER"] = str(MIDDLE[key])
            theme = next(MIDDLE[key].glob("*.toml"))
            made = workflow.new(
                name, MAP, tmp / "karta.rmdoc", centre=(lon, lat), radius_km=0.95, theme=str(theme)
            )
        z = zipfile.ZipFile(made)
        doc = pymupdf.open(stream=z.read(next(n for n in z.namelist() if n.endswith(".pdf"))))
        pages = json.loads(doc.embfile_get("rmink.karta.json"))["pages"]
        wx, wy = world(lon, lat)
        n, page = next(
            (int(n), p)
            for n, p in pages.items()
            if (p["key"].count("/") if p["key"] != "karta" else 0) == level
            and p["area"][0] <= wx <= p["area"][2]
            and p["area"][1] <= wy <= p["area"][3]
        )
        box = pymupdf.Rect(page["box"])
        k = 420 / box.width
        doc[n].get_pixmap(matrix=pymupdf.Matrix(k, k), clip=box, colorspace=pymupdf.csGRAY).save(
            PIECES / f"{key}.png"
        )
        print(key, page["title"])


# --- what a pen draws, in a square of 100 -----------------------------------------------


def pen(d: str, width: float = 1.9) -> str:
    return f'<path d="{d}" stroke="{INK}" stroke-width="{width}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'


def cross(x, y, s=3.2) -> str:
    return pen(f"M{x - s} {y - s} L{x + s} {y + s} M{x + s} {y - s} L{x - s} {y + s}")


def square(x, y, s=3.2) -> str:
    return pen(f"M{x - s} {y - s} h{2 * s} v{2 * s} h{-2 * s} Z")


def note(x, y, text, size=6.5) -> str:
    """Handwriting beside a mark, on white so that it reads on the map."""
    wide = len(text) * size * 0.62 + 2
    return (
        f'<rect x="{x - 1}" y="{y - size + 0.5}" width="{wide}" height="{size + 1.5}" fill="#ffffff" opacity="0.85"/>'
        + _t(x, y, text, size)
    )


def piece(key: str, ink: str) -> str:
    data = base64.b64encode((PIECES / f"{key}.png").read_bytes()).decode()
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="100" height="100" viewBox="0 0 100 100">'
        f'<image width="100" height="100" href="data:image/png;base64,{data}" xlink:href="data:image/png;base64,{data}"/>'
        f'{ink}<rect x="0.4" y="0.4" width="99.2" height="99.2" fill="none" stroke="#222222" stroke-width="0.8"/></svg>'
    )


INKS = {
    "trygghet": cross(27, 78)
    + note(32, 80, "!!")
    + cross(62, 62)
    + note(67, 64, "!")
    + square(47, 40)
    + note(52, 42, "E1 !!"),  # fmt: skip
    "forvaltning": cross(30, 62)
    + note(35, 64, "B1 !!!")
    + cross(58, 44)
    + note(63, 46, "K1")
    + square(74, 70)
    + note(79, 72, "S1 !!"),  # fmt: skip
    "evenemang": cross(20, 52)
    + note(25, 54, "V1")
    + cross(62, 47)
    + note(67, 49, "F1")
    + square(84, 64)
    + note(55, 66.3, "S1 !!!"),  # fmt: skip
    "laget": cross(40, 56, 3.8) + square(72, 30, 3.4),
    "hemtjanst": square(54, 36)
    + "".join(cross(x, y) for x, y in ((62, 52), (76, 62), (86, 42), (70, 24), (44, 20))),
}

# --- the page that comes back, in a box of 80 by 100 --------------------------------------


def answer(title: str, rows: list[tuple[str, str]], foot: str = "", picture: str = "") -> str:
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="80" height="100" viewBox="0 0 80 100">'
        '<rect width="80" height="100" fill="#ffffff"/>'
        '<rect x="74" y="8" width="6" height="12" fill="#222222"/><rect x="74" y="22" width="6" height="12" fill="#ffffff" stroke="#222222" stroke-width="0.5"/>',
        _t(5, 10, title, 5.6),
        '<path d="M5 13 H70" stroke="#222222" stroke-width="0.5"/>',
    ]
    y = 14
    if picture:
        out.append(f'<g transform="translate(5 16)">{picture}</g>')
        y = 48
    for left, right in rows:
        y += 8.4
        out.append(_t(5, y, left, 4.6, weight="bold" if not right else "normal"))
        out.append(_t(70, y, right, 4.6, weight="normal", anchor="end"))
        out.append(f'<path d="M5 {y + 2.4} H70" stroke="#cccccc" stroke-width="0.3"/>')
    if foot:
        out.append(_t(5, 95, foot, 4.2, weight="normal", fill="#555555"))
    out.append(
        '<rect x="0.4" y="0.4" width="79.2" height="99.2" fill="none" stroke="#222222" stroke-width="0.8"/></svg>'
    )
    return "".join(out)


def small(body: str) -> str:
    """A small map in an answer page: 65 by 30."""
    return (
        '<rect width="65" height="30" fill="#f1f1f1"/>'
        '<g stroke="#bdbdbd" stroke-width="1" fill="none"><path d="M0 9 L65 6"/><path d="M0 21 L65 18"/><path d="M14 0 L16 30"/><path d="M34 0 L36 30"/><path d="M52 0 L54 30"/></g>'
        f"{body}"
    )


def dot(x, y, n) -> str:
    return f'<circle cx="{x}" cy="{y}" r="3" fill="{INK}"/>' + _t(
        x, y + 1.5, n, 4, fill="#ffffff", anchor="middle"
    )


ANSWERS = {
    "trygghet": answer(
        "Svar: Trygghet 01",
        [
            ("1  Otryggt  !!", "S:t Göransparken"),
            ("2  Behov  E1  !!", "Industrigatan"),
            ("3  Otryggt  !", "Alströmergatan"),
        ],
        "Mest brådskande först",
        small(dot(18, 23, 1) + dot(30, 8, 2) + dot(40, 16, 3)),
    ),
    "forvaltning": answer(
        "Svar: Förvaltning 01",
        [
            ("1  Fel  B1", "I dag"),
            ("2  Åtgärd  S1", "Den här veckan"),
            ("3  Fel  K1", "När det passar"),
        ],
        "Varje rad med adress",
        small(dot(20, 19, 1) + dot(48, 22, 2) + dot(37, 13, 3)),
    ),
    "evenemang": answer(
        "Svar: Lopp 01",
        [
            ("1  Behov  S1 Sjukvård  !!!", ""),
            ("närmaste sjukvård", "meter, min"),
            ("2  Post  V1 Vätska", ""),
            ("3  Post  F1 Funktionär", ""),
        ],
        "Banan 10,1 km",
        small(
            '<path d="M6 20 L16 8 L40 6 L58 12 L56 24 L30 26 Z" stroke="#111111" stroke-width="1.1" fill="none" stroke-dasharray="3 1.5"/>'
            + dot(54, 20, 1)
            + dot(12, 16, 2)
            + dot(38, 14, 3)
        ),
    ),
    "laget": answer(
        "Nära: Objekt 1",
        [
            ("Skola", "335 m   4 min"),
            ("Förskola", "225 m   3 min"),
            ("Station", "380 m   5 min"),
            ("Mat", "70 m   1 min"),
            ("Apotek", "160 m   2 min"),
            ("Bibliotek", "130 m   2 min"),
        ],
        "",
        "",
    ),
    "hemtjanst": answer(
        "Dagens rutt",
        [
            ("Start till 1", "meter, min"),
            ("1 till 2", "meter, min"),
            ("2 till 3 ... 4 till 5", "meter, min"),
            ("Summa", "3,4 km   42 min"),
        ],
        "Stannar på datorn",
        small(
            '<path d="M30 10 L36 17 L46 22 L54 12 L42 5 L24 4" stroke="#111111" stroke-width="1.1" fill="none"/><rect x="27.5" y="7.5" width="5" height="5" fill="#ffffff" stroke="#111111" stroke-width="1"/>'
            + "".join(
                dot(x, y, n)
                for n, (x, y) in enumerate(((36, 17), (46, 22), (54, 12), (42, 5), (24, 4)), 1)
            )
        ),
    ),
}

# --- the people -------------------------------------------------------------------------


def person(extra: str = "") -> str:
    """Someone with a tablet in their hands."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="60" height="80" viewBox="0 0 60 80">'
        f'<circle cx="30" cy="16" r="10" fill="#ffffff" stroke="{INK}" stroke-width="2.2"/>'
        f'<path d="M10 76 V50 Q10 32 30 32 Q50 32 50 50 V76" fill="#ffffff" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'
        f'<rect x="19" y="46" width="22" height="28" rx="2" fill="#e9e9e9" stroke="{INK}" stroke-width="1.8"/>'
        f'<path d="M23 54 l5 5 m0 -5 l-5 5 M31 64 h6" stroke="{INK}" stroke-width="1.4" stroke-linecap="round"/>'
        f"{extra}</svg>"
    )


VEST = f'<path d="M19 34 L24 46 M41 34 L36 46" stroke="{INK}" stroke-width="2"/>'
CAP = f'<path d="M19 12 Q30 0 41 12 Z" fill="{INK}"/><path d="M40 12 h8" stroke="{INK}" stroke-width="2.2" stroke-linecap="round"/>'
PEOPLE = {
    "trygghet": person(VEST),
    "forvaltning": person(f'<path d="M20 9 H40 V6 Q30 -2 20 6 Z" fill="{INK}"/>'),
    "evenemang": person(CAP),
    "laget": person(f'<path d="M30 32 L27 40 L30 52 L33 40 Z" fill="{INK}"/>'),
    "hemtjanst": person(f'<path d="M26 38 h8 M30 34 v8" stroke="{INK}" stroke-width="2.2"/>'),
}

# key, who, where and when, the situation, what is drawn, what comes back, what happens then
ROWS = [
    (
        "trygghet",
        "Samira, trygghetssamordnare i kommunen",
        "Trygghetsvandring kring Sankt Göransparken, en kväll i november",
        [
            "Går med boende, polis och fastighetsägare.",
            "Förr: anteckningar på papper som skrevs rent dagen efter.",
        ],
        [
            "Kryss där det känns otryggt, med ! eller !! för hur viktigt.",
            "Ruta där något behövs, med koden E1 för el och belysning.",
            "Går närmare på närbilden för rätt gathörn.",
        ],
        [
            "Kartan med numrerade punkter, det viktigaste först.",
            "Adressen till varje punkt.",
            "Vägen till närmaste skyddsrum från varje kryss.",
        ],
        [
            "Ärendet är protokollet från vandringen.",
            "Punkterna går som JSON till kommunens ärendesystem.",
        ],
    ),
    (
        "forvaltning",
        "Jonas, fastighetsskötare i en bostadsrättsförening",
        "Rondering vid Kronobergsparken, måndag morgon efter snöfall",
        [
            "Går runt husen, soprummen och undercentralen.",
            "Föreningens egna platser ligger på kartan ur ett Excel-ark.",
        ],
        [
            "Kryss vid trasig lampa: B1 och !!! för i dag.",
            "Kryss vid klotter: K1.",
            "Ruta där det ska sandas: S1 och !!.",
        ],
        [
            "En lista med fel och åtgärder, sorterad efter hur bråttom.",
            "Adressen och närmaste egna plats, till exempel Hus C.",
            "Varje punkt på kartan med nummer.",
        ],
        ["Listan blir veckans arbetsorder.", "Styrelsen får samma sida som underlag."],
    ),
    (
        "evenemang",
        "Karin, banchef för ett motionslopp",
        "Planeringsmöte veckan före loppet runt Kungsholmen",
        [
            "Banan ligger streckad på alla sidor, ur en GPX-fil.",
            "Start och mål, vätska och sjukvård ur arket: SM, V, S.",
        ],
        [
            "Kryss där en ny vätskestation ska stå: V1.",
            "Kryss för funktionär i en korsning: F1.",
            "Ruta där sjukvård saknas: S1 och !!!.",
        ],
        [
            "Posterna numrerade på kartan, med adress.",
            "Avståndet från varje post till närmaste sjukvård.",
            "Ett streck längs gatorna ger en ny sträcknings längd.",
        ],
        [
            "Postlistan delas ut till funktionärerna.",
            "Nästa möte börjar med en ny tom karta: mastern ändras aldrig.",
        ],
    ),
    (
        "laget",
        "Elin, mäklare",
        "Intag av en trea vid Fridhemsplan, på plats hos säljaren",
        [
            "Vill visa läget utan att leta i flera kartor.",
            "Temat laget lägger ut skola, förskola, station, mat, apotek och bibliotek.",
        ],
        ["Ett kryss på bostaden.", "En ruta på en annan bostad att jämföra med."],
        [
            "En sida per bostad: gångavstånd och gångtid till närmaste av varje slag.",
            "Vägen till det första utritad.",
            "Siffrorna här är ur en provkörning på kartan.",
        ],
        [
            "Sidan blir en bilaga till prospektet.",
            "Uppgifterna kontrolleras först: OpenStreetMap har luckor.",
        ],
    ),
    (
        "hemtjanst",
        "Ali, undersköterska i hemtjänsten",
        "Morgonmöte i lokalen i Stadshagen, fem besök före lunch",
        [
            "Besöken ändras från dag till dag.",
            "Adresserna är känsliga: temat är privat, inget går till Claude.",
        ],
        [
            "En ruta där dagen börjar.",
            "Ett kryss per besök.",
            "Koder vid behov: D1 dubbelbemanning, N1 nyckel.",
        ],
        [
            "Besöken i föreslagen ordning, kortaste vägen till fots.",
            "Meter och minuter per sträcka, och summan.",
            "Skriver hen egna siffror vid kryssen jämförs den ordningen.",
        ],
        [
            "Rutten följer med på plattan under passet.",
            "Kartan skickas över kabeln, aldrig genom molnet.",
        ],
    ),
]


# --- an exercise of a home guard unit: the sixth row ---------------------------------------

CUTS["hemvarn"] = ("Övning Kungsholmen", 0, 59.3330, 18.0250)
INKS["hemvarn"] = (
    cross(30, 32) + note(35, 34, "1. grp") + cross(66, 50) + note(71, 52, "2. grp")
    + square(22, 62) + note(27, 64, "D1 !!") + square(52, 74) + note(57, 76, "M1 !")
    + pen("M34 36 L60 49 M55 44 L60 49 L53 50")
)  # fmt: skip
ANSWERS["hemvarn"] = answer(
    "Svar: Övning 01",
    [
        ("1  Behov  D1  !!", "Före nästa skede"),
        ("närmaste drivmedel", "meter, min"),
        ("2  Behov  M1  !", "Vid tillfälle"),
        ("3  Enhet  1. grp", ""),
        ("4  Enhet  2. grp", ""),
        ("5  Förflyttning", "meter, min"),
    ],
    "Stannar på datorn",
)
PEOPLE["hemvarn"] = person(
    f'<path d="M18 12 Q30 -2 42 12 Z" fill="{INK}"/><path d="M16 12 h28" stroke="{INK}" stroke-width="2.2" stroke-linecap="round"/>'
)
ROWS.append(
    (
        "hemvarn",
        "Maria, kompanichef i hemvärnet",
        "Ordergivning i staben före en utbildningsdag, en påhittad övning",
        [
            "Stab, samband, förläggning, kök, drivmedel, fordon och förråd ligger på kartan ur arket.",
            "Bara öppna uppgifter: en platta är inget godkänt system.",
        ],
        [
            "Kryss där varje grupp står, med gruppens namn.",
            "Ruta där något saknas: D1 drivmedel, M1 mat, med ! till !!!.",
            "Pil för en förflyttning, streck för en marschväg.",
        ],
        [
            "Lägesbilden: enheter och behov numrerade, det mest brådskande först.",
            "Närmaste plats av varje slag ur arket, och vägen dit.",
            "Förflyttningens längd och gångtid.",
        ],
        [
            "Kvartermästaren får behoven som lista.",
            "Nästa skede börjar på en tom karta: varje ärende är läget vid en tidpunkt.",
            "Temat är privat: över kabeln, inget till Claude.",
        ],
    )
)


def lines(title: str, rows: list[str], sub: str = "") -> str:
    out = [f"<b>{esc(title)}</b>"] if title else []
    if sub:
        out.append(f'<font color="#555555">{esc(sub)}</font>')
    out += [f"• {esc(r)}" for r in rows]
    return "<br>".join(out)


def diagram() -> Diagram:
    d = Diagram(
        "rmink-karta-situationer",
        "rmink karta i bruk: sex personer, sex situationer",
        "Samma karta över Kungsholmen och samma penna. Temat och arket gör den till ett verktyg för just den dagen.",
        title_size=28,
    )
    X = [
        40,
        400,
        610,
        910,
        1090,
        1440,
    ]  # who, the map, what is drawn, the answer, what it says, then
    WIDE = [340, SIDE, 280, 152, 330, 400]
    heads = ["Vem och var", "På plattan", "Ritar med pennan", "Svaret", "Får tillbaka", "Sedan"]
    y = 100
    for x, w, text in zip(X, WIDE, heads, strict=True):
        d.raw(
            x,
            y,
            w,
            26,
            f"<b>{esc(text)}</b>",
            "rounded=1;arcSize=20;html=1;fillColor=#111111;strokeColor=#111111;fontColor=#ffffff;fontFamily=Helvetica;fontSize=13;",
        )
    y += 40
    H, G = SIDE + 20, 14
    for key, who, where, situation, draws, gets, then in ROWS:
        d.raw(
            30,
            y,
            X[-1] + WIDE[-1] - 20,
            H,
            "",
            "rounded=1;arcSize=3;html=1;fillColor=#f7f7f5;strokeColor=#bbbbbb;",
            hint=f"rad_{key}",
        )
        d.image(X[0] + 8, y + 16, 60, 80, PEOPLE[key], hint=f"person_{key}")
        d.text(X[0] + 80, y + 10, WIDE[0] - 84, H - 16, lines(who, situation, where), size=13)
        d.image(X[1], y + 10, SIDE, SIDE, piece(key, INKS[key]), hint=f"karta_{key}")
        d.text(X[2], y + 10, WIDE[2], H - 16, lines("", draws), size=13)
        d.raw(
            X[3] - 26,
            y + H / 2 - 9,
            20,
            18,
            "",
            "shape=singleArrow;arrowWidth=0.5;arrowSize=0.5;html=1;fillColor=#111111;strokeColor=#111111;",
            hint="pil",
        )
        d.image(X[3], y + 10, SIDE * 0.8, SIDE, ANSWERS[key], hint=f"svar_{key}")
        d.text(X[4], y + 10, WIDE[4], H - 16, lines("", gets), size=13)
        d.raw(
            X[5],
            y + 10,
            WIDE[5] - 20,
            H - 20,
            lines("", then),
            "rounded=1;arcSize=5;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;fontFamily=Helvetica;fontSize=13;align=left;verticalAlign=top;spacing=8;",
            hint=f"sedan_{key}",
        )
        y += H + G
    d.text(
        40, y + 2, 1780, 40,
        "Personerna är påhittade. Kartbitarna är utskurna ur exempelkartorna i exempel/karta, med pennstrecken inritade i bilden. "
        "Siffrorna för läget, rutten och banan är uträknade av rmink på de kartorna; där det står ”meter, min” skriver rmink ut värdena. "
        "Kartdata © OpenStreetMap-bidragsgivare.",
        size=11, color="#555555",
    )  # fmt: skip
    return d


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--export", action="store_true", help="also export .svg and .png with draw.io")
    ap.add_argument("--kartor", action="store_true", help="cut the map pieces anew out of output/")
    args = ap.parse_args()
    if args.kartor:
        cut()
    out = HERE / "karta"
    d = diagram()
    path = out / f"{d.name}.drawio"
    path.write_text(d.xml(), encoding="utf-8")
    print(path)
    if args.export:
        export([path], "svg")
        export([path], "png")


if __name__ == "__main__":
    main()
