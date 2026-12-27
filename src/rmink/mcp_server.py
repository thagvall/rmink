"""MCP server exposing rmink to Claude and other MCP clients.

Run with ``rmink mcp`` (stdio). Register in Claude Code with::

    claude mcp add rmink -- uvx --from 'rmink[mcp]' rmink mcp
"""

from __future__ import annotations

import io
import json
import logging
import tempfile
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer

from rmink import api, calc, cloud, knowledge, transport
from rmink.devices import all_devices, get_device
from rmink.drawing import workflow
from rmink.drawing.model import Drawing
from rmink.drawing.render import page_svg, render_alternatives, render_drawing
from rmink.drawing.symbols import symbols
from rmink.model import Document
from rmink.options import ConvertOptions

log = logging.getLogger(__name__)

server = MCPServer(
    "rmink",
    instructions=(
        "Omvandla bilder, foton av handstil, SVG och PDF till riktigt, redigerbart "
        "reMarkable-bläck (.rmdoc). Vanlig gång: anropa `preview_ink` för att se resultatet, "
        "justera alternativen (mode, threshold, simplify, colors, pen, width, shading) och "
        "anropa sedan `convert_to_rmdoc`. För foton och porträtt gör `shading` om gråtoner "
        "till prickar, raster, skraffering eller blyertsstreck; jämför stilar med "
        "`preview_ink`. Lägen: 'auto' (standard), 'vector' för PDF/SVG, 'centerline' för "
        "handstil och handritningar, 'outline' för logotyper och fyllda former. Användaren "
        "för över .rmdoc-filen via reMarkables USB-gränssnitt (http://10.11.99.1) eller "
        "datorappen."
        "\n\n"
        "Från handritning till digital ritning (åt andra hållet): användaren ritar en "
        "2D-ritning för hand på plattan (linjer, skrivna mått, symboler, en "
        "teckenförklaring) och får tillbaka en digitalt ritad, tolkad revision. Gång: "
        "`read_sketch` (numrerade streckgrupper med anpassade linjer/cirklar/polylinjer, "
        "plus en bild) -> bygg en Drawing-JSON av grupperna och återanvänd deras anpassade "
        "koordinater (uppskatta aldrig koordinater från bilden) -> `render_drawing` för att "
        "kontrollera den och måtten -> `save_revision` (skriver '<name> r<NN>', och skickar "
        "den om så önskas till rmink/<name>/ på plattan). I nästa varv markerar användaren "
        "i den revisionen på plattan (ringar, pilar, kryss, anteckningar, helst på lagret "
        "'Kommentarer', svar på SVAR-raden till en anmärkning): `get_drawing` + "
        "`read_sketch` av dess sketch.sent_as med since_drawing ger bara de nya "
        "markeringarna; gör om dem till anmärkningar eller ändringar, öka `revision`, lägg "
        "till en rad i `log` och spara igen. Läs `drawing_reference` en gång för "
        "JSON-formatet, symbolerna och kategorierna."
        "\n\n"
        "Arbetsböcker: en länkad PDF (innehållsförteckning, avsnitt, linjerade svarsrutor) "
        "som användaren skriver svar i för hand. Skriv en med `create_workbook` (se dess "
        "JSON-format) och skicka den till rmink/<name>/. När användaren har skrivit och "
        "synkat ger `read_workbook` en bild av varje ruta med ny handstil; skriv av var "
        "och en exakt som den är skriven (rätta inte) och ge svaren till "
        "`save_workbook_answers` med en bedömning per ruta som har facit. Nästa revision "
        "har svaren som PDF-text, facit på ett dolt lager 'Facit' och en resultatsida. För "
        "skolan (rmink skola) ger `list_school_topics` grupper som 'Bråk och division' med "
        "moment och beskrivningar; ge gruppen till `create_workbook`."
        "\n\n"
        "Formulär (rmink konsult): sidor att besvara med pennan där platsen för en "
        "markering är svaret, för intervjuer: `create_form` (metodkatalogen, eller "
        "intervjuformuläret för en kund i ai-doctor), sedan `read_form` (värden lästa utan "
        "modell, plus bilder av handstilen som du läser) och `save_form_answers` (nästa "
        "revision med svaren som diagram, och på begäran svaren in i ai-doctor). En kunds "
        "formulär går aldrig genom reMarkable Cloud."
        "\n\n"
        "En kalender (rmink kalender): `create_planner` gör års-, månads-, vecko- och "
        "dagsidor som länkar till varandra. När användaren har skrivit ger `read_planner` "
        "kryssen, längderna, bekräftelserna och överstrykningarna lästa utan modell och en "
        "bild per sida med ny handstil som du läser, och `save_planner` skriver nästa "
        "revision med bokningarna och uppgifterna tryckta."
        "\n\n"
        "Utan reMarkable Cloud: användaren väljer en annan väg till plattan med `rmink "
        "transport use usb` (plattan på sin kabel; den kan inte skapa mappar, så användaren "
        "skapar den mapp som ett fel nämner på plattan) eller `rmink transport use "
        "folder:PATH` (eller en väg från ett tillägg). Då skickas och läses allt i det "
        "trädet i stället, med samma rmink/...-sökvägar; `files_list` visar det."
    ),
)

# Notebooks read by read_sketch, so save_revision can add the sketch page
# without downloading it again.
_documents: dict[str, Document] = {}


def _opts(
    device: str,
    mode: str,
    colors: str,
    fill: str,
    fit: str,
    threshold: str,
    simplify: float,
    pages: str | None,
    pen: str,
    width: float,
    shading: str,
    shade_density: float,
    name: str | None = None,
) -> ConvertOptions:
    return ConvertOptions(
        device=device, mode=mode, colors=colors, fill=fill, fit=fit,
        threshold=threshold, simplify=simplify, pages=pages, pen=pen, width=width,
        shading=shading, shade_density=shade_density, name=name,
    )  # fmt: skip


@server.tool()
def convert_to_rmdoc(
    inputs: list[str],
    output_path: str | None = None,
    device: str = "rm2",
    mode: str = "auto",
    colors: str = "auto",
    fill: str = "hatch",
    fit: str = "page",
    threshold: str = "auto",
    simplify: float = 0.6,
    pages: str | None = None,
    name: str | None = None,
    pen: str = "fineliner",
    width: float = 2.0,
    shading: str = "none",
    shade_density: float = 1.0,
) -> dict:
    """Omvandla filer (PDF, SVG, foton i PNG/JPG) till en redigerbar anteckningsbok för reMarkable.

    Args:
        inputs: Absoluta sökvägar till filerna; varje bild eller PDF-sida blir en sida.
        output_path: Var .rmdoc-filen skrivs (annars bredvid den första filen).
        device: rm2 | pure | pro | move. Färg behålls bara på pro och move.
        mode: auto | vector | centerline | outline.
        colors: auto | mono | antal färggrupper för bilder.
        fill: hatch | outline | none: hur fyllda ytor ritas.
        fit: page | width | none (verklig storlek).
        threshold: auto eller 0-255, gränsen för vad som är bläck i en bild.
        simplify: Tolerans för förenkling i plattans pixlar (högre = färre punkter).
        pages: Sidintervall i en PDF, som "1-3,7".
        name: Anteckningsbokens namn på plattan.
        pen: fineliner | ballpoint | marker | pencil: plattans penna för strecken.
        width: Pennbredd för konturer, skraffering och skuggning, i plattans pixlar.
        shading: none | stipple | halftone | hatch | crosshatch | pencil: fotons gråtoner
            som prickar, raster, linjer, korsade linjer eller blyertstryck.
        shade_density: Skuggningens täthet, 1 = normal (högre = fler prickar/linjer).
    """
    opts = _opts(
        device, mode, colors, fill, fit, threshold, simplify, pages,
        pen, width, shading, shade_density, name,
    )  # fmt: skip
    result = api.convert([Path(p) for p in inputs], output_path and Path(output_path), opts)
    return result.model_dump(mode="json")


@server.tool()
def preview_ink(
    inputs: list[str],
    device: str = "rm2",
    mode: str = "auto",
    colors: str = "auto",
    fill: str = "hatch",
    fit: str = "page",
    threshold: str = "auto",
    simplify: float = 0.6,
    pages: str | None = None,
    pen: str = "fineliner",
    width: float = 2.0,
    shading: str = "none",
    shade_density: float = 1.0,
) -> Image:
    """Visa hur de omvandlade strecken kommer att se ut på plattan (PNG), utan att skriva
    en anteckningsbok. Använd det för att ställa in alternativen före convert_to_rmdoc. Tar
    samma alternativ som convert_to_rmdoc (även pen, width, shading och shade_density).
    """
    opts = _opts(
        device, mode, colors, fill, fit, threshold, simplify, pages,
        pen, width, shading, shade_density,
    )  # fmt: skip
    rendered = api.render([Path(p) for p in inputs], opts)
    with tempfile.TemporaryDirectory() as tmp:
        path = api.save_preview(rendered.images, Path(tmp) / "preview.png")
        from PIL import Image as PILImage

        img = PILImage.open(path)
        # Keep the image small enough for a model context.
        img.thumbnail((1200, 1200))
        buf = io.BytesIO()
        img.save(buf, "PNG")
    return Image(data=buf.getvalue(), format="png")


@server.tool()
def inspect_rmdoc(path: str) -> dict:
    """Sammanfatta en .rmdoc- eller .rm-fil: sidor, antal streck och punkter, pennor, färger."""
    return api.inspect(Path(path))


@server.tool()
def list_devices() -> list[dict]:
    """Lista de reMarkable-plattor som stöds."""
    return [
        {
            "key": d.key,
            "name": d.name,
            "width": d.width,
            "height": d.height,
            "dpi": d.dpi,
            "color": d.color,
            "verified": d.verified,
        }
        for d in all_devices().values()
    ]


@server.tool()
def calibration_sheet(device: str, output_path: str) -> str:
    """Skriv en anteckningsbok med linjal för att kontrollera skalan på en riktig platta."""
    return str(api.calibration_sheet(device, Path(output_path)))


@server.tool()
def cloud_connect(code: str) -> str:
    """Anslut rmink till användarens reMarkable Cloud med en engångskod från
    https://my.remarkable.com/device/browser/connect, och kom ihåg anslutningen.
    """
    path = cloud.save_token(cloud.connect(code))
    return f"Ansluten; nyckeln är sparad i {path}"


@server.tool()
def cloud_list(path: str = "/") -> list[dict]:
    """Lista dokument och mappar i användarens reMarkable Cloud (kräver cloud_connect)."""
    token = cloud.load_token()
    if not token:
        raise cloud.CloudAuthError("Inte ansluten; anropa cloud_connect med en engångskod")
    return [{"name": e.name, "folder": e.folder} for e in cloud.ls(token, path)]


def _via() -> transport.Transport:
    via = transport.default()
    if via is None:
        raise cloud.CloudAuthError(
            "Inte ansluten; anropa cloud_connect med en engångskod, eller så kör användaren "
            "`rmink transport use folder:PATH` för att arbeta från en mapp utan molnet"
        )
    return via


def _notebook(source: str) -> bytes:
    """A notebook from a local .rmdoc or, failing that, from the transport."""
    local = Path(source)
    return local.read_bytes() if local.is_file() else _via().get(source)


@server.tool()
def files_list(path: str = "/") -> dict:
    """Lista anteckningsböcker och mappar där rmink lämnar och hämtar dem: användarens
    reMarkable Cloud, eller den mapp eller väg från ett tillägg som valts med
    `rmink transport use` (för den som inte har molnet). Sökvägar som ges till de andra
    verktygen ("anteckningsbokens sökväg i användarens moln") är sökvägar i det här trädet.
    """
    via = _via()
    return {
        "transport": repr(via),
        "entries": [{"name": e.name, "folder": e.folder} for e in via.ls(path)],
    }


@server.tool()
def read_sketch(
    document: str, page: int = 1, device: str = "rm2", since_drawing: str | None = None
) -> list:
    """Läs en handritad sida som numrerade streckgrupper, med anpassade former.

    Args:
        document: Lokal sökväg till .rmdoc/.rm, eller ett dokuments sökväg i reMarkable
            Cloud, som "/Altan".
        page: Sidnummer, från 1.
        device: rm2 | pure | pro | move: plattan den ritades på.
        since_drawing: Namnet på en sparad ritning; bara streck som kommit till efter att
            den revisionen skrevs returneras (användarens markeringar på den).

    Returnerar en bild där varje grupp har ram och nummer, och JSON: för varje grupp dess
    form (line, polyline, closed, circle, arc, eller "mark" för handstil, pilspetsar och
    små symboler som du ska läsa i bilden), omslutande ruta, pennfärg, lager och anpassad
    geometri i sidans pixlar.
    """
    dev = get_device(device)
    since = workflow.load_drawing(since_drawing) if since_drawing else None
    sketch = workflow.read_sketch(document, page, dev, since)
    _documents[document] = sketch.document
    return [
        Image(data=sketch.overlay_png(dev), format="png"),
        json.dumps(sketch.summary()),
    ]


@server.tool()
def drawing_reference() -> str:
    """Formatet för Drawing-JSON, inbyggda symboler och linjekategorier, samt en
    sammanfattning av svensk byggkunskap (termer, material, konstruktioner, regler).
    """
    return json.dumps(
        {
            "schema": Drawing.model_json_schema(),
            "symbols": {k: v[0] for k, v in symbols().items()},
            "categories": [c.model_dump() for c in Drawing(name="x").categories],
            "notes": [
                "Koordinaterna är handritningens sidpixlar (origo uppe till vänster).",
                "Sätt sketch.document/page/device till varifrån handritningen kom.",
                "sketch.sent_as sätts av save_revision(send=True): anteckningsboken som ska "
                "läsas nästa varv. Låt den vara.",
                "Måttens text visas som den är skriven; value är talet i unit.",
                "Poster i teckenförklaringen har en symbolsort eller 'category:<name>' som "
                "nyckel; lämnas den tom görs en av de symboler och kategorier som används.",
                "Anmärkningar med status 'open' ritas som numrerade ringar och listas "
                "under ANMÄRKNINGAR, var och en med en SVAR-rad för användarens svar; "
                "accepted/rejected visas inte.",
                "Använd 'knowledge' för att läsa svenska termer och skriva material som en "
                "byggare skulle; fråga i en öppen anmärkning när en klass som krävs saknas. "
                "lookup_knowledge ger exakta regelvärden och källor.",
                "Vinklar: en AngleDimension i `angles` ritas som en båge mellan sina ben "
                "med gradtalet; tom text visar den ritade vinkeln. Räkna aldrig ut vinklar, "
                "längder, areor, vikter eller mängder för hand: använd measure_drawing och "
                "calculate.",
                "Alternativ: för 'vilken / hur tjock?', lägg 2-4 alternativ i "
                "`alternatives` (lookup_knowledge på en konstruktion listar dess varianter; "
                "en variantträff har en färdig 'option'; ge dem bokstäverna A, B, C … i "
                "ordning), lägg till en öppen anmärkning som frågar efter "
                "nyckeln, så ritas de på en sida efter ritningen. När användaren väljer "
                "en, sätt `chosen` och rita det alternativets skikt.",
            ],
            "knowledge": knowledge.reference(),
        },
        ensure_ascii=False,
    )


@server.tool()
def lookup_knowledge(query: str, kind: str | None = None) -> str:
    """Slå upp svensk byggkunskap för en ritning.

    Args:
        query: En term, förkortning eller handskriven variant ("gips 13", "imp", "ÖK"),
            ett material, en konstruktionskod ("YV1"), ett regel-id eller en bygglovsfråga
            ("altan").
        kind: Valfritt en av material, assembly, rule, action, term, drawing_type,
            role, hatch.

    Returnerar poster som JSON, bästa träff först, med klasser, skikt, exakta värden och
    varje regels rättskälla (BFS, PBL/PBF, ElSL) eller "praxis" när det bara är praxis.
    """
    return json.dumps(knowledge.lookup(query, kind) or "Ingen träff.", ensure_ascii=False)


@server.tool()
def calculate(expression: str) -> str:
    """Räkna ut ett aritmetiskt uttryck exakt, i stället för att räkna för hand.

    Args:
        expression: Aritmetik som i Python. Trigonometri i grader (sin, cos, tan,
            asin, acos, atan, atan2); även sqrt, hypot, round, floor, ceil, min, max,
            sum, len; leg(c, a); triangle(a, b, c) -> vinklarna A, B, C och arean;
            slope(rise, run) och pitch(deg) -> grader, 1:x och procent;
            area([(x, y), ...]); circle(d); cylinder(d, h); weight(volume_m3, material)
            i kg med densiteten från kunskapsbasen; count(length, cc) antal vid c/c-avstånd,
            båda ändar inräknade; pieces(total, length); waste(quantity, percent);
            mängder med |, &, -, ^ och in.

    Returnerar värdet som JSON, eller skälet till att det inte gick att räkna ut.
    """
    try:
        return json.dumps(calc.evaluate(expression), ensure_ascii=False)
    except calc.CalcError as e:
        return f"Fel: {e}"


@server.tool()
def measure_drawing(drawing: dict, ids: list[str]) -> str:
    """Längder, areor och vinklar lästa ur geometrin i en Drawing.

    Args:
        drawing: Drawing-JSON (se drawing_reference).
        ids: Ett element- eller mått-id för dess längd (plus area och hörnvinklar när
            det är slutet, eller hörnvinklar längs en polylinje); två linje-id för
            vinkeln mellan dem.

    Returnerar JSON. Längder och areor är i de skrivna måttens enhet när de ger en skala,
    annars i sidans pixlar. Lägg hörnvinklarna på ritningen som `angles`
    (AngleDimension) när användaren vill se dem.
    """
    return json.dumps(workflow.measure(workflow.drawing_from_json(drawing), ids))


@server.tool()
def render_drawing_preview(drawing: dict, rectify: bool = True) -> list:
    """Visa en Drawing som den kommer att se ut på plattan, och kontrollera måtten.

    Args:
        drawing: Drawing-JSON (se drawing_reference).
        rectify: Räta upp linjer inom 12° från vågrätt/lodrätt (väggar i en handritning
            möts i 90°; en linje med ett vinkelmått i en ände behåller sin vinkel om den
            inte är inom 4°), foga ihop ändar som nästan möts och stäng hörn som går förbi.

    Returnerar förhandsbilden och JSON med den (upprätade) ritningen och en kontroll av
    måtten: den gemensamma skalan och mått vars ritade längd avviker från den med mer än
    10 % (värt att fråga användaren om).
    """
    d = workflow.drawing_from_json(drawing)
    if rectify:
        d = workflow.rectify(d)
    dev = get_device(d.sketch.device)
    page = render_drawing(d, dev)
    from rmink.render.preview import render_lines
    from rmink.writer.rm_v6 import page_lines

    images = []
    for p in [page, render_alternatives(d, dev)]:
        if p is None:
            continue
        img = render_lines(page_lines(p, dev), dev, p.height)
        img.thumbnail((1200, 1200))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        images.append(Image(data=buf.getvalue(), format="png"))
    report = {"measurements": workflow.check_dimensions(d), "drawing": d.model_dump(mode="json")}
    return [*images, json.dumps(report)]


@server.tool()
def save_revision(
    drawing: dict,
    output_path: str | None = None,
    rectify: bool = True,
    include_sketch: bool = True,
    send: bool = False,
    svg_path: str | None = None,
) -> dict:
    """Skriv den digitala ritningen som anteckningsboken "<name> r<NN>" och spara ritningen
    för nästa varv.

    Args:
        drawing: Drawing-JSON (se drawing_reference).
        output_path: Var .rmdoc-filen skrivs (annars ~/.config/rmink/drawings/).
        rectify: Som i render_drawing_preview.
        include_sketch: Lägg handritningens sida (sketch.document/page) efter den digitala.
        send: Ladda upp anteckningsboken till rmink/<name>/ i användarens reMarkable Cloud
            (kräver cloud_connect). Anteckningsboken som varvet läste flyttas till
            rmink/<name>/Tidigare/ när den ligger i rmink/. En handritning som användaren
            lagt i en mapp rmink/<mapp>/ hör till den mappen: ge ritningen mappens namn.
        svg_path: Skriv också den digitala sidan som SVG, för att dela.
    """
    d = workflow.drawing_from_json(drawing)
    if rectify:
        d = workflow.rectify(d)
    dev = get_device(d.sketch.device)
    sketch_page = None
    if include_sketch and d.sketch.document:
        doc = _documents.get(d.sketch.document) or workflow.open_document(d.sketch.document, dev)
        if 1 <= d.sketch.page <= len(doc.pages):
            sketch_page = doc.pages[d.sketch.page - 1]
    name = workflow.revision_title(d)
    output = Path(output_path) if output_path else workflow.drawings_dir() / f"{name}.rmdoc"
    rev = workflow.build_revision(d, output, sketch_page)
    result = {"path": str(rev.path), "saved_drawing": str(rev.saved_to), "name": name}
    if svg_path:
        Path(svg_path).write_text(page_svg(render_drawing(rev.drawing, dev), dev))
        result["svg"] = svg_path
    if send:
        result["sent_as"] = workflow.send_revision(rev, _via())
    return result


@server.tool()
def get_drawing(name: str) -> dict:
    """Den sparade Drawing-JSON för den senaste revisionen av ``name``."""
    return workflow.load_drawing(name).model_dump(mode="json")


def _workbook_result(r, output: Path | None) -> dict:
    out = {"workbook": r.drawing, "revision": r.revision, "summary": r.summary}
    if r.sent_as:
        out["sent_as"] = r.sent_as
    if output:
        out["path"] = str(output.with_suffix(".rmdoc"))
    if r.open_questions:
        out["unsure"] = r.open_questions
    return out


def _workbook_output(output_path: str | None, send: bool, name: str) -> Path | None:
    if output_path:
        return Path(output_path)
    return None if send else workflow.drawings_dir() / "workbooks" / f"{name}.rmdoc"


@server.tool()
def create_workbook(
    workbook: dict,
    device: str = "rm2",
    send: bool = False,
    output_path: str | None = None,
    group: str | None = None,
) -> dict:
    """Lägg upp en ny arbetsbok som en länkad PDF i plattans sidformat: ett omslag med
    innehållsförteckning, varje avsnitt på egna sidor med länkar bakåt och framåt, och en
    linjerad ruta per fält. Sparas för senare varv; ``send`` lägger den i rmink/<name>/.

    Args:
        workbook: {"name": kort mappnamn, "title", "intro", "mode": "practice"
            (facit på ett dolt lager från början) eller "test" (facit och en
            resultatsida efter det första rättade varvet), "sections": [{"id", "title",
            "text": en kort förklaring (ren text, högst cirka 120 ord), "fields":
            [{"id": unikt, "prompt": frågan, "lines": linjerade rader för svaret,
            2 för ett kort svar, 4-8 för att visa uträkning eller
            förklara (varje ruta får också det som blir över på sidan), "solution":
            väntat svar med det avgörande steget (högst två korta rader), "points": 1
            om det inte är flera delar}]}]}. Ett flervalsfält har i stället
            "kind": "single" (ett rätt) eller "multi" (alla som stämmer, "points" = antal
            rätta alternativ) och "choices": [{"text", "correct", "why": en mening om
            varför det är rätt eller fel, visas som ledtråd efter ett felaktigt kryss och
            nämner därför aldrig det rätta alternativet}]; rmink läser och rättar kryssen,
            och ger vid övning upp till tre försök. Bara Latin-1-tecken (3/4, x^2).
            Geografi: ett avsnitt eller ett fält kan ha "figure", en Sverigekarta tryckt på
            sidan: {"view": vad som ska visas (landskap, eller Götaland, Svealand, Norrland;
            tomt är hela Sverige), "highlight": fylls med grått, "borders": false för bara
            konturen, "labels": tryckta namn, "pins": städer, "lakes": Vänern, Vättern,
            Mälaren, Hjälmaren, Storsjön, Siljan, Torneträsk, "solution_labels" och
            "solution_pins": namn som kommer med facit, "height": pt, 210 som standard}.
            Den står bredvid alternativen och ovanför en ruta att skriva i. Tryck aldrig
            svaret i "labels". "map_summary": true på arbetsboken avslutar den med Sveriges
            kontur att fylla i, och facit har alla 25 landskap ritade och namngivna.
        device: rm2 | pure | pro | move.
        send: Ladda upp till användarens reMarkable Cloud (kräver cloud_connect).
        output_path: Var .rmdoc-filen skrivs (när den inte skickas:
            ~/.config/rmink/drawings/workbooks/).
        group: Ett grupp-id i rmink skola från list_school_topics; arbetsboken hamnar då
            i rmink/Skola/<grupp>/<name>/. Skriv den utifrån momentets beskrivning.
    """
    from rmink.drawing.store import default_store
    from rmink.workbook import catalog
    from rmink.workbook.agent import check_workbook, start_workbook

    wb = check_workbook(workbook)
    if group:
        wb.area, wb.group = catalog.AREA, catalog.group(group).path
    output = _workbook_output(output_path, send, wb.name)
    return _workbook_result(
        start_workbook(wb, device, default_store(), send, output=output), output
    )


@server.tool()
def list_school_topics() -> list:
    """Grupperna i rmink skola ("Plus och minus", "Bråk och division") och deras moment:
    för varje moment dess id, titel, årskurserna det passar och en beskrivning av vad en
    arbetsbok om det ska öva och vilka misstag den ska fånga. Ge grupp-id:t till
    create_workbook.
    """
    from rmink.workbook import catalog

    return [g.model_dump() for g in catalog.load()]


@server.tool()
def read_workbook(document: str) -> list:
    """Svarsrutorna som användaren skrivit i sedan arbetsbokens senaste revision: för varje
    ruta dess id, fråga och tidigare svar, och en bild av rutan med det nya bläcket.

    Args:
        document: En arbetsboks namn (dess senaste revision), en sökväg i molnet eller en
            lokal .rmdoc.
    """
    from rmink.drawing.store import default_store
    from rmink.workbook.agent import open_round
    from rmink.workbook.model import letter

    r = open_round(document, None, default_store())
    out: list = [
        f"Ruta {i}: rmink läste kryssen själv ({', '.join(map(letter, c)) or 'inga'})."
        for i, c in r.chosen.items()
    ]
    for _, text, png in r.boxes():
        out += [text, Image(data=png, format="png")]
    return out


@server.tool()
def save_workbook_answers(
    document: str,
    answers: list[dict],
    ink: str = "remove",
    send: bool = False,
    output_path: str | None = None,
) -> dict:
    """Sätt de avskrivna svaren som text i arbetsboken och skriv nästa revision.

    Args:
        document: Som till read_workbook.
        answers: [{"id": rutans id, "text": exakt det som skrevs, "confident": false
            när någon del är en gissning}], en per ruta som read_workbook returnerade; en
            tom text lämnar rutans bläck som det är. Enbart en bock i en besvarad ruta
            bekräftar det tidigare svaret: ge det oförändrat med confident true. För en
            ruta med facit (read_workbook visar det), rätta också: "verdict" correct,
            partial eller wrong, "awarded" poäng, och en kort "comment" på arbetsbokens
            språk om vad som saknas när det inte är rätt. Likvärdiga svar är rätt; rätt
            metod med ett räknefel är partial. För en flervalsruta är "text" de valda
            bokstäverna ("A, C", eller "" för inga) och rmink rättar den; rutor vars kryss
            rmink läst själv behöver ingen post.
        ink: "remove" tar bort handstilen som lästs; "keep" flyttar den till ett dolt
            lager "Handskrift" som användaren kan visa igen.
        send: Ladda upp till arbetsbokens mapp; revisionen som lästes flyttas till Tidigare.
        output_path: Var .rmdoc-filen skrivs när den inte skickas.
    """
    from rmink.drawing.store import default_store
    from rmink.workbook.agent import finish_round, open_round

    if ink not in ("remove", "keep"):
        raise ValueError('ink är "remove" eller "keep"')
    store = default_store()
    r = open_round(document, None, store)
    checked = r.check({"answers": answers})
    output = _workbook_output(output_path, send, r.workbook.name)
    result = finish_round(r, checked, store, ink, send, output=output)
    return _workbook_result(result, output)


@server.tool()
def send_sheet(
    path: str,
    output_path: str,
    device: str = "rm2",
    zoom: float = 1.0,
    pages: str | None = None,
    orientation: str = "auto",
    legend: str = "auto",
) -> dict:
    """Dela upp en PDF-ritning av valfri storlek i en anteckningsbok med sidor för plattan.

    Anteckningsboken har en översikt och sedan rutor som vet sin exakta plats på ritningen,
    så att bläck som skrivs på dem kan föras tillbaka med `pull_sheet`. Sidorna ligger som de
    flesta ritningar gör. En teckenförklaring eller namnruta som hittas i nedre högra hörnet
    klistras in bredvid varje ruta, eller läggs på en egen sida när den skulle bli för liten
    att läsa där.

    Args:
        path: PDF-ritningen.
        output_path: Var .rmdoc-filen skrivs.
        device: rm2, pure, pro eller move.
        zoom: 1 visar ritningen i tryckt storlek; högre ger mindre av ritningen per sida.
        pages: Ritningens sidor, t.ex. "1-3,7"; alla om inget anges.
        orientation: auto, portrait eller landscape.
        legend: auto, none, eller "x0,y0,x1,y1" i mm från ritningens övre vänstra hörn.
    """
    from rmink.bridge.sheet import layout, parse_legend, write_pack

    manifest = write_pack(
        Path(path), Path(output_path), get_device(device), zoom, pages,
        orientation=orientation, legend=parse_legend(legend),
    )  # fmt: skip
    return {
        "path": output_path,
        "tablet_pages": len(manifest.tiles),
        "orientation": manifest.orientation,
        "sheets": layout(manifest),
    }


@server.tool()
def pull_sheet(notebook: str, sheet_path: str, output_path: str) -> dict:
    """Lägg bläcket från en anteckningsbok gjord med `send_sheet` på dess PDF-ritning som
    anteckningar.

    Varje streck blir en /Ink-anteckning i ett lager med anteckningsbokens namn, med penntryck
    och plattans id. Att hämta samma anteckningsbok igen lägger inte till något nytt; inget
    tas bort.

    Args:
        notebook: En sökväg till .rmdoc, eller anteckningsbokens sökväg i användarens moln.
        sheet_path: PDF:en som anteckningsboken gjordes från, eller ett tidigare resultat av
            det här verktyget.
        output_path: Var PDF:en skrivs.
    """
    from rmink.bridge.ink_pdf import pull

    data = _notebook(notebook)
    result = pull(data, Path(sheet_path).read_bytes())
    Path(output_path).write_bytes(result.pdf)
    return {
        "path": output_path,
        "strokes_added": result.added,
        "already_there": result.skipped,
        "layers": result.layers,
        "pages_added_on_tablet": result.added_pages,
        "blocks_not_read": result.unread,
        "strokes_on_legend": result.on_legend,
    }


@server.tool()
def read_sheet_points(notebook: str, sheet_path: str) -> list:
    """Gruppera bläcket från en anteckningsbok gjord med `send_sheet` till numrerade punkter,
    för en runda på plats.

    Returnerar punkterna som JSON och sedan en bild per punkt. Läs handstilen i bilderna,
    fyll i `text`, sätt `unsure` på allt du inte kan läsa säkert, lämna en markering utan ord
    tom och unsure, och ge resultatet till `save_sheet_points`. Gissa aldrig vem som är
    ansvarig. `status` är en av Ny kommentar, Avvisad, Ska åtgärdas, Har åtgärdats,
    Ny granskning, Annat forum.

    Args:
        notebook: En sökväg till .rmdoc, eller anteckningsbokens sökväg i användarens moln.
        sheet_path: PDF:en från `pull_sheet`.
    """
    from rmink.bridge.points import find_points, point_image

    data = _notebook(notebook)
    points = find_points(data)
    sheet = Path(sheet_path).read_bytes()
    images = [Image(data=point_image(sheet, p), format="png") for p in points.points]
    return [points.model_dump_json(), *images]


@server.tool()
def save_sheet_points(points: dict, sheet_path: str, output_path: str) -> dict:
    """Lägg punkter från `read_sheet_points` på ritningen som numrerade kommentarer, plus en
    lista som CSV.

    Bläcket finns kvar. En punkt som redan finns på ritningen behåller det som gjorts med den
    sedan dess.

    Args:
        points: JSON från `read_sheet_points` med texten ifylld.
        sheet_path: PDF:en från `pull_sheet`.
        output_path: Var PDF:en skrivs; CSV-filen läggs bredvid.
    """
    from rmink.bridge.points import Points, points_csv, write_points

    data = Points.model_validate(points)
    pdf, added, skipped = write_points(Path(sheet_path).read_bytes(), data)
    out = Path(output_path)
    out.write_bytes(pdf)
    table = out.with_suffix(".csv")
    table.write_bytes(points_csv(data).encode("utf-8"))
    return {"path": str(out), "csv": str(table), "added": added, "already_there": skipped}


@server.tool()
def send_status_list(
    points: dict,
    sheet_path: str,
    output_path: str,
    people: list[str] | None = None,
    device: str = "rm2",
) -> dict:
    """Skriv en statuslista för plattan: en rad per punkt med rutor att kryssa i.

    Args:
        points: Punkterna från `read_sheet_points`, med sin text.
        sheet_path: PDF:en från `save_sheet_points`.
        output_path: Var .rmdoc-filen skrivs.
        people: Vilka som kan vara ansvariga, för en rad rutor per punkt. Fråga användaren;
            gissa aldrig.
        device: rm2, pure, pro eller move.
    """
    from rmink.bridge.points import Points
    from rmink.bridge.review import write_status_notebook

    data = Points.model_validate(points)
    sheet = Path(sheet_path).read_bytes()
    count = write_status_notebook(data, sheet, Path(output_path), get_device(device), people)
    return {"path": output_path, "tablet_pages": count}


@server.tool()
def read_status_list(notebook: str, points: dict, sheet_path: str, output_path: str) -> dict:
    """Läs kryssen på en statuslista och sätt status och ansvarig på ritningen.

    En rad som är otydlig, till exempel med två kryss, ändrar inget och kommer tillbaka i
    `unclear`: fråga användaren om den. CSV-listan läggs bredvid `output_path`.

    Args:
        notebook: En sökväg till .rmdoc, eller anteckningsbokens sökväg i användarens moln.
        points: Punkterna som listan gjordes från.
        sheet_path: PDF:en med punkterna.
        output_path: Var PDF:en skrivs.
    """
    from rmink.bridge.points import Points, points_csv, update_points
    from rmink.bridge.review import read_status

    data = _notebook(notebook)
    result = read_status(data, Points.model_validate(points))
    pdf, missing = update_points(Path(sheet_path).read_bytes(), result.points)
    out = Path(output_path)
    out.write_bytes(pdf)
    table = out.with_suffix(".csv")
    table.write_bytes(points_csv(result.points).encode("utf-8"))
    return {
        "path": str(out),
        "csv": str(table),
        "changed": result.changed,
        "unclear": result.unclear,
        "not_on_the_sheet": missing,
        "points": result.points.model_dump(),
    }


@server.tool()
def measure_sheet(
    notebook: str, sheet_path: str, output_path: str, scale: int | None = None
) -> dict:
    """Längder och antal från bläck på en ritning med skala, som mätningar i PDF:en.

    Ett rakt streck är en längd, ett litet kryss eller en ring är ett av något; skrift lämnas
    i fred. På en ritning från `save_drawing_pdf` får en längd utmed en vägg väggens kategori
    och en markering på en symbol räknas som den symbolen. Längderna är som de ritats för
    hand, inte tagna ur ritningen: säg det när du redovisar dem.

    Args:
        notebook: En sökväg till .rmdoc, eller anteckningsbokens sökväg i användarens moln.
        sheet_path: Ritningen som anteckningsboken gjordes från, eller PDF:en från `pull_sheet`.
        output_path: Var PDF:en skrivs; CSV-filen läggs bredvid.
        scale: N i 1:N, bara för en ritning som inte har sin skala sparad.
    """
    from rmink.bridge.takeoff import find_quantities, quantities_csv, write_quantities

    data = _notebook(notebook)
    sheet = Path(sheet_path).read_bytes()
    takeoff = find_quantities(data, sheet, scale)
    pdf, added, skipped = write_quantities(sheet, takeoff, scale)
    out = Path(output_path)
    out.write_bytes(pdf)
    table = out.with_suffix(".csv")
    table.write_bytes(quantities_csv(takeoff).encode("utf-8"))
    return {
        "path": str(out),
        "csv": str(table),
        "added": added,
        "already_there": skipped,
        "scales": takeoff.scales,
        "totals": [
            {"kind": k, "group": g, "count": n, "sum": round(t, 1)}
            for k, g, n, t in takeoff.totals()
        ],
        "quantities": takeoff.model_dump()["quantities"],
        "underlines_left_out": takeoff.underlines,
        "marks_without_scale": takeoff.unscaled,
    }


@server.tool()
def save_drawing_pdf(
    drawing: dict,
    output_path: str,
    paper: str = "a3",
    scale: int | None = None,
    rectify: bool = True,
) -> dict:
    """Lägg en Drawing på ett PDF-blad i verklig skala, för mätning och CAD i ett PDF-program.

    Kategorier blir PDF-lager och skalan sparas på standardsättet. Skalan kommer från de
    skrivna måtten: utan några misslyckas det, och ett mått som avviker redovisas i
    `warnings` och på bladet. Berätta för användaren om varningarna.

    Args:
        drawing: Drawing-JSON, som från `get_drawing`.
        output_path: Var PDF:en skrivs.
        paper: a4, a3, a2 eller a1.
        scale: N i 1:N; annars den största standardskalan som får plats.
        rectify: Räta först upp nästan raka väggar, som `save_revision` gör.
    """
    from rmink.bridge.drawing_pdf import drawing_pdf

    d = workflow.drawing_from_json(drawing)
    if rectify:
        d = workflow.rectify(d)
    sheet = drawing_pdf(d, paper, scale)
    Path(output_path).write_bytes(sheet.pdf)
    return {
        "path": output_path,
        "scale": f"1:{sheet.scale}",
        "paper": sheet.paper,
        "warnings": sheet.warnings,
    }


@server.tool()
def export_drawing(drawing: dict, output_path: str, format: str = "svg") -> dict:
    """Skriv en Drawing i ett annat programs format: "pdf", "svg", eller ett som ett
    tillägg har med sig (felet för ett okänt format listar dem).

    Args:
        drawing: Drawing-JSON, som från `get_drawing`.
        output_path: Var filen skrivs.
        format: Formatets namn.
    """
    from rmink.drawing.export import export

    Path(output_path).write_bytes(export(workflow.drawing_from_json(drawing), format))
    return {"path": output_path, "format": format}


@server.tool()
def create_3d_model(drawing: dict, output_dir: str) -> dict:
    """Gör en 3D-modell av en planritning: väggar med tjocklek, dörrar, fönster, golv och
    det som står i rummet, i ritningens mått.

    Args:
        drawing: Drawing-JSON, som från `get_drawing`. Höjder och tjocklekar läses ur
            `build`; ett fält som är null får ett vanligt värde och räknas som antaget.
        output_dir: Mappen för filerna: en OBJ, och `3D Builds/project` med samma modell
            för artefakttypen 3D Builds (publicera filerna under `project/` där).

    Returnerar filerna, `assumed` (det ritningen inte säger) och `remarks` (det modellen
    visar som inte syns på planen). Berätta om båda. Fråga efter det som är antaget i öppna
    anmärkningar i nästa revision, och skriv svaren i `build` innan den sparas. Skriv material
    som ritningen nämner i `build.materials` (id till ord, som "Trä"). `wall_question` är
    frågan om hur ytterväggen är uppbyggd, med alternativ A–D, när den inte är besvarad: lägg
    den i ritningens `alternatives` i nästa revision tillsammans med en öppen anmärkning, och
    sätt `chosen` när svaret kommer. Då blir varje skikt en egen del i modellen. Modellen är
    inget byggunderlag: hållfasthet, brandskydd och regler är inte kontrollerade.
    """
    from rmink.drawing import solid, solid_files

    model = solid.build(workflow.drawing_from_json(drawing))
    files = solid_files.write(model, Path(output_dir))
    return {"files": [str(f) for f in files], **solid_files.report(model)}


@server.tool()
def create_form(
    output_path: str,
    kind: str = "catalogue",
    client: str = "",
    area: str = "",
    ai_doctor_path: str | None = None,
    device: str = "rm2",
    send: bool = False,
) -> dict:
    """Skriv ett formulär att besvara med pennan, där platsen för en markering är svaret.

    `catalogue` är Metodkatalogen: alla sätt att fråga (kort, stegskalor, skalor för i dag
    och dit man vill, jämförelse med en bransch, pengar/tid/resurser, poäng att fördela,
    värde mot insats, radar, tidslinje), vart och ett med ett exempel och en kopia att prova.
    `client` är intervjuformuläret för en kund i ai-doctor, med branschens referensvärden
    och frågorna i ett diagnostikområde. `example` är en påhittad kund.
    `reference` är Branscher och nyckeltal: ai-doctors referensvärden per bransch på
    skalor, att slå i; inget på det läses. `method` är Addcents metod: metodfilerna som
    dispositioner. `clients` är Kunder: ai-doctors kundmappar med bransch, klass och
    lösningsområden, och vad som finns om var och en, räknat.

    Ett formulär med en kund, eller med ai-doctors material, skickas aldrig genom reMarkable
    Cloud: bara via kabeln (`rmink transport use usb`) eller till en mapp.

    Args:
        output_path: Var .rmdoc-filen skrivs.
        kind: catalogue, client, example, reference, method eller clients.
        client: Kundens mappnamn i ai-doctor, för kind client.
        area: Ett diagnostikområde i ai-doctor (saljpipeline, kundnojdhet, ...), eller inget.
        ai_doctor_path: ai-doctor-mappen; annars $RMINK_AI_DOCTOR eller rminks inställningar.
        device: rm2, pure, pro eller move.
        send: Skicka till rmink/Konsult/ på plattan, i kundens mapp om den har en.
    """
    from rmink.forms import aidoctor, catalog
    from rmink.forms import workflow as forms

    if kind == "catalogue":
        form = catalog.catalogue()
    elif kind == "example":
        form = catalog.example()
    elif kind == "client":
        root = forms.ai_doctor_root(Path(ai_doctor_path) if ai_doctor_path else None)
        form = aidoctor.interview(root, client, area)
    elif kind == "reference":
        root = forms.ai_doctor_root(Path(ai_doctor_path) if ai_doctor_path else None)
        form = aidoctor.reference(root)
    elif kind == "method":
        root = forms.ai_doctor_root(Path(ai_doctor_path) if ai_doctor_path else None)
        form = aidoctor.method(root)
    elif kind == "clients":
        root = forms.ai_doctor_root(Path(ai_doctor_path) if ai_doctor_path else None)
        form = aidoctor.clients(root)
    else:
        raise ValueError("kind är catalogue, client, example, reference, method eller clients")
    path = forms.build_revision(form, Path(output_path), get_device(device))
    result = {
        "path": str(path),
        "name": forms.revision_title(form),
        "sections": [s.title for s in form.sections],
    }
    if send:
        result["sent_as"] = forms.send(form, path, _via())
    return result


def _form_notebook(notebook: str) -> bytes:
    from rmink.forms import workflow as forms

    if not Path(notebook).is_file() and "/" not in notebook:
        notebook = forms.latest(_via(), notebook)
    return _notebook(notebook)


@server.tool()
def read_form(notebook: str) -> list:
    """Läs det som markerats och skrivits på ett formulär från `create_form`.

    Markeringar läses utan modell: kryss i rutor, ett kryss (i dag) och en ring (dit man
    vill) på skalor och radaraxlar, linjer till matrisen och på tidslinjen. Returnerar
    värdena, det som var otydligt (det ändrar inget; fråga användaren) och noteringar som
    JSON, sedan en bild per fält som skrivits i för hand, i samma ordning som `written`. Läs
    varje bild exakt som den är skriven och ge texterna till `save_form_answers`; utelämna
    det du inte kan läsa säkert och säg det.

    Args:
        notebook: En sökväg till .rmdoc, anteckningsbokens sökväg på plattan, eller en kunds
            namn (dess senaste revision i rmink/Konsult/<kund>/).
    """
    from rmink.forms.read import read_form as read

    r = read(_form_notebook(notebook))
    labels = r.form.labels()

    def what(key: str) -> str:
        return labels.get(key) or labels.get(key.rpartition(":")[0], "")

    summary = {
        "form": r.form.name,
        "revision": r.form.revision,
        "values": [{"id": k, "what": what(k), "value": v} for k, v in r.values.items()],
        "written": [{"id": w.id, "what": w.what} for w in r.written],
        "unclear": [{"id": u.id, "what": u.what, "why": u.why} for u in r.unclear],
        "notes": r.notes,
        "pages_added_on_tablet": r.added_pages,
    }
    images = [Image(data=w.png, format="png") for w in r.written]
    return [json.dumps(summary, ensure_ascii=False), *images]


@server.tool()
def save_form_answers(
    notebook: str,
    output_folder: str,
    texts: dict[str, str] | None = None,
    send: bool = False,
    save_to_ai_doctor: bool = False,
    ai_doctor_path: str | None = None,
    replace: bool = False,
) -> dict:
    """Avsluta ett formulärvarv: nästa revision med svaren inritade, att bekräfta eller rätta.

    Läser anteckningsboken igen, lägger till `texts` för handstilen och skriver, i
    `output_folder`, `lasning.json` (värdena och formuläret) och nästa revision som en
    anteckningsbok: radarn med båda linjerna, sakerna placerade i matrisen, staplarna på
    tidslinjen. Med `save_to_ai_doctor` skrivs svaren också in i kundens mapp i ai-doctor:
    `svar_<omrade>.md` och `platta_<datum>.md`/`.json`.

    Args:
        notebook: Som för `read_form`.
        output_folder: Var läsningen och nästa revision skrivs.
        texts: Handstilen du läst, per fält-id från `read_form`.
        send: Skicka nästa revision till plattan (aldrig genom molnet för en kund).
        save_to_ai_doctor: Skriv in svaren i ai-doctor; bara när användaren ber om det.
        ai_doctor_path: ai-doctor-mappen; annars $RMINK_AI_DOCTOR eller rminks inställningar.
        replace: Skriv över en befintlig svar_<omrade>.md i ai-doctor.
    """
    from rmink.forms import aidoctor
    from rmink.forms import workflow as forms
    from rmink.forms.read import read_form as read

    reading = read(_form_notebook(notebook))
    form, path = forms.finish(reading, texts, Path(output_folder))
    result = {
        "path": str(path),
        "reading": str(Path(output_folder) / forms.READING),
        "name": forms.revision_title(form),
        "values": len(form.values),
        "unclear": [{"id": u.id, "what": u.what, "why": u.why} for u in reading.unclear],
    }
    if send:
        result["sent_as"] = forms.send(form, path, _via())
    if save_to_ai_doctor:
        root = forms.ai_doctor_root(Path(ai_doctor_path) if ai_doctor_path else None)
        result["ai_doctor_files"] = [str(f) for f in aidoctor.save(root, form, replace)]
    return result


def _planner_notebook(notebook: str, via: str | None) -> bytes:
    from rmink.planner import workflow as planner

    if Path(notebook).is_file():
        return Path(notebook).read_bytes()
    way = planner.way(via)
    return way.get(notebook if "/" in notebook else planner.latest(way, notebook))


@server.tool()
def read_karta(name: str | None = None, via: str | None = None) -> list:
    """Läs allt som är ritat på en karta (`rmink karta ny`).

    Returnerar JSON med `sidor` (sidans nyckel, namn och symbolerna: f1, f2 är
    frågor om avstånd, s1, s2 är kryss, rutor och pilar) och `val` (det förslag som
    ringats in i det senaste ärendet), sedan en bild per sida i samma ordning, där varje
    symbol har sitt namn i rött. Läs handstilen i bilderna: vad koderna i legenden
    betyder, och vad som står vid varje symbol och vid strecks ändar. Ge det till
    `answer_karta`; utelämna det du inte kan läsa säkert.

    Args:
        name: Kartans namn; utan det används den som gjordes sist.
        via: usb, cloud eller folder:PATH; annars den väg som används.
    """
    from rmink.drawing.workflow import safe_name
    from rmink.karta import workflow as karta
    from rmink.karta.read import picture

    state, way = karta.State.load(name), karta.way(via)
    choice = karta.take_choice(state, way)
    reading = karta.fetch(way, safe_name(state.name), get_device(state.device))
    todo = karta.marks_on(reading)
    pages = [
        {"sida": p.key, "namn": p.title, "symboler": karta.describe(p, ids).splitlines()}
        for p, ids in todo
    ]
    summary = {"karta": state.name, "sidor": pages, "val": choice, "koder": reading.theme.koder}
    if reading.theme.privat:  # where someone lives is not for a conversation
        summary["obs"] = ("Kartans tema är privat: inga bilder lämnas ut. Kör answer_karta "
                          "utan texter; svaret läggs på plattan.")  # fmt: skip
        return [json.dumps(summary, ensure_ascii=False)]
    images = [Image(data=picture(reading, p, ids), format="png") for p, ids in todo]
    return [json.dumps(summary, ensure_ascii=False), *images]


@server.tool()
def answer_karta(
    texts: dict[str, dict] | None = None, name: str | None = None, via: str | None = None
) -> dict:
    """Räkna ut svaren på det som ritats på en karta och lägg dem på plattan.

    Ett rakt streck ger fågelvägen och två vägar längs gatorna, en ritad väg sin längd, och
    kryss, rutor och pilar sin plats. Det ritade och svaret
    blir ett eget ärende; kartan rörs aldrig, och allt som står på den räknas varje gång.

    Args:
        texts: Handstilen per sidas nyckel från `read_karta`: {"del/6/d": {"koder":
            {"A1": "Hem"}, "fråga": "Hur långt är det?", "märken": {"f1": {"från": "A2",
            "till": "A1"}, "s1": {"text": "A1 !!"}}}}. En liten ring som är en bokstav
            i en text: {"bokstav": "ja"}.
        name: Kartans namn; utan det används den som gjordes sist.
        via: usb, cloud eller folder:PATH; annars den väg som används.
    """
    from rmink.karta import workflow as karta

    r = karta.look(karta.State.load(name), karta.way(via), texts=texts or {})
    # what is in someone's own sheets is for the tablet, and does not leave the computer here
    records = [
        m | {"närmast": [f for f in m.get("närmast", ()) if not f.get("egen")]} for m in r.records
    ]
    if r.private:  # the places stay on the tablet
        records = [{"nr": m["nr"], "typ": m["typ"]} for m in r.records]
    return {
        "sent_as": r.sent,
        "svar": [
            {
                "från": a["namn"][0],
                "till": a["namn"][1],
                "fågelvägen_m": round(a["rakt"]) if a["typ"] == "linje" else None,
                "vägar": [{"m": round(w["meter"]), "gator": w["gator"]} for w in a["vägar"]],
            }
            for a in r.answers
        ],
        "utmärkt": records,
        "rutt": r.route
        and {
            "ordning": [r.route["sträckor"][0]["från"], *(s["till"] for s in r.route["sträckor"])],
            "meter": round(r.route["meter"]),
        },
        "val": r.choice,
        "oklart": r.unclear,
        "obs": r.notes,
    }


@server.tool()
def create_planner(
    output_path: str,
    first: str,
    last: str,
    name: str = "Kalender",
    device: str = "rm2",
    send: bool = False,
    via: str | None = None,
) -> dict:
    """Skriv en kalender att boka och bocka av i med pennan: en sida per år, månad, vecka
    och dag, länkade till varandra längs överkanten och nedför högerkanten.

    En dag har en rad utan tid, en hög rad för 00 till 07, en timrad för 07.00 till 19.00
    och en hög rad för 20 till 24 att skriva bokningar på, en smal kolumn bredvid timmarna
    där ett streck ger en boknings längd, och sex uppgifter med var sin ruta. En vecka visar
    sina dagars bokningar, har en rad per dag för en ny bokning ("15 Tandläkare") och sex
    egna uppgifter.

    Args:
        output_path: Var .rmdoc-filen skrivs.
        first: Första månaden eller dagen, 2026-12 eller 2026-12-01.
        last: Sista månaden eller dagen.
        name: Kalenderns namn på plattan.
        device: rm2, pure eller pro.
        send: Skicka till rmink/Kalender/ på plattan.
        via: usb, cloud eller folder:PATH; annars den väg som används.
    """
    from rmink.planner import workflow as planner

    made = planner.new(first, last, name)
    path = planner.build_revision(made, Path(output_path), get_device(device))
    result = {
        "path": str(path),
        "name": planner.revision_title(made),
        "pages": len(made.layout.pages),
    }
    if send:
        result["sent_as"], result["earlier_revisions_left"] = planner.send(
            made, path, planner.way(via)
        )
    return result


@server.tool()
def read_planner(notebook: str = "Kalender", via: str | None = None) -> list:
    """Läs en kalender från `create_planner`.

    Läses utan modell: ett kryss i en uppgifts ruta (klar; en ifylld ruta tar tillbaka det),
    ett streck nedför kolumnen bredvid timmarna (längden på bokningen på raden där det
    börjar, avrundad till halvtimmar), ett kryss i rutan i en boknings ram (den är
    bekräftad) och ett rakt streck genom en bokning (avböjd; genom en avböjd, borttagen)
    eller en uppgift (borttagen). En text som börjar med "?" är en preliminär bokning:
    behåll "?". Returnerar detta, det som var otydligt och noteringar som JSON, sedan en
    bild per sida med ny handstil, i samma ordning som `written`. Varje post i `written`
    listar de platser på sin sida som det skrivits i, med id och etikett (en timme, "Hela
    dagen", en uppgift, en veckas rad för en ny bokning). Läs varje plats exakt som den är
    skriven och ge texterna per id till `save_planner`; utelämna det du inte kan läsa
    säkert och säg det: bläcket står då kvar på sidan.

    Args:
        notebook: En sökväg till .rmdoc, anteckningsbokens sökväg på plattan, eller
            kalenderns namn (dess senaste revision i rmink/Kalender/).
        via: usb, cloud eller folder:PATH; annars den väg som används.
    """
    from rmink.planner.read import read_planner as read

    r = read(_planner_notebook(notebook, via))
    summary = {
        "planner": r.planner.name,
        "revision": r.planner.revision,
        "done": r.boxes,
        "lengths": r.spans,
        "struck": r.struck,
        "confirmed": r.confirmed,
        "written": [
            {
                "page": p.key,
                "title": p.title,
                "fields": [{"id": f.id, "label": f.label} for f in p.fields],
            }
            for p in r.pages
        ],
        "unclear": [{"id": u.id, "what": u.what, "why": u.why} for u in r.unclear],
        "pages_added_on_tablet": r.added_pages,
    }
    images = [Image(data=p.png, format="png") for p in r.pages]
    return [json.dumps(summary, ensure_ascii=False), *images]


@server.tool()
def save_planner(
    output_folder: str,
    notebook: str = "Kalender",
    texts: dict[str, str] | None = None,
    send: bool = False,
    via: str | None = None,
    events: dict | list | None = None,
    linked: dict | None = None,
) -> dict:
    """Avsluta ett kalendervarv: nästa revision, med det som lästs tryckt.

    Läser anteckningsboken igen, lägger till `texts` för handstilen och skriver, i
    `output_folder`, `lasning.json`, `kalender.json` (alla bokningar och uppgifter) och nästa
    revision som en anteckningsbok. Skrift på en timrad är en bokning på en timme från den
    timmen, eller så lång som sitt streck i kolumnen; på "Hela dagen" och på en veckas rad
    placerar en tid först i texten ("15-16.30 Tandläkare") den, och flera på en veckas rad
    skiljs åt med semikolon. Bläck som inte lästs står kvar på sin sida.

    Args:
        output_folder: Var läsningen och nästa revision skrivs.
        notebook: Som för `read_planner`.
        texts: Handstilen du läst, per plats-id från `read_planner`.
        send: Skicka nästa revision till rmink/Kalender/ på plattan.
        via: usb, cloud eller folder:PATH; annars den väg som används.
        events: En annan kalenders händelser att ta in, åt ett håll: en lista, eller
            {"source", "from", "to", "events"} där de angivna dagarna gör att en bokning
            som inte längre finns kan tas bort. En händelse har id, start, end (en tid,
            eller ett datum för en hel dag), text och status (confirmed, tentative,
            declined); Google Kalenders egna händelser tas som de är.
        linked: Bokningarna du gjort i en kalender sedan förra anropet:
            {"source": "google", "ids": {bokningens id: händelsens id där}}. Resultatets
            `to_calendar` listar de bokningar skrivna på plattan som ingen kalender har;
            gör dem bara när användaren ber om det, och anropa sedan igen med `linked`.
    """
    import dataclasses

    from rmink.planner import sync
    from rmink.planner import workflow as planner
    from rmink.planner.read import read_planner as read

    reading = read(_planner_notebook(notebook, via))
    made, path = planner.finish(reading, texts, Path(output_folder), events=events, linked=linked)
    result = {
        "path": str(path),
        "reading": str(Path(output_folder) / planner.READING),
        "name": planner.revision_title(made),
        "bookings": len(made.bookings),
        "tasks": len(made.tasks),
        "unclear": [{"id": u.id, "what": u.what, "why": u.why} for u in reading.unclear],
        "notes": reading.notes,
        "to_calendar": sync.outgoing(made),
    }
    if reading.taken:
        result["taken"] = dataclasses.asdict(reading.taken)
    if send:
        result["sent_as"], result["earlier_revisions_left"] = planner.send(
            made, path, planner.way(via)
        )
    return result


@server.tool()
def create_sigurd_binder(
    model_path: str,
    output_path: str,
    name: str | None = None,
    device: str = "rm2",
    send: bool = False,
    via: str | None = None,
    allow_cloud: bool = False,
) -> dict:
    """Gör en länkad pärm av en arkitekturmodell ur Sigurd (JSON, sparad med ⌘S).

    Pärmen har Start, Vyer, Typer och relationstyper, en sida per nod, A–Ö, Taggar och
    Status, med flikar i högerkanten. En nods sida visar vad den hänger ihop med och har en
    rad per relation som leder till noden i andra änden. En vy större än sidan får en
    översikt och en sida per del.

    Modeller är ofta kunders: pärmen skickas över kabeln eller till en mapp, och till
    reMarkables moln bara med allow_cloud.

    Args:
        model_path: Sigurd-filen.
        output_path: Var pärmen skrivs: .rmdoc för plattan, .pdf för att titta.
        name: Pärmens namn på plattan; annars modellens titel.
        device: rm2, pure eller pro.
        send: Lägg pärmen i rmink/Sigurd/<namn>/ på plattan.
        via: usb eller folder:PATH; annars den väg som används.
        allow_cloud: Tillåt reMarkables moln.
    """
    from rmink.sigurd import workflow as sigurd
    from rmink.sigurd.load import load

    model = load(model_path)
    title = name or model.title
    way = sigurd.way(via, allow_cloud) if send else None
    revision = sigurd.next_revision(way, title) if way else 1
    path, binder = sigurd.build_revision(
        model, Path(output_path), get_device(device), title, revision
    )
    result = {
        "path": str(path),
        "name": sigurd.revision_title(title, revision),
        "pages": len(binder.layout.pages),
        "nodes": len(model.nodes),
        "relations": len(model.links),
        "views": len(model.views),
        "notes": model.notes,
    }
    if way:
        result["sent_as"], result["earlier_revisions_left"] = sigurd.send(binder, path, way)
    return result


def _plugin_tools() -> list[str]:
    """Let each ``rmink.mcp_tools`` plugin add its tools; returns those that did."""
    from rmink import plugins

    added = []
    for name, register in plugins.load_all("rmink.mcp_tools").items():
        try:
            register(server)
            added.append(name)
        except Exception as e:  # a plugin must never stop the server
            log.warning("tillägget %r kunde inte lägga till sina verktyg: %s", name, e)
    return added


def main() -> None:
    _plugin_tools()
    server.run()


if __name__ == "__main__":
    main()
