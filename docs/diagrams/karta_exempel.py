# ruff: noqa: E501  (diagram texts read best on one line)
"""The picture of what `rmink karta` can be used for, trade by trade.

    python docs/diagrams/karta_exempel.py            # writes karta/rmink-karta-exempel.drawio
    python docs/diagrams/karta_exempel.py --export   # and an .svg and a .png next to it (needs draw.io)

Green is there to try, white is an idea.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build import export  # noqa: E402
from drawio import Diagram, label  # noqa: E402
from karta import ICONS, INK, _dot, _pen, _svg, _t, card, heading  # noqa: E402

THERE, IDEA = "core", "plain"
CROSS = "M{0} {1} l12 12 m0 -12 l-12 12"


def _sq(x, y, letter) -> str:
    half = 7 if len(letter) == 1 else 11  # two letters need a wider mark
    return f'<rect x="{x - half}" y="{y - 7}" width="{2 * half}" height="14" fill="{INK}"/>' + _t(
        x, y + 3.8, letter, 10, fill="#ffffff", anchor="middle"
    )


def _dash(d: str) -> str:
    return f'<path d="{d}" stroke="#555" stroke-width="1.6" fill="none" stroke-dasharray="4 3"/>'


ICONS.update(
    {
        "trygghet": _svg(
            _pen(CROSS.format(40, 24))
            + _t(58, 36, "!!", 15)
            + _pen("M96 46 h16 v16 h-16 Z")
            + _t(116, 60, "V1", 11)
        ),
        "forvaltning": _svg(
            _sq(40, 30, "H")
            + _sq(84, 28, "H")
            + _sq(60, 56, "R")
            + _sq(116, 52, "U")
            + _pen(CROSS.format(94, 44), 2.6)
            + _t(110, 40, "B1", 10)
        ),
        "tillsyn": _svg(
            _pen(CROSS.format(30, 26))
            + _t(48, 38, "K1", 11)
            + _pen(CROSS.format(96, 44))
            + _t(114, 56, "!", 15)
        ),
        "evenemang": _svg(
            _pen("M27 46 L64 44 L66 22 L103 19 L105 40 L104 62 L30 66 Z", 2.6)
            + _sq(66, 22, "V")
            + _sq(104, 62, "V")
            + _sq(27, 46, "SM")
        ),
        "laget": _svg(
            _dash("M70 44 L28 22 M70 44 L128 18 M70 44 L120 62")
            + _pen(CROSS.format(64, 38))
            + _sq(28, 22, "K")
            + _sq(128, 18, "T")
            + _sq(120, 62, "M")
        ),
        "skola": _svg(
            _pen("M28 66 L30 48 L66 44 L68 22 L118 18", 2.6)
            + _sq(124, 18, "K")
            + _pen(CROSS.format(60, 38), 2.4)
        ),
        "hemtjanst": _svg(
            _dash("M30 66 L30 48 L66 44 L66 22 L104 19 L105 40 L136 39")
            + _pen("M22 60 h14 v14 h-14 Z", 2.4)
            + _dot(66, 44, "1")
            + _dot(104, 19, "2")
            + _dot(136, 39, "3")
        ),
        "bevakning": _svg(
            _pen("M30 48 L66 44 L68 22 L134 14 L138 40 L104 42 L106 62 L30 66 Z", 2.4)
            + _dot(68, 22, "1")
            + _dot(138, 40, "2")
            + _dot(106, 62, "3")
        ),
        "bygg": _svg(
            '<path d="M66 22 L103 19 L105 42 L67 45 Z" fill="#999" fill-opacity="0.5" stroke="#111" stroke-width="2.4"/>'
            + _t(70, 36, "850 m²", 9)
            + _pen("M0 48 L60 45", 2.4)
        ),
        "nat": _svg(
            _pen("M27 47 L64 44 L66 22 L137 14", 2.4)
            + _pen(CROSS.format(92, 12), 2.4)
            + _t(100, 34, "fel", 10)
        ),
    }
)

# kind, icon, title, who, lines
EASY = [
    (
        THERE,
        "trygghet",
        "Kommun: trygghetsvandring",
        "Finns: temat trygghet",
        [
            "Ritar: kryss där det känns otryggt, ruta där något behövs, !! för viktigt.",
            "Får: karta med numrerade poster och adresser, det mest brådskande först, och vägen till närmaste skyddsrum.",
            "Ärendet är protokollet från vandringen.",
        ],
    ),
    (
        THERE,
        "forvaltning",
        "Fastighetsförvaltning, bostadsrättsförening",
        "Finns som exempel: exempel/karta/forvaltning",
        [
            "Ritar: kryss = fel, ruta = åtgärd, koder som B1 Belysning och S1 Snö och halka.",
            "Får: felanmälningar med adress, klara att föra in i ett ärendesystem.",
            "Behövs: ett tema och ett ark med föreningens hus och utrymmen.",
        ],
    ),
    (
        THERE,
        "evenemang",
        "Evenemang och lopp",
        "Finns som exempel: exempel/karta/evenemang",
        [
            "Banan ligger streckad på alla sidor. Ritar: kryss för vätska, funktionärer och sjukvård.",
            "Får: banans längd på gatorna, och avståndet från varje post till närmaste sjukvård.",
            "Behövs: ett tema, ett ark med start, mål och stationer, och banan som GPX-fil.",
        ],
    ),
    (
        THERE,
        "laget",
        "Mäklare, fastighetsutveckling: läget",
        "Finns: temat laget, exempel/karta/laget",
        [
            "Ritar: ett kryss på objektet.",
            "Får: en sida med gångavstånd och gångtid till närmaste skola, förskola, station, mat, apotek och bibliotek.",
            "Sidan blir en bilaga till prospektet.",
        ],
    ),
    (
        IDEA,
        "tillsyn",
        "Gata och park",
        "Idé: bara tema och ark",
        [
            "Ritar: kryss vid trasig lampa, klotter eller hål i gatan.",
            "Får: en tillsynslista med adresser per rond.",
            "Behövs: ett tema och ett ark med lekplatser, papperskorgar och belysning.",
        ],
    ),
    (
        IDEA,
        "skola",
        "Skola",
        "Idé: bara tema, passar ihop med rmink skola",
        [
            "Ritar: elevens väg till skolan och kryss vid farliga korsningar.",
            "Får: vägens längd och en karta över klassens utmärkta korsningar.",
            "Också: orientering och utflykter.",
        ],
    ),
]
MORE = [
    (
        THERE,
        "hemtjanst",
        "Hemtjänst, hemsjukvård: dagens rutt",
        "Finns: temat hemtjanst, exempel/karta/hemtjanst",
        [
            "Ritar: en ruta där dagen börjar och ett kryss per besök.",
            "Får: rutten i föreslagen ordning med gångtid per sträcka och summan.",
            "Temat är privat: ingen bild av kartan går till Claude. Adresserna är känsliga.",
        ],
    ),
    (
        IDEA,
        "bevakning",
        "Bevakning, rondering",
        "Idé: jämföra ärenden med varandra",
        [
            "Ritar: rondvägen och kontrollpunkterna.",
            "Får: rondens längd, och vilka punkter som togs i dag och vilka som inte togs.",
            "Saknas: jämförelse mellan ärenden.",
        ],
    ),
    (
        IDEA,
        "bygg",
        "Bygg och anläggning",
        "Idé: ytor, och väg för bil",
        [
            "Ritar: avstängning, etablering, transportväg in.",
            "Får: ytan i kvadratmeter och vägen för en lastbil.",
            "Saknas: slutna former som ytor. I dag räknas allt till fots.",
        ],
    ),
    (
        IDEA,
        "nat",
        "Elnät, fiber, vatten och avlopp",
        "Idé: egna ledningar som linjer",
        [
            "Ritar: kryss vid ett fel, streck längs ett schakt.",
            "Får: schaktets längd och vilka ledningar som ligger nära.",
            "Saknas: linjer ur en fil. Arken har bara punkter i dag.",
        ],
    ),
]


def diagram() -> Diagram:
    d = Diagram(
        "rmink-karta-exempel",
        "rmink karta: samma karta, tio sätt att använda den",
        "Formerna är desamma överallt. Ett tema säger vad kryss, ruta och pil betyder, och ett Excel-ark lägger ut branschens egna platser.",
        title_size=28,
    )
    W, H, G = 452, 150, 24

    def col(i: int) -> float:
        return 40 + i * (W + G)

    def row(y, cards):
        for i, (kind, icon, title, sub, lines) in enumerate(cards):
            card(d, col(i % 4), y + (i // 4) * (H + G), W, H, icon, title, lines, kind, sub=sub)

    y = 100
    heading(
        d,
        40,
        y,
        1,
        "Bara ett tema och ett ark",
        "En TOML-fil med betydelser, koder och lager, och vid behov ett Excel-ark med egna platser.",
    )
    y += 62
    row(y, EASY)
    d.box(
        col(2),
        y + H + G,
        W * 2 + G,
        H,
        label(
            "En tillämpning består av",
            [
                "",
                "1.  Ett tema (TOML): vad kryss, ruta och pil heter, vad !, !! och !!! betyder, färdiga koder, och vilka",
                "     publika platser som läggs ut.",
                "2.  Ett Excel-ark: branschens egna platser med namn, slag och läge. Arket lämnar aldrig datorn.",
                "3.  En startfil att dubbelklicka på: gör kartan en gång och vaktar den sedan över kabeln.",
                "4.  Ärendet: varje fråga med sitt svar som ett eget dokument på plattan, och som JSON för andra system.",
            ],
        ),
        "note",
        hint="bestar",
    )

    y += 2 * (H + G) + 30
    heading(
        d,
        40,
        y,
        2,
        "Mer än tema och ark",
        "Samma karta och samma penna, men svaret kräver en egen uträkning. Rutten är byggd, resten är idéer.",
    )
    y += 62
    row(y, MORE)

    y += H + 40
    d.box(
        col(0),
        y,
        W * 2 + G,
        84,
        label(
            "Gäller alla",
            [
                "Svaret är en plats med adress och koordinat, inte en bild.",
                "Vägar räknas till fots i OpenStreetMaps gatunät, 80 meter i minuten. Skog, åker och",
                "industriområden utan inlagda gator fungerar sämre.",
            ],
        ),
        "note",
        hint="alla",
    )
    gid = d.group(col(2), y, 300, 88, "Färgerna", hint="farger", size=11)
    for i, (kind, text) in enumerate(((THERE, "Finns att prova"), (IDEA, "Idé"))):
        d.box(10, 34 + 24 * i, 26, 16, "", kind, parent=gid, rounded=False)
        d.text(44, 32 + 24 * i, 240, 20, text, size=11, parent=gid)
    return d


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--export", action="store_true", help="also export .svg and .png with draw.io")
    args = ap.parse_args()
    out = HERE / "karta"
    out.mkdir(exist_ok=True)
    d = diagram()
    path = out / f"{d.name}.drawio"
    path.write_text(d.xml(), encoding="utf-8")
    print(path)
    if args.export:
        export([path], "svg")
        export([path], "png")


if __name__ == "__main__":
    main()
