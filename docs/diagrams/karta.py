# ruff: noqa: E501  (diagram texts read best on one line)
"""The picture of what `rmink karta` can do: a map to draw on, answered on the tablet.

    python docs/diagrams/karta.py            # writes karta/rmink-karta.drawio
    python docs/diagrams/karta.py --export   # and an .svg and a .png next to it (needs draw.io)

The texts follow docs/karta.md. Dashed boxes are what is not built.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build import export  # noqa: E402
from drawio import Diagram, esc, label, table  # noqa: E402

NOT_BUILT = "dashed=1;dashPattern=6 4;"
INK = "#111111"

# --- small pictures -------------------------------------------------------------------

_STREETS = (
    '<rect width="150" height="100" fill="#ffffff"/>'
    '<path d="M0 78 Q40 66 78 82 T150 74 V100 H0 Z" fill="#cfd8dc"/>'
    '<g stroke="#b0b0b0" stroke-width="2.2" fill="none" stroke-linecap="round">'
    '<path d="M0 22 L150 12"/><path d="M0 48 L150 40"/><path d="M0 68 L96 62"/>'
    '<path d="M24 0 L30 72"/><path d="M62 0 L68 66"/><path d="M100 0 L106 62"/><path d="M134 0 L139 70"/>'
    "</g>"
)


def _svg(body: str, base: str = _STREETS, w: int = 150, h: int = 100) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'{base}{body}<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" fill="none" stroke="#333333" stroke-width="1.5"/></svg>'
    )


def _t(x, y, s, size=11, weight="bold", fill=INK, anchor="start") -> str:
    return f'<text x="{x}" y="{y}" font-family="Helvetica" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(s)}</text>'


def _pen(d: str, width: float = 3.0) -> str:
    return f'<path d="{d}" stroke="{INK}" stroke-width="{width}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'


def _dot(x, y, n) -> str:
    return f'<circle cx="{x}" cy="{y}" r="8" fill="{INK}"/>' + _t(
        x, y + 3.8, n, 10, fill="#ffffff", anchor="middle"
    )


_PAGE = '<rect width="150" height="100" fill="#f3f3f3"/>'
ICONS = {
    "streck": _svg(_pen("M27 46 L136 14") + _t(60, 26, "640 m", 10)),
    "vag": _svg(_pen("M27 47 L64 44 L66 22 L103 19 L105 40 L137 39")),
    "symbol": _svg(
        _pen("M34 28 L46 40 M46 28 L34 40")
        + _pen("M74 26 H90 V42 H74 Z")
        + _pen("M112 44 L132 22 M122 22 H132 V32")
    ),
    "ring": _svg(
        '<path d="M27 46 L64 44 L66 22 L137 14" stroke="#666" stroke-width="2.5" fill="none" stroke-dasharray="5 3"/>'
        '<path d="M27 46 L28 68 L96 62 L104 40 L137 14" stroke="#666" stroke-width="2.5" fill="none"/>'
        + _t(50, 18, "1", 12)
        + _t(58, 60, "2", 12)
        + _pen("M50 56 a11 9 0 1 0 22 0 a11 9 0 1 0 -22 0", 2.4)
    ),
    "kod": _svg(_pen("M40 26 L52 38 M52 26 L40 38") + _t(58, 38, "A1 !!", 15)),
    "master": _svg(_t(8, 96, "A1 ____   A2 ____", 7, "normal", "#555")),
    "arende": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="150" height="100" viewBox="0 0 150 100">'
        '<rect x="6" y="6" width="62" height="88" fill="#fff" stroke="#333" stroke-width="1.5"/>'
        '<path d="M14 62 L58 30" stroke="#111" stroke-width="3" stroke-linecap="round"/>'
        + _t(37, 86, "din sida", 9, "normal", "#333", "middle")
        + '<rect x="80" y="6" width="62" height="88" fill="#fff" stroke="#333" stroke-width="1.5"/>'
        '<path d="M88 62 L104 58 L108 38 L132 30" stroke="#111" stroke-width="2.5" fill="none"/>'
        + _dot(88, 62, "A")
        + _dot(132, 30, "B")
        + _t(111, 86, "svaret", 9, "normal", "#333", "middle")
        + '<path d="M70 50 H78" stroke="#333" stroke-width="1.5"/></svg>'
    ),
    "sverige": _svg(
        '<rect x="10" y="8" width="84" height="84" fill="#fff" stroke="#888" stroke-width="1.5"/>'
        '<rect x="46" y="38" width="48" height="48" fill="#eee" stroke="#666" stroke-width="1.5"/>'
        '<rect x="66" y="56" width="28" height="28" fill="#ddd" stroke="#444" stroke-width="1.5"/>'
        '<rect x="80" y="68" width="13" height="13" fill="#bbb" stroke="#111" stroke-width="1.5"/>'
        + _t(14, 22, "530 km", 9, "normal")
        + _t(102, 30, "180", 9, "normal")
        + _t(102, 46, "60", 9, "normal")
        + _t(102, 62, "20", 9, "normal")
        + _t(102, 78, "7 km", 9, "normal"),
        base=_PAGE,
    ),
    "hamta": _svg(
        _pen("M58 44 a16 14 0 1 0 32 0 a16 14 0 1 0 -32 0", 2.6) + _t(96, 60, "4 x 4 km", 9)
    ),
    "platser": _svg(_dot(40, 30, "S") + _dot(84, 52, "A") + _dot(118, 24, "V") + _dot(60, 70, "M")),
    "excel": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="150" height="100" viewBox="0 0 150 100">'
        '<rect x="6" y="10" width="138" height="80" fill="#fff" stroke="#333" stroke-width="1.5"/>'
        '<rect x="6" y="10" width="138" height="16" fill="#ddd"/>'
        '<g stroke="#999" stroke-width="1"><path d="M6 26 H144 M6 42 H144 M6 58 H144 M6 74 H144 M52 10 V90 M98 10 V90"/></g>'
        + _t(10, 22, "Namn", 9)
        + _t(56, 22, "Slag", 9)
        + _t(102, 22, "Adress", 9)
        + _t(10, 38, "Gården", 8, "normal")
        + _t(56, 38, "Brunn", 8, "normal")
        + "</svg>"
    ),
}


# --- the picture ----------------------------------------------------------------------


def card(d: Diagram, x, y, w, h, icon, title, lines, kind="plain", sub="", extra="") -> str:
    """A box with a small picture to the left of its text."""
    cid = d.box(
        x, y, w, h, label(title, lines, sub), kind, hint=title, extra=f"spacingLeft=166;{extra}"
    )
    d.image(x + 10, y + 10, 150, 100, ICONS[icon], hint=icon)
    return cid


def heading(d: Diagram, x, y, n, text, note="") -> None:
    d.raw(
        x,
        y,
        34,
        34,
        f"<b>{n}</b>",
        "ellipse;html=1;fillColor=#111111;strokeColor=#111111;fontColor=#ffffff;fontFamily=Helvetica;fontSize=16;",
    )
    d.text(x + 44, y + 2, 900, 28, f"<b>{esc(text)}</b>", size=18)
    if note:
        d.text(x + 44, y + 28, 1700, 20, esc(note), size=12, color="#555555")


def diagram() -> Diagram:
    d = Diagram(
        "rmink-karta",
        "rmink karta: rita på kartan, få svaret på plattan",
        "En karta på reMarkable vet vilken mark varje sida visar. Ett streck blir ett avstånd, en ritad väg en längd och ett kryss en plats. Byggt, inte släppt.",
        title_size=28,
    )
    W, G = 352, 30  # card width and gap: five across

    def col(i: int) -> float:
        return 40 + i * (W + G)

    # 1 the loop
    y = 100
    heading(
        d,
        40,
        y,
        1,
        "Så går en runda",
        "Kartan du ritar på är en master och ändras aldrig. Varje fråga blir ett ärende: dina sidor med bläcket, sedan svaret.",
    )
    y += 62
    make = d.box(
        col(0),
        y,
        W,
        120,
        label(
            "Gör kartan",
            [
                "rmink karta ny Kungsholmen",
                "   --kartdata kungsholmen.pmtiles --send",
                "Ritas på datorn ur en kartfil med",
                "OpenStreetMap-data: översikt, delar",
                "och närbilder som länkar till varandra.",
            ],
        ),
        "interface",
        hint="gor",
    )
    master = card(
        d,
        col(1),
        y,
        W,
        120,
        "master",
        "Mastern på plattan",
        [
            "rmink/Karta/Kungsholmen",
            "Legend under kartan för",
            "egna koder. rmink ändrar",
            "den aldrig.",
        ],
        "device",
    )
    pen = card(
        d,
        col(2),
        y,
        W,
        120,
        "streck",
        "Rita med pennan",
        [
            "Streck, väg, kryss, ruta,",
            "pil, koder. Allt som ligger",
            "på mastern räknas, varje",
            "gång. Du suddar själv.",
        ],
        "device",
    )
    read = d.box(
        col(3),
        y,
        W,
        120,
        label(
            "rmink läser och räknar",
            [
                "rmink karta svara  (eller --vakta)",
                "Former, platser och vägar räknas på datorn,",
                "på gatunätet i kartfilen. Handstil läses av",
                "Claude, eller inte alls med --utan-claude.",
            ],
        ),
        "core",
        hint="las",
    )
    case = card(
        d,
        col(4),
        y,
        W,
        120,
        "arende",
        "Ärendet på plattan",
        [
            "Kungsholmen 03: frågan",
            "och svaret i ett dokument.",
            "Ändras inte efteråt. Även",
            "det otolkade får ett ärende.",
        ],
        "data",
    )
    for a, b in ((make, master), (master, pen), (pen, read), (read, case)):
        d.edge(a, b)
    d.edge(
        case,
        pen,
        "sudda, rita nytt: nästa ärende börjar på 1",
        exit=(0.5, 1),
        entry=(0.5, 1),
        points=[(col(4) + W / 2, y + 150), (col(2) + W / 2, y + 150)],
    )

    # 2 what the pen does
    y += 190
    heading(
        d,
        40,
        y,
        2,
        "Det pennan gör",
        "Formerna är desamma på alla kartor. Ett tema säger vad de betyder.",
    )
    y += 62
    pens = [
        (
            "streck",
            "Rakt streck",
            [
                "Fågelvägen mellan ändarna",
                "och två vägar längs gatorna,",
                "med längd och gångtid.",
                "Trygghet: skyddsrummet",
                "närmast varje ände.",
            ],
        ),
        (
            "vag",
            "En ritad väg",
            [
                "Vägen läggs på närmaste",
                "gator och får sin längd.",
                "Till fots, 80 meter i",
                "minuten.",
            ],
        ),
        (
            "symbol",
            "Kryss, ruta eller pil",
            [
                "En post med nummer,",
                "närmaste adress och det",
                "som står bredvid. Svaret är",
                "en karta med alla, det mest",
                "brådskande först.",
            ],
        ),
        (
            "kod",
            "Koder och utropstecken",
            [
                "Skriv Hem på raden A1 i",
                "legenden. Sedan räcker A1",
                "på kartan. ! vid behov,",
                "!! viktigt, !!! akut.",
            ],
        ),
        (
            "ring",
            "Ring i ärendet",
            [
                "En ring runt ett förslag",
                "väljer väg. Valet läses i",
                "det senaste ärendet av",
                "--vakta och read_karta.",
            ],
        ),
    ]
    for i, (icon, title, lines) in enumerate(pens):
        card(d, col(i), y, W, 124, icon, title, lines)

    # 3 which map
    y += 170
    heading(
        d,
        40,
        y,
        3,
        "Vilken karta",
        "Från en kartfil du har, eller från hela Sverige ned till gatan.",
    )
    y += 62
    d.box(
        col(0),
        y,
        W,
        150,
        label(
            "En kartfil du har",
            [
                "rmink karta ny NAMN --kartdata fil.pmtiles",
                "PMTiles med Protomaps grundkarta. Filen",
                "ligger på datorn och inget hämtas.",
                "--mitt och --radie väljer utsnitt.",
                "",
                "Finns i trygghetspunktsappen: Kungsholmen,",
                "Gustavsberg, Helsingborg, Grimsättra.",
            ],
        ),
        "data",
        hint="fil",
    )
    sv = card(
        d,
        col(1),
        y,
        W,
        150,
        "sverige",
        "Hela Sverige",
        [
            "rmink karta sverige",
            "Tryck på ett nummer för att",
            "gå närmare. I städer ned till",
            "stadsdelarnas namn. Fliken",
            "Städer går direkt till en stad.",
            "Ett streck är fågelvägen.",
        ],
        "interface",
    )
    get = card(
        d,
        col(2),
        y,
        W,
        150,
        "hamta",
        "En ring hämtar en detaljkarta",
        [
            "Minst två nummer ned:",
            "4 x 4 km med gator och",
            "adresser, ringen som mitt.",
            "Läggs i rmink/Karta och",
            "vaktas också. Utan nät",
            "väntar ringen.",
        ],
        "device",
    )
    d.edge(sv, get)
    themes = table(
        [
            ["allman", "Incident", "Önskemål", "Flytta", ""],
            ["trygghet", "Otryggt", "Behov", "Flytta", "V1 Vatten, M1 Mat, S1 Sjukvård, E1 El"],
            ["laget", "Objekt", "Jämför", "Flytta", "lager: skola, förskola, station, mat, apotek"],
            [
                "hemtjanst",
                "Besök",
                "Utgångspunkt",
                "Flytta",
                "rutt och privat: dagens rutt, inget till Claude",
            ],
        ],
        ["Tema", "Kryss", "Ruta", "Pil", "Koder, lager och annat"],
        [90, 90, 100, 80, 320],
    )
    d.box(
        col(3),
        y,
        W * 2 + G,
        150,
        f"<b>Teman: vad formerna betyder</b>{themes}Ett eget tema är en TOML-fil (--tema bygg.toml): betydelser, färdiga koder och vilka lager med platser som läggs ut. Temat följer med i kartan.",
        "plain",
        hint="teman",
    )

    # 4 places
    y += 190
    heading(
        d,
        40,
        y,
        4,
        "Platser på kartan",
        "Utlagda platser ger svar på var det närmaste finns. Bara platser inom 2,5 km och inom kartfilen räknas.",
    )
    y += 62
    card(
        d,
        col(0),
        y,
        W,
        124,
        "platser",
        "Utlagda i temat trygghet",
        [
            "Skyddsrum, sjukvård,",
            "apotek, mat, dricksvatten,",
            "polis, brandstation.",
            "Siffran vid ett skyddsrum",
            "är antalet platser.",
        ],
        "data",
    )
    d.box(
        col(1),
        y,
        W,
        124,
        label(
            "Vägen till det närmaste",
            [
                "Ett kryss, en ruta eller en pil får en egen",
                "sida: vägen till de två närmaste skyddsrummen",
                "som inte är begränsade, och avståndet till",
                "fots till det närmaste av varje annat slag.",
            ],
        ),
        "core",
        hint="narmast",
    )
    card(
        d,
        col(2),
        y,
        W,
        124,
        "excel",
        "Egna platser ur Excel",
        [
            "Alla .xlsx och .csv i",
            "mappen läses varje gång.",
            "Lat/Lon, SWEREF 99 TM",
            "eller adress. Egna slag får",
            "en egen bokstav.",
        ],
        "data",
    )
    d.box(
        col(3),
        y,
        W,
        124,
        label(
            "En lista att börja från",
            [
                "När en ring hämtar en karta skrivs en",
                "Excel-fil med skolor, bibliotek, kyrkor,",
                "idrott, toaletter, närbutiker, drivmedel,",
                "stationer och färjelägen ur OpenStreetMap.",
                "Skrivs en gång och ändras aldrig av rmink.",
            ],
        ),
        "data",
        hint="lista",
    )
    d.box(
        col(4),
        y,
        W,
        124,
        label(
            "Källorna",
            [
                "Skyddsrum: registret hos Myndigheten för",
                "civilt försvar, hämtas när kartan görs.",
                "Licensen är inte bekräftad: ta reda på den",
                "innan kartor publiceras eller säljs.",
                "Resten: OpenStreetMap, med luckor.",
            ],
        ),
        "external",
        hint="kallor",
    )

    # 5 ways to run it, and what leaves the computer
    y += 164
    heading(d, 40, y, 5, "Sätt att köra, och vad som lämnar datorn")
    y += 50
    d.box(
        col(0),
        y,
        W,
        100,
        label(
            "Dubbelklick",
            [
                "Starta kartan.command",
                "Hämtar det nyaste, lägger Kungsholmen och",
                "Sverigekartan på plattan första gången och",
                "vaktar sedan över kabeln.",
            ],
        ),
        "interface",
        hint="dubbelklick",
    )
    d.box(
        col(1),
        y,
        W,
        100,
        label(
            "Kommandoraden",
            [
                "rmink karta ny | sverige | svara | lista | platser",
                "--vakta tittar på alla kartor och svarar när",
                "kartan ser likadan ut två gånger i rad.",
                "Sover plattan görs ärendet om.",
            ],
        ),
        "interface",
        hint="cli",
    )
    d.box(
        col(2),
        y,
        W,
        100,
        label(
            "Claude",
            [
                "read_karta och answer_karta (MCP)",
                "Claude läser bilderna i samtalet,",
                "utan API-nyckel.",
            ],
        ),
        "claude",
        hint="claude",
    )
    d.box(
        col(3),
        y,
        W * 2 + G,
        100,
        label(
            "Vad som lämnar datorn",
            [
                "Kartfilen du har: ingenting.   Sverigekartan och ringarna: Protomaps server ser området.",
                "Skyddsrum: MCF:s server ser området.",
                "Handstil: en bild av sidan går till Claude. På kartor med egna platser täcks kartan först.",
                "Excel-arken skickas aldrig.   Över kabeln (--via usb) går inget genom reMarkables moln.",
            ],
        ),
        "note",
        hint="lamnar",
    )

    # limits
    y += 124
    d.box(
        col(0),
        y,
        W * 3 + G * 2,
        84,
        label(
            "Kända gränser",
            [
                'Vägarna gäller till fots; trappor, trafikljus och avstängningar räknas inte.   Adressen är "nära": cirka 95 % rätt sida på Kungsholmen.',
                "rmink kan inte sudda på plattan.   Bara det senaste ärendet läses efter val.   Ärenden är inte provade på plattan än.",
                "Ett kryss ska vara en halv till en centimeter. Move är för smal för sidorna.",
            ],
        ),
        "note",
        hint="granser",
    )
    d.box(
        col(3),
        y,
        W * 2 + G,
        84,
        label(
            "Inte byggt",
            [
                "En samlad karta över alla ärenden.   Röst från telefonen som kommentar på en symbol.",
                "Hjärtstartare (registret kräver nyckel och tillåter inte kommersiell användning).",
                "Trygghetspunkter (ingen samlad nationell källa).",
            ],
        ),
        "plain",
        hint="inte",
        extra=NOT_BUILT,
    )

    d.legend(col(0), y + 112, ["interface", "device", "core", "data", "claude", "external"])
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
