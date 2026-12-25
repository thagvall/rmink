# ruff: noqa: E501  (the texts of the examples read best as they are written)
"""Write the example applications of `rmink karta`: a theme, a sheet, a start file and a note each.

    PYTHONPATH=src python exempel/karta/bygg.py

Everything here is made up: the association, the race and where their places are.
"""

from __future__ import annotations

from pathlib import Path

from rmink.karta import own

HERE = Path(__file__).resolve().parent
# Every example has the same ground: all of Kungsholmen, as the map Starta kartan.command makes.
CENTRE, RADIUS = "59.333,18.025", "1.9"

START = """#!/bin/bash
# Dubbelklicka: {what}
# Fungerar i en klon av rmink på en Mac. På Linux: bash "Starta {file}.command".

# Vill du ha kartan över en annan plats? Byt namnet, mitten (LAT,LON) och radien i km (högst 5).
NAME="{name}"
MITT="{centre}"
RADIE="{radius}"

set -e
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
TREE="$(cd "$HERE/../../.." && pwd)"
PY="$TREE/.venv/bin/python"
trap 'echo; echo "Något gick fel, se raderna ovan. Du kan stänga fönstret."; read -r -p ""' ERR
cd "$TREE"

# Python-miljön ligger i klonen, i .venv. Första gången skapas den.
if ! "$PY" -c "import pymupdf, rmscene, numpy, typer, pydantic" 2>/dev/null; then
  if [ ! -x "$PY" ]; then
    NEW=""
    for p in python3.13 python3.12 python3.14 python3.11 python3; do
      if "$p" -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>/dev/null; then NEW="$p"; break; fi
    done
    if [ -z "$NEW" ]; then
      echo "rmink behöver Python 3.11 eller nyare. Hämta det på python.org och starta igen."
      read -r -p "Tryck på retur för att stänga. "
      exit 1
    fi
  fi
  echo "rmink behöver installeras i $TREE/.venv. Några hundra MB hämtas från PyPI, en gång."
  read -r -p "Tryck på retur för att fortsätta, eller stäng fönstret. "
  [ -x "$PY" ] || "$NEW" -m venv "$TREE/.venv"
  "$PY" -m pip install --quiet -e "$TREE"
fi
rmink() {{ PYTHONPATH="$TREE/src" "$PY" -c "from rmink.cli import app; app(prog_name='rmink')" "$@"; }}

{sheets}
SENT="$HOME/.config/rmink/karta/$NAME.skickad"
if [ ! -f "$SENT" ]; then
  # En egen kartfil i exempel/karta används om den finns. Annars hämtas kartan från nätet, en gång.
  DATA=()
  for f in "$HERE"/../*.pmtiles; do [ -f "$f" ] && DATA=(--kartdata "$f"); done
  echo "Lägger kartan $NAME i rmink/Karta på plattan ..."
  mkdir -p output "$(dirname "$SENT")"
  until rmink karta ny "$NAME" --tema "{tema}" ${{DATA[@]+"${{DATA[@]}}"}} \\
      --mitt "$MITT" --radie "$RADIE" -o "output/$NAME.rmdoc" --send --via usb; do
    read -r -p "Rätta det som står ovan (eller väck plattan och sätt i kabeln igen). Tryck sedan på retur. "
  done
  touch "$SENT"
fi
trap - ERR
rmink karta svara --vakta --via usb{flags} || true
read -r -p "Klart. Tryck på retur för att stänga. "
"""

MAP_NOTE = """
## Kartan och första starten

Startfilen är för Mac och Linux och körs ur en klon av rmink. Första gången frågar den innan den
installerar rmink i klonen, i `.venv`. Mappen `rmink/Karta` måste finnas på plattan.

Kartan hämtas från Protomaps, gjord av OpenStreetMap-data, en gång. Deras server ser vilket område det
gäller, men inget av det du ritar. En egen kartfil (`.pmtiles`) i `exempel/karta/` används i stället,
och då hämtas inget. En annan plats väljer du med raderna `NAME`, `MITT` och `RADIE` överst i startfilen.
"""

SHEETS = """# Platserna ur Excel-arket i den här mappen. Arket läses här och skickas aldrig någonstans.
export RMINK_EGNA_PLATSER="$HERE"
rmink karta platser
"""
NO_SHEETS = """# Inga egna platser: bara det du ritar och det som finns i kartan.
export RMINK_EGNA_PLATSER="$HERE"
"""

EXAMPLES = {
    "forvaltning": {
        "name": "Förvaltning Kungsholmen",
        "what": "en karta för rondering och felanmälan, som rmink vaktar och svarar på.",
        "centre": CENTRE,
        "radius": RADIUS,
        "theme": """# Property management: what is wrong where, and what is to be done about it.
namn = "Förvaltning"
grader = ["När det passar", "Den här veckan", "I dag"]
egna = ["A1", "A2"]

[symboler.kryss]
namn = "Fel"
text = "här är något trasigt"
[symboler.ruta]
namn = "Åtgärd"
text = "här ska något göras"
[symboler.pil]
namn = "Flytta"
text = "härifrån och dit"

[koder]  # printed in the legend, two on a row
B1 = "Belysning"
L1 = "Lekplats"
S1 = "Snö och halka"
K1 = "Klotter"
""",
        "sheet": "Fastigheter.xlsx",
        "rows": [
            ("Hus A", "Hus", 59.33290, 18.03560, "H"),
            ("Hus B", "Hus", 59.33330, 18.03700, "H"),
            ("Hus C", "Hus", 59.33250, 18.03820, "H"),
            ("Soprum norra", "Soprum", 59.33345, 18.03620, "R"),
            ("Soprum södra", "Soprum", 59.33235, 18.03760, "R"),
            ("Undercentral", "Undercentral", 59.33300, 18.03650, "U"),
            ("Tvättstuga", "Tvättstuga", 59.33270, 18.03700, "T"),
            ("Cykelrum", "Cykelrum", 59.33260, 18.03600, "C"),
            ("Hjärtstartare, entré B", "Hjärtstartare", 59.33325, 18.03705, "J"),
        ],
        "about": "Brf Exempelgården finns inte. Husen och utrymmena är påhittade och utlagda vid Kronobergsparken.",
        "readme": """# Förvaltning: rondering och felanmälan på kartan

Ett exempel på en tillämpning av `rmink karta`. Föreningen och dess hus är påhittade.

## Så används den

1. Dubbelklicka på `Starta förvaltning.command` med plattan i kabeln. Första gången läggs kartan
   "Förvaltning Kungsholmen" i `rmink/Karta`.
2. Gå ronden och rita på kartan:
   - **Kryss** där något är trasigt, **ruta** där något ska göras, **pil** för något som ska flyttas.
   - Skriv en kod bredvid: B1 Belysning, L1 Lekplats, S1 Snö och halka, K1 Klotter. Egna koder skriver du
     på raderna A1 och A2 under kartan.
   - `!` när det passar, `!!` den här veckan, `!!!` i dag.
3. rmink svarar med en karta där varje märke har ett nummer, närmaste adress och det du skrev, det mest
   brådskande först. Listan går att föra över till ett ärendesystem.
4. Ett streck mellan två punkter ger gångavståndet, till exempel från soprummet till hus C.

## Arket

`Fastigheter.xlsx` har föreningens hus och utrymmen. Byt raderna mot dina egna: Namn, Slag och antingen
Lat och Lon eller Adress och Ort. Varje slag får bokstaven i kolumnen Tecken. Arket läses på datorn och
skickas aldrig någonstans.

## Det som inte finns

Ytor räknas inte, och vägar gäller till fots. Kartan visar hela Kungsholmen; föreningens hus syns
först på delarna och närbilderna.
""",
    },
    "evenemang": {
        "name": "Lopp Kungsholmen",
        "what": "en karta för att planera ett lopp, som rmink vaktar och svarar på.",
        "centre": CENTRE,
        "radius": RADIUS,
        "theme": """# An event or a race: where things stand, and what is missing where.
namn = "Evenemang"
grader = ["Bra att ha", "Behövs", "Måste lösas"]
egna = ["A1", "A2"]
# the letters of the places are those of the codes: V for Vätska, S for Sjukvård, T for Toalett
lager = ["sjukvard"]

[symboler.kryss]
namn = "Post"
text = "här står något eller någon"
[symboler.ruta]
namn = "Behov"
text = "här saknas något"
[symboler.pil]
namn = "Flytta"
text = "härifrån och dit"

[koder]  # printed in the legend, two on a row
V1 = "Vätska"
F1 = "Funktionär"
S1 = "Sjukvård"
T1 = "Toalett"
""",
        "sheet": "Lopp.xlsx",
        "rows": [
            ("Start och mål", "Start och mål", 59.32870, 18.02450, "SM"),
            ("Vätska Kristineberg", "Vätska", 59.33350, 18.00600, "V"),
            ("Vätska Hornsberg", "Vätska", 59.34050, 18.01200, "V"),
            ("Vätska Karlberg", "Vätska", 59.33950, 18.03300, "V"),
            ("Vätska Norr Mälarstrand", "Vätska", 59.32700, 18.04000, "V"),
            ("Sjukvårdstält vid målet", "Sjukvård", 59.32900, 18.02500, ""),
            ("Sjukvårdstält Hornsberg", "Sjukvård", 59.34000, 18.02000, ""),
            ("Toaletter vid starten", "Toalett", 59.32850, 18.02350, "T"),
        ],
        "about": "Loppet finns inte. Start, mål, vätskestationer och tält är påhittade och utlagda runt Kungsholmen.",
        "readme": """# Evenemang: planera ett lopp på kartan

Ett exempel på en tillämpning av `rmink karta`. Loppet och dess stationer är påhittade.

## Så används den

1. Dubbelklicka på `Starta evenemang.command` med plattan i kabeln. Första gången läggs kartan
   "Lopp Kungsholmen" i `rmink/Karta`.
2. Rita på kartan:
   - **En ny sträckning** som en väg längs gatorna, bredvid den streckade banan. Svaret är dess längd,
     lagd på närmaste gator.
   - **Kryss** för en post, **ruta** där något saknas, **pil** för något som ska flyttas.
   - Koder: V1 Vätska, F1 Funktionär, S1 Sjukvård, T1 Toalett. `!!!` är det som måste lösas.
3. Varje kryss, ruta och pil får en egen sida med gångavståndet till närmaste sjukvård, vätska och
   toalett. Sjukvårdstälten i arket räknas ihop med vårdcentraler och sjukhus ur kartan.
4. Ett streck mellan två punkter ger fågelvägen och två vägar längs gatorna.

## Arket

`Lopp.xlsx` har start och mål, vätskestationer, sjukvårdstält och toaletter. Byt raderna mot dina egna.
Arket läses på datorn och skickas aldrig någonstans.

## Banan

`Banan.gpx` är loppets sträcka. Den ritas streckad på översikten, delarna och närbilderna, och dess
längd står under kartan. Byt filen mot din egen bana: en GPX-fil ur en klocka eller en ruttplanerare,
eller en GeoJSON-fil. Alla `.gpx` och `.geojson` i mappen ritas.

## Det som inte finns

Banan räknas som en gångväg: 80 meter i minuten, inga höjdmeter. Avstängningar för trafiken och ytor
räknas inte.
""",
    },
}


EXAMPLES |= {
    "laget": {
        "name": "Läget Kungsholmen",
        "what": "en karta där ett kryss på en bostad ger gångavståndet till det som ligger nära.",
        "centre": CENTRE,
        "radius": RADIUS,
        "builtin": "laget",
        "readme": """# Läget: vad en bostad har nära

Ett exempel på en tillämpning av `rmink karta`, med temat `laget` som finns i rmink.

## Så används den

1. Dubbelklicka på `Starta läget.command` med plattan i kabeln. Första gången läggs kartan
   "Läget Kungsholmen" i `rmink/Karta`.
2. Sätt ett **kryss** på bostaden. En **ruta** är en annan bostad att jämföra med.
3. Varje kryss och ruta får en egen sida i ärendet: gångavstånd och gångtid till närmaste skola,
   förskola, station, matbutik, apotek och bibliotek, med vägen till den första utritad.
4. Ett streck mellan två punkter ger fågelvägen och två vägar längs gatorna.

## Det som inte finns

Platserna kommer ur OpenStreetMap och har luckor: en skola som saknas där saknas här. Avstånden gäller
till fots, 80 meter i minuten. Kollektivtrafikens linjer och restider finns inte. Kontrollera uppgifterna
innan de används i ett prospekt.
""",
    },
    "hemtjanst": {
        "name": "Hemtjänst Kungsholmen",
        "what": "en karta där dagens besök blir en rutt, som rmink vaktar och svarar på.",
        "centre": CENTRE,
        "radius": RADIUS,
        "builtin": "hemtjanst",
        "flags": " --utan-claude",
        "readme": """# Hemtjänst: dagens rutt

Ett exempel på en tillämpning av `rmink karta`, med temat `hemtjanst` som finns i rmink.

## Så används den

1. Dubbelklicka på `Starta hemtjänst.command` med plattan i kabeln. Första gången läggs kartan
   "Hemtjänst Kungsholmen" i `rmink/Karta`.
2. Rita en **ruta** där dagen börjar och ett **kryss** vid varje besök. Koder: D1 Dubbelbemanning,
   N1 Nyckel, M1 Medicin, L1 Lyft.
3. Ärendets första sida är "Dagens rutt": besöken i den ordning som ger kortast väg till fots, med
   meter och minuter per sträcka och summan. Numren på kartan är den ordningen.
4. Sudda kryssen när dagen är slut. Nästa dag är ett nytt ärende.

## Personuppgifter

Var någon bor och att den har hemtjänst är känsliga uppgifter. Startfilen kör därför över kabeln och med
`--utan-claude`, och temat är märkt privat: ingen bild av kartan går till Claude, inte heller när en annan startfil vaktar kartan. Skicka inte kartan eller ärendena genom
reMarkables moln. Ärendena ligger kvar på plattan tills du tar bort dem.

## Det som inte finns

Rutten slutar vid sista besöket och går inte tillbaka. Tider för besöken, tidspassade besök och cykel
eller bil räknas inte: gångtiden är 80 meter i minuten. Utan ruta börjar rutten vid det besök som ger
kortast väg. Med fler än åtta platser är ordningen bra men inte säkert den kortaste.
""",
    },
}
EXAMPLES |= {
    "hemvarn": {
        "name": "Övning Kungsholmen",
        "what": "en karta för att planera och följa en övning, som rmink vaktar och svarar på.",
        "centre": CENTRE,
        "radius": RADIUS,
        "flags": " --utan-claude",
        "theme": """# An exercise of a home guard unit: where units and resources stand, what is missing
# where, and who moves where. Private: no picture of the map goes to Claude.
namn = "Övning"
grader = ["Vid tillfälle", "Före nästa skede", "Omedelbart"]
egna = ["A1"]  # six codes fill three of the legend's four rows
privat = true
lager = ["sjukvard"]

[symboler.kryss]
namn = "Enhet"
text = "här står en grupp eller en post"
[symboler.ruta]
namn = "Behov"
text = "här saknas något"
[symboler.pil]
namn = "Förflyttning"
text = "härifrån och dit"

[koder]  # printed in the legend, two on a row
M1 = "Mat"
D1 = "Drivmedel"
S1 = "Sjukvård"
F1 = "Fordon"
U1 = "Materiel"
V1 = "Vapen"
""",
        "sheet": "Övning.xlsx",
        "rows": [
            ("Stabsplats", "Stab", 59.32900, 18.02300, "ST"),
            ("Sambandscentral", "Samband", 59.32930, 18.02380, "SB"),
            ("Förläggning", "Förläggning", 59.33450, 18.00500, "FL"),
            ("Kök och utspisning", "Mat", 59.33400, 18.00620, "M"),
            ("Drivmedelsplats", "Drivmedel", 59.34000, 18.00700, "D"),
            ("Fordonsuppställning", "Fordon", 59.33850, 18.01900, "F"),
            ("Förråd", "Materiel", 59.33800, 18.01800, "U"),
            ("Förbandsplats", "Sjukvård", 59.33000, 18.00200, ""),
            ("Samlingsplats", "Samlingsplats", 59.32560, 18.02150, "SP"),
        ],
        "about": "Övningen och förbandet finns inte. Alla platser är påhittade och utlagda i parker och på idrottsplatser på Kungsholmen.",
        "readme": """# Övning: planera, genomföra och följa upp på kartan

Ett exempel på en tillämpning av `rmink karta` för ett hemvärnsförband eller en frivilligorganisation.
Övningen, förbandet och platserna är påhittade.

## Så används den

1. Dubbelklicka på `Starta hemvärn.command` med plattan i kabeln. Första gången läggs kartan
   "Övning Kungsholmen" i `rmink/Karta`.
2. Rita på kartan:
   - **Kryss** där en grupp eller en post står. Skriv gruppens namn eller den egna koden A1 bredvid.
   - **Ruta** där något saknas, med en kod: M1 Mat, D1 Drivmedel, S1 Sjukvård, F1 Fordon, U1 Materiel,
     V1 Vapen. Utropstecken säger hur bråttom: ! vid tillfälle, !! före nästa
     skede, !!! omedelbart.
   - **Pil** för en förflyttning, och ett **streck** längs gatorna för en väg. Svaret är längden och
     gångtiden.
3. Svaret är ett eget dokument: punkterna numrerade, det mest brådskande först, med adress,
   koordinat och närmaste plats av varje slag ur arket, till exempel närmaste drivmedelsplats.
4. Kartan är en master och ändras inte. Ett nytt skede eller en ny dag börjar med en tom karta, och
   varje ärende ligger kvar som en bild av läget då.

## Arket

`Övning.xlsx` har stabsplats, sambandscentral, förläggning, kök, drivmedel, fordon, förråd,
förbandsplats och samlingsplats. Märkena på kartan har samma bokstav som koderna: M, D, F och U.
Stab är ST, samband SB, förläggning FL och samlingsplats SP. Byt raderna mot dina egna.

En `.gpx`- eller `.geojson`-fil i mappen ritas streckad på alla sidor, till exempel övningsområdets
gräns eller en marschväg.

## Säkerhet

Var en stab, ett förråd eller en drivmedelsplats ligger kan vara skyddsvärda uppgifter. rmink och en
vanlig platta är inte godkända system för sådana. Använd exemplet för öppna uppgifter, till exempel en
utbildningsdag, och fråga förbandets säkerhetsansvariga innan något annat läggs in.

Temat är märkt privat och startfilen kör över kabeln med `--utan-claude`: ingen bild av kartan går
till Claude, och arket läses bara på datorn. Skicka inte kartan eller ärendena genom reMarkables moln.

## Det som inte finns

Kartan vet inget om befälsordning, tider eller skeden: vem som ansvarar skrivs bredvid märket. Den
räknar inte förbrukning eller lager, och håller inte reda på vad som är åtgärdat. Vägar räknas till
fots, 80 meter i minuten, inte för fordon. Terräng utanför gator och stigar fungerar sämre.
""",
    },
}
NAMES = {
    "forvaltning": "förvaltning",
    "laget": "läget",
    "hemtjanst": "hemtjänst",
    "hemvarn": "hemvärn",
}


# The course of the made-up race: round the island along the water, from the park and back.
COURSE = [(59.3287, 18.0245), (59.3262, 18.0200), (59.3305, 18.0010), (59.3385, 18.0045),
          (59.3415, 18.0150), (59.3395, 18.0300), (59.3378, 18.0380), (59.3335, 18.0510),
          (59.3275, 18.0545), (59.3270, 18.0400), (59.3287, 18.0245)]  # fmt: skip
MAP = next(iter(sorted(HERE.glob("*.pmtiles"))), None)  # a map file of one's own, if there is one


def course(path: Path) -> None:
    """Write the course as a GPX file: the shortest way on foot through ``COURSE``, on the
    streets of the map file. Left as it is when there is no map file in this folder."""
    if not MAP:
        return
    import numpy as np

    from rmink.karta.build import around
    from rmink.karta.streets import Streets
    from rmink.karta.tiles import Tiles, lonlat, world

    st = Streets(Tiles(MAP), around(18.025, 59.333, 2.3))
    spots = [st.metres(*world(lon, lat)) for lat, lon in COURSE]
    way = np.concatenate([st.ways(a, b, 1)[0] for a, b in zip(spots, spots[1:], strict=False)])
    pts = "".join(
        '<trkpt lat="{1:.6f}" lon="{0:.6f}"/>'.format(*lonlat(*st.world(*p))) for p in way
    )
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="rmink" '
        'xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Banan</name><trkseg>'
        f"{pts}</trkseg></trk></gpx>\n", "utf-8")  # fmt: skip


def main() -> None:
    for key, e in EXAMPLES.items():
        out = HERE / key
        out.mkdir(exist_ok=True)
        tema = e.get("builtin") or f"$HERE/{key}.toml"
        if "theme" in e:
            (out / f"{key}.toml").write_text(e["theme"], "utf-8")
        if "rows" in e:
            rows = [[name, kind, lat, lon, "", "", "", sign]
                    for name, kind, lat, lon, sign in e["rows"]]  # fmt: skip
            own._write_xlsx(out / e["sheet"], rows, ["Ett exempel till rmink karta.", e["about"],
                                                     "Byt raderna mot dina egna."])  # fmt: skip
        start = out / f"Starta {NAMES.get(key, key)}.command"
        start.write_text(START.format(
            tema=tema, file=NAMES.get(key, key), sheets=SHEETS if "rows" in e else NO_SHEETS, flags=e.get("flags", ""),
            **{k: e[k] for k in ("name", "what", "centre", "radius")}), "utf-8")  # fmt: skip
        start.chmod(0o755)
        if key == "evenemang":
            course(out / "Banan.gpx")
        (out / "LÄS MIG.md").write_text(e["readme"] + MAP_NOTE, "utf-8")
        print(out)


if __name__ == "__main__":
    main()
