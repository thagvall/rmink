# ruff: noqa: E501  (diagram texts read best on one line)
"""The picture of how rmink is used with Sigurd.

    python docs/diagrams/sigurd.py            # writes sigurd/rmink-for-sigurd.drawio
    python docs/diagrams/sigurd.py --export   # and an .svg and a .png next to it (needs draw.io)

Solid boxes and arrows are what `rmink sigurd ny` does today. Dashed ones are
the round back to Sigurd, which is planned and not built.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build import export  # noqa: E402
from drawio import Diagram, label  # noqa: E402

PLANNED = "dashed=1;dashPattern=6 4;"


def diagram() -> Diagram:
    d = Diagram(
        "rmink-for-sigurd",
        "rmink för Sigurd: från modell till pärm, på tre sätt",
        "Heldraget finns i dag (rmink sigurd ny). Streckat är planerat: rundan tillbaka till Sigurd.",
    )

    # the model, out of Sigurd
    sigurd = d.box(40, 215, 220, 100, label("Sigurd", ["Arkitekturmodellen: noder,", "relationer, typer, fält, vyer"], "app.eaops.se"), "external", hint="sigurd")
    file = d.box(320, 225, 200, 80, label("modell.json", ["Sparad ur Sigurd med ⌘S", "(Sigurd-JSON version 8)"]), "data", hint="fil")
    d.edge(sigurd, file, "sparar")

    # two ways to start it
    cli = d.box(560, 105, 200, 62, label("Kommandoraden", ["rmink sigurd ny modell.json"]), "interface", hint="cli")
    claude = d.box(780, 105, 200, 62, label("Claude", ["create_sigurd_binder (MCP)"]), "claude", hint="claude")
    rmink = d.box(600, 215, 340, 100, label("rmink bygger pärmen", ["Läser filen, räknar ut vad varje vy visar,", "lägger ut sidorna och länkar dem till varandra.", "Mönster och märken i stället för färg."]), "core", hint="rmink")
    d.edge(file, rmink, "läses")
    d.edge(cli, rmink, exit=(0.5, 1), entry=(0.3, 0))
    d.edge(claude, rmink, exit=(0.5, 1), entry=(0.7, 0))

    # three ways to use what comes out
    pdf = d.box(1020, 105, 300, 84, label("1 · Titta på datorn", ["-o parm.pdf", "Länkar och bokmärken fungerar i en vanlig", "PDF-läsare. Inget lämnar datorn."]), "data", hint="pdf")
    local = d.box(1020, 223, 300, 84, label("2 · Till plattan över kabel eller mapp", ["--via usb --send  eller  --via folder:MAPP --send", "Det vanliga för en kunds modell."]), "data", hint="lokalt")
    moln = d.box(1020, 341, 300, 84, label("3 · Till plattan genom molnet", ["--via cloud --send --moln", "Bara när modellen får ligga där:", "utan --moln vägrar rmink."]), "data", hint="moln")
    d.edge(rmink, pdf, exit=(1, 0.25), entry=(0, 0.5))
    d.edge(rmink, local, exit=(1, 0.5), entry=(0, 0.5))
    d.edge(rmink, moln, exit=(1, 0.75), entry=(0, 0.5))

    reader = d.box(1390, 105, 250, 84, label("PDF-läsare", ["Läsa, söka och dela pärmen", "med den som inte har Sigurd."]), "external", hint="lasare")
    tablet = d.box(1390, 243, 250, 162, label("reMarkable", ["rmink/Sigurd/<modell>/<modell> r01", "", "Vy → nod → relation → nästa nod.", "Flikar: Start, Vyer, Typer, A–Ö,", "Taggar, Status."]), "device", hint="platta")
    d.edge(pdf, reader)
    d.edge(local, tablet, exit=(1, 0.5), entry=(0, 0.25))
    d.edge(moln, tablet, exit=(1, 0.5), entry=(0, 0.75))

    # planned: the round back
    d.text(600, 470, 1000, 22, "<b>Planerat: rundan tillbaka</b>", size=13, color="#666666")
    pen = d.box(1390, 505, 250, 110, label("Markera med pennan", ["Kryss: status, stämmer, ändra, ta bort", "Skriv i tomma fält", "Nya noder och relationer på Ny-rader", "Rita rutor och pilar i en vy"]), "device", hint="penna", extra=PLANNED)
    read = d.box(1020, 505, 300, 110, label("rmink läser märkena", ["Kryss läses utan modell.", "Handstil läses av Claude ur bilder.", "Otydligt bläck ändrar ingenting."]), "core", hint="las", extra=PLANNED)
    change = d.box(600, 505, 340, 110, label("Ändringsfil och ändringslista", ["En del-JSON med bara det ändrade och nya,", "byggd mot den senaste sparningen.", "Krockar med nyare ändringar skrivs inte."]), "data", hint="andringar", extra=PLANNED)
    merge = d.box(40, 505, 220, 110, label("Sigurd: Öppna › Slå ihop", ["Du godkänner varje ändring", "i Sigurds egen förhandsvisning."]), "external", hint="slaihop", extra=PLANNED)
    d.edge(tablet, pen, dashed=True)
    d.edge(pen, read, dashed=True)
    d.edge(read, change, dashed=True)
    d.edge(change, merge, dashed=True)
    d.edge(merge, sigurd, "modellen uppdaterad", dashed=True)

    d.legend(40, 660, ["external", "data", "interface", "claude", "core", "device"])
    return d


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--export", action="store_true", help="also export .svg and .png with draw.io")
    args = ap.parse_args()
    out = HERE / "sigurd"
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
