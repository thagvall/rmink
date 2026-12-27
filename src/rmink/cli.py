"""Command line interface: ``rmink convert|preview|inspect|devices|calibrate|mcp``, the
``rmink cloud`` group, and ``rmink handritning|draw`` for turning hand drawings into
clean drawings."""

from __future__ import annotations

import json
import logging
import os
import zipfile
from pathlib import Path
from typing import Annotated

import typer

from rmink import _svenska, api
from rmink.devices import all_devices
from rmink.geometry.transform import Fit
from rmink.options import ConvertOptions, FillMode, Mode, PenChoice, Shading
from rmink.support import support_url

_svenska.install()

app = typer.Typer(
    help="Omvandla bilder, foton, SVG och PDF till riktigt, redigerbart reMarkable-bläck.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def _root(
    via: Annotated[
        str | None,
        typer.Option(
            "--via",
            help=(
                "Var anteckningsböcker lämnas och hämtas: cloud, usb, folder:PATH eller ett "
                "tilläggs NAME:ARG (standard: det som `rmink transport use` sparade, annars molnet)"
            ),
        ),
    ] = None,
) -> None:
    if via:
        os.environ["RMINK_TRANSPORT"] = via


Inputs = Annotated[list[Path], typer.Argument(help="PDF-, SVG- eller bildfiler", exists=True)]
Device = Annotated[str, typer.Option("--device", "-d", help="rm2 | pure | pro | move")]
ModeOpt = Annotated[Mode, typer.Option(help="Hur bläcket tas fram")]
Colors = Annotated[str, typer.Option(help="auto | mono | antal färggrupper")]
PenOpt = Annotated[PenChoice, typer.Option(help="Plattans penna för strecken")]
Width = Annotated[float, typer.Option(help="Pennbredd för kontur och skraffering, i plattans px")]
FillOpt = Annotated[FillMode, typer.Option(help="Hur fyllda ytor ritas")]
ShadingOpt = Annotated[Shading, typer.Option(help="Gråtoner för foton och bilder")]
Density = Annotated[float, typer.Option(help="Skuggningens täthet (1 = normal)")]
Contrast = Annotated[float, typer.Option(help="Skuggningens kontrast (1 = normal)")]
FitOpt = Annotated[
    Fit,
    typer.Option(
        help=("page: passa in på sidan | width: passa in på bredden | none: verklig storlek")
    ),
]
Margin = Annotated[float, typer.Option(help="Sidmarginal i mm")]
Threshold = Annotated[str, typer.Option(help="auto eller 0-255, gränsen för bläck i bilder")]
Simplify = Annotated[float, typer.Option(help="Tolerans för förenkling, i plattans px")]
ThickPx = Annotated[float, typer.Option(help="Bläck i en bild som är bredare än så får kontur")]
MaxPoints = Annotated[int, typer.Option(help="Högsta antal punkter per sida")]
Pages = Annotated[str | None, typer.Option(help="Sidor i en PDF, t.ex. 1-3,7")]
Seed = Annotated[int | None, typer.Option(help="Förutsägbara UUID:er (för tester)")]
Verbose = Annotated[bool, typer.Option("--verbose", "-v")]


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING, format="%(levelname)s %(message)s"
    )


def _options(**kw) -> ConvertOptions:
    return ConvertOptions(**{k: v for k, v in kw.items() if v is not None})


def _with_recipe(opts: ConvertOptions, key: str) -> ConvertOptions:
    """``opts`` with the recipe's settings where the command line left the default."""
    from rmink import recipes

    given = opts.model_dump(exclude_defaults=True)
    return ConvertOptions(**{**opts.model_dump(), **recipes.get(key).options, **given})


@app.command()
def convert(
    inputs: Inputs,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    name: Annotated[str | None, typer.Option(help="Anteckningsbokens namn på plattan")] = None,
    device: Device = "rm2",
    mode: ModeOpt = Mode.auto,
    colors: Colors = "auto",
    pen: PenOpt = PenChoice.fineliner,
    width: Width = 2.0,
    fill: FillOpt = FillMode.hatch,
    shading: ShadingOpt = Shading.none,
    shade_density: Density = 1.0,
    shade_contrast: Contrast = 1.0,
    fit: FitOpt = Fit.page,
    margin: Margin = 5.0,
    threshold: Threshold = "auto",
    simplify: Simplify = 0.6,
    thick_px: ThickPx = 9.0,
    max_points: MaxPoints = 150_000,
    pages: Pages = None,
    recipe: Annotated[
        str | None,
        typer.Option(
            help=(
                "En namngiven uppsättning inställningar (se `rmink recipes`); alternativ du anger "
                "bredvid gäller före"
            )
        ),
    ] = None,  # fmt: skip
    preview: Annotated[
        Path | None, typer.Option(help=("Skriv också en förhandsbild som PNG"))
    ] = None,
    compress: Annotated[bool, typer.Option(help="Komprimera arkivet")] = False,
    seed: Seed = None,
    verbose: Verbose = False,
) -> None:
    """Omvandla filer till en .rmdoc-anteckningsbok (en sida per bild eller PDF-sida)."""
    _setup_logging(verbose)
    opts = _options(
        device=device, mode=mode, colors=colors, pen=pen, width=width, fill=fill, shading=shading,
        shade_density=shade_density, shade_contrast=shade_contrast, fit=fit, margin_mm=margin,
        threshold=threshold, simplify=simplify, thick_px=thick_px,
        max_points=max_points, pages=pages, name=name, compress=compress, seed=seed,
    )  # fmt: skip
    if recipe:
        try:
            opts = _with_recipe(opts, recipe)
        except ValueError as e:
            typer.secho(str(e), fg="red", err=True)
            raise typer.Exit(1) from e
    try:
        result = api.convert(inputs, output, opts, preview=preview)
    except (ValueError, FileNotFoundError, RuntimeError) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    for w in result.warnings:
        typer.secho(f"varning: {w}", fg="yellow", err=True)
    total = sum(p.strokes for p in result.pages)
    typer.echo(
        f"{result.path}  ({len(result.pages)} sidor, {total} streck, "
        f"{result.size_bytes / 1000:.0f} kB, {result.device})"
    )
    if result.preview_path:
        typer.echo(f"förhandsbild: {result.preview_path}")


@app.command()
def preview(
    inputs: Inputs,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("preview.png"),
    device: Device = "rm2",
    mode: ModeOpt = Mode.auto,
    colors: Colors = "auto",
    pen: PenOpt = PenChoice.fineliner,
    width: Width = 2.0,
    fill: FillOpt = FillMode.hatch,
    shading: ShadingOpt = Shading.none,
    shade_density: Density = 1.0,
    shade_contrast: Contrast = 1.0,
    fit: FitOpt = Fit.page,
    threshold: Threshold = "auto",
    simplify: Simplify = 0.6,
    pages: Pages = None,
    verbose: Verbose = False,
) -> None:
    """Visa hur det omvandlade bläcket kommer att se ut, utan att skriva en anteckningsbok."""
    _setup_logging(verbose)
    opts = _options(
        device=device, mode=mode, colors=colors, pen=pen, width=width, fill=fill,
        shading=shading, shade_density=shade_density, shade_contrast=shade_contrast, fit=fit,
        threshold=threshold, simplify=simplify, pages=pages,
    )  # fmt: skip
    rendered = api.render(inputs, opts)
    api.save_preview(rendered.images, output)
    for w in rendered.warnings:
        typer.secho(f"varning: {w}", fg="yellow", err=True)
    typer.echo(str(output))


@app.command()
def inspect(path: Annotated[Path, typer.Argument(exists=True)]) -> None:
    """Visa sidor, streck, pennor och färger i en .rmdoc- eller .rm-fil."""
    typer.echo(json.dumps(api.inspect(path), indent=2))


@app.command()
def repair(
    path: Annotated[Path, typer.Argument(exists=True, help="Trasig .rmdoc / .zip")],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
) -> None:
    """Laga en anteckningsbok som packats upp och zippats om (t.ex. av Safari eller Finder)."""
    from rmink.package.rmdoc import repair_rmdoc

    stem = path.name.removesuffix(".zip").removesuffix(".rmdoc")
    dst = output or path.with_name(f"{stem}.rmdoc")
    if dst.resolve() == path.resolve():
        dst = path.with_name(f"{stem}-repaired.rmdoc")
    try:
        repair_rmdoc(path, dst)
    except (ValueError, zipfile.BadZipFile) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(str(dst))


@app.command()
def devices() -> None:
    """Lista plattorna som stöds."""
    for d in all_devices().values():
        status = "kontrollerad" if d.verified else "beta"
        colour = "färg" if d.color else "mono"
        typer.echo(f"{d.key:6} {d.name:28} {d.width}x{d.height} {d.dpi:g} dpi {colour:6} {status}")


@app.command()
def calibrate(
    device: Device = "rm2",
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("rmink-calibration.rmdoc"),
) -> None:
    """Skriv en sida med linjal; mät den på plattan för att kontrollera skalan."""
    path = api.calibration_sheet(device, output)
    typer.echo(
        f"{path}\nÖppna den på plattan: de långa strecken är 10 mm isär och kvadraten är "
        "50 mm. Om det inte stämmer, sätt ink_scale för den här plattan i "
        "~/.config/rmink/devices.toml."
    )


@app.command()
def web(
    host: Annotated[str, typer.Option(help="Nätverksgränssnitt att lyssna på")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port")] = 8765,
    open_browser: Annotated[bool, typer.Option("--open/--no-open")] = True,
) -> None:
    """Starta webbgränssnittet: släpp filer, förhandsgranska bläcket, ladda ner anteckningsboken."""
    try:
        import uvicorn

        from rmink.web import create_app
    except ImportError as e:
        typer.secho("Webbgränssnittet kräver: pip install 'rmink[web]'", fg="red", err=True)
        raise typer.Exit(1) from e
    url = f"http://{'localhost' if host in ('127.0.0.1', '0.0.0.0') else host}:{port}"
    typer.echo(f"rminks webbgränssnitt på {url}  (Ctrl+C för att stoppa)")
    if support := support_url():
        typer.echo(f"rmink är gratis. Om du har nytta av det kan du stödja det: {support}")
    if open_browser:
        import threading
        import webbrowser

        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(create_app(), host=host, port=port, log_level="warning")


def _via():
    """The transport to send and fetch with, or exit saying how to get one."""
    from rmink import cloud, transport

    try:
        via = transport.default()
    except transport.TransportError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    if via is None:
        typer.secho(
            f"fel: rmink är inte anslutet till reMarkable Cloud; kör: rmink cloud connect KOD "
            f"({cloud.CONNECT_URL}), eller arbeta från en mapp: rmink transport use folder:PATH",
            fg="red", err=True,
        )  # fmt: skip
        raise typer.Exit(1)
    return via


cloud_app = typer.Typer(
    help=("reMarkable Cloud: anslut, lista, hämta och ladda upp anteckningsböcker.")
)
app.add_typer(cloud_app, name="cloud")


def _token() -> str:
    from rmink import cloud

    token = cloud.load_token()
    if not token:
        typer.secho(f"Inte ansluten; kör: rmink cloud connect KOD ({cloud.CONNECT_URL})",
                    fg="red", err=True)  # fmt: skip
        raise typer.Exit(1)
    return token


@cloud_app.command("connect")
def cloud_connect(
    code: Annotated[str, typer.Argument(help="Engångskod från my.remarkable.com")],
) -> None:
    """Anslut till ditt reMarkable Cloud och kom ihåg anslutningen."""
    from rmink import cloud

    typer.echo(f"Ansluten; nyckeln är sparad i {cloud.save_token(cloud.connect(code))}")


@cloud_app.command("ls")
def cloud_ls(path: Annotated[str, typer.Argument()] = "/") -> None:
    """Lista dokument och mappar."""
    from rmink import cloud

    for e in cloud.ls(_token(), path):
        typer.echo(f"{'[d]' if e.folder else '   '} {e.name}")


@cloud_app.command("get")
def cloud_get(
    path: Annotated[str, typer.Argument(help='Dokumentets sökväg, t.ex. "/Altan"')],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
) -> None:
    """Hämta en anteckningsbok som .rmdoc."""
    from rmink import cloud

    dst = output or Path(f"{path.rstrip('/').rsplit('/', 1)[-1]}.rmdoc")
    dst.write_bytes(cloud.get(_token(), path))
    typer.echo(str(dst))


@cloud_app.command("put")
def cloud_put(path: Annotated[Path, typer.Argument(exists=True)]) -> None:
    """Ladda upp en .rmdoc till roten av ditt moln."""
    from rmink import cloud

    typer.echo(f"Skickad som {cloud.put(path, _token())!r}")


@app.command("handritning")
@app.command("sketch", hidden=True)  # the command's name before 2.31.1
def sketch(
    document: Annotated[
        str, typer.Argument(help=('Lokal .rmdoc eller sökväg i molnet som "/Altan"'))
    ],
    page: Annotated[int, typer.Option(help="Sidnummer, från 1")] = 1,
    device: Device = "rm2",
    since: Annotated[str | None, typer.Option(help="Sparad ritning: bara nyare streck")] = None,
    overlay: Annotated[
        Path | None, typer.Option(help=("Skriv de numrerade grupperna som PNG"))
    ] = None,
) -> None:
    """Läs en handritad sida som numrerade streckgrupper med anpassade former (JSON)."""
    from rmink.devices import get_device
    from rmink.drawing import workflow

    dev = get_device(device)
    since_d = workflow.load_drawing(since) if since else None
    sk = workflow.read_sketch(document, page, dev, since_d)
    if overlay:
        overlay.write_bytes(sk.overlay_png(dev))
    typer.echo(json.dumps(sk.summary(), indent=2))


@app.command()
def draw(
    drawing: Annotated[Path, typer.Argument(exists=True, help="Drawing-JSON")],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    svg: Annotated[Path | None, typer.Option(help="Skriv också den digitala sidan som SVG")] = None,
    rectify: Annotated[bool, typer.Option("--rectify/--no-rectify")] = True,
    send: Annotated[bool, typer.Option(help="Ladda upp till reMarkable Cloud")] = False,
) -> None:
    """Rita en Drawing-JSON som en digital revision, anteckningsboken "<name> r<NN>"; --send
    lägger den i rmink/<name>/ i ditt moln.
    """
    from rmink.devices import get_device
    from rmink.drawing import workflow
    from rmink.drawing.render import page_svg, render_drawing

    d = workflow.drawing_from_json(drawing.read_text(encoding="utf-8"))
    if rectify:
        d = workflow.rectify(d)
    sketch_page = None
    if d.sketch.document:
        doc = workflow.open_document(d.sketch.document, get_device(d.sketch.device))
        if 1 <= d.sketch.page <= len(doc.pages):
            sketch_page = doc.pages[d.sketch.page - 1]
    out = output or drawing.with_name(f"{workflow.revision_title(d)}.rmdoc")
    rev = workflow.build_revision(d, out, sketch_page)
    if svg:
        dev = get_device(d.sketch.device)
        svg.write_text(page_svg(render_drawing(rev.drawing, dev), dev), encoding="utf-8")
    for row in workflow.check_dimensions(rev.drawing)["dimensions"]:
        if not row["consistent"]:
            msg = f"{row['id']} {row['text']!r} är ritad {row['deviation_pct']:+}% från skalan"
            typer.secho(f"varning: {msg}", fg="yellow", err=True)
    typer.echo(str(rev.path))
    if send:
        typer.echo(f"Skickad som {workflow.send_revision(rev, _via())!r}")


@app.command(name="round")
def round_(
    document: Annotated[
        str,
        typer.Argument(
            help=(
                'En ritnings namn ("Altan": dess senaste revision), en sökväg i molnet som '
                '"/rmink/Garage", eller en lokal .rmdoc'
            )
        ),
    ],
    device: Device = "rm2",
    effort: Annotated[str, typer.Option(help="low | medium | high | xhigh | max")] = "medium",
    send: Annotated[bool, typer.Option("--send/--no-send", help="Ladda upp revisionen")] = True,
    note: Annotated[
        str, typer.Option(help="En instruktion för varvet, som om den skrivits på plattan")
    ] = "",
) -> None:
    """Kör ett revisionsvarv med Claude (kräver ANTHROPIC_API_KEY och rmink[rounds]).
    Text som skrivits eller dikterats i anteckningsboken, eller i en anteckning bredvid, läses
    som instruktioner.
    """
    try:
        from rmink.drawing.agent import RoundError, run_round
    except ImportError as e:
        typer.secho("Varv kräver: pip install 'rmink[rounds]'", fg="red", err=True)
        raise typer.Exit(1) from e
    from rmink.drawing.store import default_store

    try:
        r = run_round(document, device, default_store(), effort=effort, send=send, note=note)
    except RoundError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    where = f"skickad som {r.sent_as!r}" if r.sent_as else "inte skickad"
    cost = r.usage["usd"]
    typer.echo(f"{r.drawing} r{r.revision:02d} ({where}) på {r.seconds:.0f} s, cirka {cost} USD")
    typer.echo(r.summary)
    for q in r.open_questions:
        typer.echo(f"  ? {q}")


@app.command()
def upgrade(
    name: Annotated[str, typer.Argument(help="En sparad ritning, t.ex. Garage")],
) -> None:
    """Flytta en ritning gjord före 2.13 till rmink/Bygg/ och skicka den igen ritad på
    dagens sätt: förstorad till sidan, tre svarsrader per anmärkning.
    """
    from rmink import cloud
    from rmink.drawing import workflow

    try:
        d = workflow.load_drawing(name)
    except FileNotFoundError as e:
        raise typer.BadParameter(str(e)) from e
    try:
        sent_as = workflow.upgrade(d, _via())
    except cloud.CloudError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{d.name}: skickad som {sent_as!r}")


@app.command("store-push")
def store_push(
    url: Annotated[str, typer.Option(help="rminks webbplats")] = "https://rmink.vercel.app",
    secret: Annotated[
        str, typer.Option(prompt=True, hide_input=True, envvar="RMINK_ROUNDS_SECRET")
    ] = "",
) -> None:
    """Kopiera ritningarna och arbetsböckerna som sparats på den här datorn till webbplatsens
    databas, så att /rounds visar dem. Webbplatsen behåller en nyare revision den redan har.
    """
    import httpx

    from rmink.drawing.store import FileStore

    local = FileStore()
    body = {"drawings": local.everything(), "links": local.links()}
    r = httpx.post(
        url.rstrip("/") + "/api/rounds/import",
        json=body,
        headers={"X-Rmink-Secret": secret},
        timeout=120,
    )
    if r.status_code != 200:
        typer.secho(f"fel: {r.status_code} {r.text}", fg="red", err=True)
        raise typer.Exit(1)
    added = r.json()["added"]
    typer.echo(
        f"Lade till {len(added)}: {', '.join(added) or '-'} ({len(body['links'])} länkar skickade)"
    )


workbook_app = typer.Typer(
    help="Arbetsböcker: en länkad PDF med svarsrutor; handskrivna svar blir text."
)
app.add_typer(workbook_app, name="workbook")


def _print_round(r) -> None:
    where = f"skickad som {r.sent_as!r}" if r.sent_as else "inte skickad"
    cost = r.usage.get("usd", 0)
    typer.echo(f"{r.drawing} r{r.revision:02d} ({where}) på {r.seconds:.0f} s, cirka {cost} USD")
    typer.echo(r.summary)
    for q in r.open_questions:
        typer.echo(f"  ? {q}")


@workbook_app.command("new")
def workbook_new(
    topic: Annotated[
        str,
        typer.Argument(help=('Vad den handlar om, t.ex. "Bråk för åk 5"; med --group, önskemål')),
    ] = "",
    name: Annotated[str | None, typer.Option(help="Mappnamn på plattan")] = None,
    group: Annotated[
        str | None, typer.Option(help="Grupp i rmink skola, t.ex. brak-division (se: catalog)")
    ] = None,
    topic_id: Annotated[
        str | None, typer.Option(help="Gruppens moment, t.ex. forlanga-forkorta")
    ] = None,
    grade: Annotated[int | None, typer.Option(min=1, max=9, help="Årskurs, 1-9")] = None,
    mode: Annotated[
        str, typer.Option(help="practice: facit dolt från början; test: efter rättning")
    ] = "practice",
    device: Device = "rm2",
    effort: Annotated[str, typer.Option(help="low | medium | high | xhigh | max")] = "medium",
    send: Annotated[bool, typer.Option("--send/--no-send", help="Ladda upp den")] = True,
) -> None:
    """Låt Claude skriva en arbetsbok och lägg den i rmink/<name>/, eller i
    rmink/Skola/<grupp>/<name>/ med --group (kräver ANTHROPIC_API_KEY).
    """
    if mode not in ("practice", "test"):
        raise typer.BadParameter("--mode är practice eller test")
    if not group and len(topic.strip()) < 3:
        raise typer.BadParameter("Ange vad den handlar om, eller välj en --group")
    try:
        from rmink.workbook.agent import RoundError, create_workbook
    except ImportError as e:
        typer.secho("Arbetsböcker kräver: pip install 'rmink[rounds]'", fg="red", err=True)
        raise typer.Exit(1) from e
    from rmink.drawing.store import default_store

    try:
        r = create_workbook(
            topic,
            device,
            default_store(),
            name=name,
            effort=effort,
            send=send,
            mode=mode,
            group=group,
            topic_id=topic_id,
            grade=grade,
        )
    except RoundError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    _print_round(r)


@workbook_app.command("catalog")
def workbook_catalog() -> None:
    """Lista grupperna och momenten i rmink skola som en arbetsbok kan skrivas för."""
    from rmink.workbook import catalog

    for g in catalog.load():
        typer.echo(f"{g.id}: {g.title} ({g.area})")
        for t in g.topic:
            grades = f"åk {t.grades[0]}-{t.grades[-1]}" if t.grades else ""
            typer.echo(f"  {t.id:28} {t.title}  {grades}")


@workbook_app.command("move")
def workbook_move(
    name: Annotated[str, typer.Argument(help="Arbetsboken, t.ex. Bråktest")],
    group: Annotated[
        str, typer.Option(help="Grupp i rmink skola, t.ex. procent eller Matematik/Geometri")
    ],
) -> None:
    """Flytta en arbetsbok, med sina tidigare revisioner, till rmink/Skola/<grupp>/."""
    from rmink import cloud
    from rmink.drawing.store import default_store
    from rmink.workbook import catalog, workflow

    store = default_store()
    wb = store.load_workbook(name)
    if wb is None:
        raise typer.BadParameter(f'Det finns ingen sparad arbetsbok "{name}"')
    try:
        title = catalog.group_path(group)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e
    via = _via()
    try:
        folder = workflow.move_to_group(wb, catalog.AREA, title, via, store)
    except cloud.CloudError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{wb.name} ligger i {folder}")


@workbook_app.command("relayout")
def workbook_relayout(
    name: Annotated[str, typer.Argument(help="Arbetsboken, t.ex. Bråktest")],
) -> None:
    """Skicka en arbetsbok igen i dagens layout (fri från plattans verktygsfält) som nästa
    revision. Kör ett varv först om du har skrivit i den sedan det senaste.
    """
    from rmink import cloud
    from rmink.drawing.store import default_store
    from rmink.workbook import workflow
    from rmink.workbook.model import LAYOUT

    store = default_store()
    wb = store.load_workbook(name)
    if wb is None:
        raise typer.BadParameter(f'Det finns ingen sparad arbetsbok "{name}"')
    if wb.layout >= LAYOUT:
        typer.echo(f"{wb.name} har redan dagens layout")
        return
    via = _via()
    try:
        sent_as = workflow.relayout(wb, via, store)
    except cloud.CloudError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{wb.name}: skickad som {sent_as!r}")


@workbook_app.command("round")
def workbook_round(
    document: Annotated[
        str,
        typer.Argument(
            help=(
                'En arbetsboks namn ("Bråk": dess senaste revision), en sökväg i molnet eller en '
                ".rmdoc"
            )
        ),
    ],
    ink: Annotated[
        str, typer.Option(help="remove: ta bort den lästa handstilen; keep: göm den i ett lager")
    ] = "remove",
    effort: Annotated[str, typer.Option(help="low | medium | high | xhigh | max")] = "medium",
    send: Annotated[bool, typer.Option("--send/--no-send", help="Ladda upp revisionen")] = True,
) -> None:
    """Läs de handskrivna svaren och skicka nästa revision med dem som text."""
    if ink not in ("remove", "keep"):
        raise typer.BadParameter("--ink är remove eller keep")
    try:
        from rmink.workbook.agent import RoundError, run_round
    except ImportError as e:
        typer.secho("Arbetsböcker kräver: pip install 'rmink[rounds]'", fg="red", err=True)
        raise typer.Exit(1) from e
    from rmink.drawing.store import default_store

    try:
        r = run_round(document, None, default_store(), ink=ink, effort=effort, send=send)
    except RoundError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    _print_round(r)


form_app = typer.Typer(
    help=(
        "Formulär att besvara med pennan: skalor, en matris, en radar, en tidslinje. Platsen för en"
        " markering är svaret."
    )
)
app.add_typer(form_app, name="form")

AiDoctor = Annotated[
    Path | None,
    typer.Option(
        "--ai-doctor", help=("ai-doctor-mappen; eller $RMINK_AI_DOCTOR, eller inställningarna")
    ),
]


def _form_out(form, output: Path | None, device: str, send: bool) -> None:
    from rmink.devices import get_device
    from rmink.forms import workflow

    out = output or Path(f"{workflow.revision_title(form)}.rmdoc")
    try:
        path = workflow.build_revision(form, out, get_device(device))
        typer.echo(f"{path} ({len(form.sections)} avsnitt, {len(form.blocks())} block)")
        if send:
            typer.echo(f"Skickad som {workflow.send(form, path, _via())!r}")
    except (workflow.FormError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


def _transport_error():
    from rmink.transport import TransportError

    return TransportError


@form_app.command("catalog")
def form_catalog(
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    send: Annotated[bool, typer.Option(help="Skicka till rmink/Konsult/ på plattan")] = False,
) -> None:
    """Metodkatalogen: alla sätt att fråga, vart och ett med ett exempel och en kopia att prova."""
    from rmink.forms import catalog

    _form_out(catalog.catalogue(), output, device, send)


@form_app.command("new")
def form_new(
    client: Annotated[str, typer.Argument(help="Kundens mappnamn i ai-doctor")] = "",
    area: Annotated[
        str,
        typer.Argument(help=("Ett diagnostikområde att fråga om: saljpipeline, kundnojdhet, ...")),
    ] = "",
    ai_doctor: AiDoctor = None,
    example: Annotated[bool, typer.Option(help="En påhittad kund i stället")] = False,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    send: Annotated[
        bool, typer.Option(help="Skicka till rmink/Konsult/<kund>/; aldrig genom molnet")
    ] = False,
) -> None:
    """En kunds intervjuformulär, med branschens referensvärden och områdets frågor
    från ai-doctor.
    """
    from rmink.forms import aidoctor, catalog, workflow

    try:
        if example:
            form = catalog.example()
        elif client:
            form = aidoctor.interview(workflow.ai_doctor_root(ai_doctor), client, area)
        else:
            raise workflow.FormError("Ange en kund, eller --example för en påhittad.")
    except workflow.FormError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    _form_out(form, output, device, send)


@form_app.command("reference")
def form_reference(
    part: Annotated[str, typer.Option(help="branscher, metod eller kunder")] = "branscher",
    ai_doctor: AiDoctor = None,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    send: Annotated[
        bool, typer.Option(help="Skicka till rmink/Konsult/; aldrig genom molnet")
    ] = False,
) -> None:
    """ai-doctors material att slå i: branschernas referensvärden på skalor (branscher),
    metodfilerna som dispositioner (metod), eller kundmapparna räknade (kunder).
    """
    from rmink.forms import aidoctor, workflow

    try:
        parts = {
            "branscher": aidoctor.reference,
            "metod": aidoctor.method,
            "kunder": aidoctor.clients,
        }
        if part not in parts:
            raise workflow.FormError("--part är branscher, metod eller kunder.")
        form = parts[part](workflow.ai_doctor_root(ai_doctor))
    except workflow.FormError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    _form_out(form, output, device, send)


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


@form_app.command("read")
def form_read(
    notebook: Annotated[
        str,
        typer.Argument(help="En .rmdoc, anteckningsbokens sökväg på plattan, eller en kunds namn"),
    ],
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Mapp för läsningen")
    ] = None,
    texts: Annotated[
        Path | None,
        typer.Option(exists=True, help="JSON med den lästa handstilen: {id: text}"),
    ] = None,
    send: Annotated[bool, typer.Option(help="Skicka nästa revision till plattan")] = False,
) -> None:
    """Läs det som markerats på ett formulär och skriv nästa revision, med svaren inritade.

    Markeringar läses utan modell. Det som skrivits för hand sparas som bilder; läs dem,
    lägg texterna i en JSON-fil och kör igen med --texts.
    """
    import json

    from rmink.forms import workflow
    from rmink.forms.read import read_form

    try:
        local = Path(notebook)
        if not local.is_file() and "/" not in notebook:
            notebook = workflow.latest(_via(), notebook)
        reading = read_form(_notebook(notebook))
        out = output or Path("konsult") / reading.form.name
        given = json.loads(texts.read_text("utf-8")) if texts else None
        form, path = workflow.finish(reading, given, out)
    except (ValueError, workflow.FormError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    count = _count(len(reading.values), "värde läst", "värden lästa")
    typer.echo(f"{reading.name or notebook}: {count}")
    labels = reading.form.labels()
    for key, value in reading.values.items():
        base = key.removesuffix(":nu").removesuffix(":mal")
        typer.echo(f"  {key} = {value}  ({labels.get(key) or labels.get(base, '')})")
    for w in reading.written:
        typer.echo(
            f"  skrivet: {w.id} ({w.what})"
            + (" = " + given[w.id] if given and w.id in given else "")
        )
    for u in reading.unclear:
        typer.secho(f"  otydligt: {u.id} ({u.what}): {u.why}", fg="yellow")
    for note in reading.notes:
        typer.secho(f"  obs: {note}", fg="yellow")
    if reading.added_pages:
        added = _count(reading.added_pages, "sida", "sidor")
        typer.secho(f"  obs: {added} som lagts till på plattan läses inte", fg="yellow")
    typer.echo(f"{out / workflow.READING}")
    typer.echo(f"{path}")
    if send:
        try:
            typer.echo(f"Skickad som {workflow.send(form, path, _via())!r}")
        except (workflow.FormError, _transport_error()) as e:
            typer.secho(f"fel: {e}", fg="red", err=True)
            raise typer.Exit(1) from e


@form_app.command("save")
def form_save(
    reading: Annotated[Path, typer.Argument(help="Mappen eller lasning.json från form read")],
    ai_doctor: AiDoctor = None,
    replace: Annotated[bool, typer.Option(help="Skriv över en befintlig svar_<omrade>.md")] = False,
) -> None:
    """Skriv ett formulärs svar till kundens mapp i ai-doctor."""
    from rmink.forms import aidoctor, workflow

    try:
        form = workflow.saved_form(reading)
        files = aidoctor.save(workflow.ai_doctor_root(ai_doctor), form, replace)
    except workflow.FormError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    for f in files:
        typer.echo(str(f))


@form_app.command("selftest")
def form_selftest(device: Device = "rm2") -> None:
    """Rita kända värden som bläck på katalogen och läs tillbaka dem, utan platta."""
    from rmink.forms.selftest import run

    rows = run(device)
    wrong = [r for r in rows if not r[3]]
    for key, drawn, read, _ in wrong:
        typer.secho(f"  {key}: ritade {drawn}, läste {read}", fg="red")
    typer.echo(f"{len(rows) - len(wrong)} av {len(rows)} värden lästes tillbaka som de ritades")
    if wrong:
        raise typer.Exit(1)


planner_app = typer.Typer(
    help="Kalender: års-, månads-, vecko- och dagsidor att boka och bocka av i med pennan.",
    no_args_is_help=True,
)
app.add_typer(planner_app, name="planner")

Via = Annotated[
    str | None,
    typer.Option("--via", help="usb, cloud eller folder:PATH; annars den väg som används"),
]


beredskap_app = typer.Typer(
    help="Beredskap: samordnarens pärm för en trygghetspunkt, med hushåll, behov, lager och karta.",
    no_args_is_help=True,
)
app.add_typer(beredskap_app, name="beredskap")


@beredskap_app.command("ny")
def beredskap_ny(
    data: Annotated[
        Path | None,
        typer.Option("--data", help="TOML-fil med trygghetspunkten; utan den byggs exemplet"),
    ] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .pdf")] = None,
    device: Device = "rm2",
) -> None:
    """Pärmen som PDF: Läget, Hushåll och hushållskort, Behov, Matchning, Lager, Inventering,
    Karta och Kvitto, länkade till varandra med flikar i högerkanten.

    Filen skrivs bara på datorn. Pärmen innehåller personuppgifter och skickas aldrig via
    reMarkables moln.
    """
    from rmink.beredskap.build import build_pdf
    from rmink.beredskap.load import BeredskapError, load
    from rmink.devices import get_device

    try:
        parm = load(data)
        pdf = build_pdf(parm, get_device(device))
    except (BeredskapError, ValueError) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out = output or Path(f"{parm.tp.namn} r{parm.revision:02d}.pdf")
    out.write_bytes(pdf)
    typer.echo(f"{out} ({len(parm.layout.pages)} sidor)")


@beredskap_app.command("katalog")
def beredskap_katalog(
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .pdf")] = None,
    device: Device = "rm2",
    omrade: Annotated[
        str | None,
        typer.Option("--omrade", help="Bara ett produktområde, till exempel Vatten"),
    ] = None,
    data: Annotated[
        Path | None,
        typer.Option("--data", help="TOML-fil med egna artiklar; utan den används rminks katalog"),
    ] = None,
) -> None:
    """Artikelkatalogen som PDF: en bild av varje sak med namn, kategorier, vad den är till
    för, riktmärke, förvaring och vad man ska tänka på.

    Varje artikel har rutor för Har, Vill ha och Antal. Filen skrivs bara på datorn.
    """
    from rmink.beredskap import katalog as kat
    from rmink.beredskap.load import BeredskapError
    from rmink.devices import get_device

    try:
        katalog = kat.load(data, omrade)
        pdf = kat.build_pdf(katalog, get_device(device))
    except (BeredskapError, ValueError) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out = output or Path(f"{katalog.namn} r{katalog.revision:02d}.pdf")
    out.write_bytes(pdf)
    typer.echo(f"{out} ({len(katalog.layout.pages)} sidor, {len(katalog.artiklar)} artiklar)")


konst_app = typer.Typer(
    help="Konst: en 3D-modell ritad från många vinklar, som pennstreck att ändra i.",
    no_args_is_help=True,
)
app.add_typer(konst_app, name="konst")


def _konst(
    book, output, modeller, modell, device, send, via, pdf, poser=None, person=None, personer=None
):
    import pymupdf

    from rmink import cloud, transport
    from rmink.devices import get_device
    from rmink.konst import bok, examples, poses
    from rmink.konst.modell import load_model

    try:
        root = modeller or examples() / "modeller"
        if callable(book):  # the book of poses is made from the figures
            loaded, data = bok.figurer(root, poses(poser or "poser"), person, personer)
            book = book(data)
        else:
            files = {"huvud": modell or root / "huvud.obj", "plan": root / "planhuvud.obj"}
            needed = {s.modell for s in book.sidor if s.modell}
            loaded = {key: load_model(files.get(key, root / f"{key}.obj")) for key in needed}
            if missing := bok.without_missing(book, loaded):
                typer.secho(
                    f"obs: utan {', '.join(missing)}: ingen .toml bredvid modellen säger var de "
                    "delarna sitter. Se docs/konst.md.",
                    fg="yellow",
                    err=True,
                )
        way = None
        if send:
            way = transport.open(via) if via else transport.default()
            if way is None:
                raise ValueError("Ingen väg till plattan är vald. Ange --via.")
            book.revision = bok.next_revision(way, book.name)
        out = output or Path(f"{bok.revision_title(book)}.rmdoc")
        path, pages = bok.write(book, loaded, out, get_device(device))
        views = sum(1 for p in pages if p.strokes)
        typer.echo(f"{path} ({len(pages)} sidor, {views} vyer som pennstreck)")
        if pdf:
            fixed, ink, _ = bok.build(book, loaded, get_device(device))
            doc = pymupdf.open(stream=fixed)
            scale = 72 / get_device(device).dpi
            for page, strokes in zip(doc, ink, strict=True):
                for s in strokes:
                    if s.layer == "Hjälplinjer":
                        continue
                    grey = 0.0
                    if s.pressures is not None:  # a pencil's tone
                        grey = 0.85 - 0.6 * float(s.pressures.mean()) / 255
                    page.draw_polyline(
                        [(x * scale, y * scale) for x, y in s.points],
                        color=(grey,) * 3,
                        width=s.width * scale,
                    )
            doc.save(path.with_suffix(".pdf"), garbage=3, deflate=True)
            typer.echo(f"{path.with_suffix('.pdf')} (för att titta på datorn)")
        if way:
            sent, left = bok.send(book, path, way)
            typer.echo(f"Skickad: {sent}")
            for old in left:
                typer.secho(f"obs: {old} ligger kvar på plattan.", fg="yellow", err=True)
    except (ValueError, OSError, cloud.CloudError, transport.TransportError) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


_KonstOut = Annotated[Path | None, typer.Option("--output", "-o", help="Utfil (.rmdoc)")]
_KonstModeller = Annotated[
    Path | None, typer.Option("--modeller", help="Mappen med huvud.obj och planhuvud.obj")
]
_KonstModell = Annotated[
    Path | None,
    typer.Option("--modell", help="En egen 3D-modell (.obj) i stället för huvudet", exists=True),
]
_KonstSend = Annotated[bool, typer.Option("--send", help="Lägg boken i rmink/Konst på plattan")]
_KonstPdf = Annotated[
    bool, typer.Option("--pdf", help="Skriv också en PDF med strecken, att titta på")
]


@konst_app.command("prov")
def konst_prov(
    output: _KonstOut = None,
    modeller: _KonstModeller = None,
    modell: _KonstModell = None,
    device: Device = "rm2",
    send: _KonstSend = False,
    via: Via = None,
    pdf: _KonstPdf = False,
) -> None:
    """Ett provark: samma huvud i olika stilar och pennor, planhuvudet och närbilder,
    en vy per sida, för att välja hur arbetsboken ska se ut."""
    from rmink.konst import bok

    _konst(bok.prov(), output, modeller, modell, device, send, via, pdf)


@konst_app.command("bok")
def konst_bok(
    output: _KonstOut = None,
    stil: Annotated[
        str, typer.Option(help="kontur | skraffering | blyerts | formlinjer")
    ] = "blyerts",
    skugga: Annotated[
        float, typer.Option(help="Hur tät skuggan är: 0 ingen, 0.6 en aning, 1.5 mycket")
    ] = 0.6,
    penna: Annotated[str, typer.Option(help="fineliner | pencil")] = "fineliner",
    vilken: Annotated[str, typer.Option("--bok", help="huvudet | kroppen | rorelser")] = "huvudet",
    modeller: _KonstModeller = None,
    modell: _KonstModell = None,
    poser: Annotated[
        Path | None,
        typer.Option(
            help="Ställningar för --bok rorelser: poser_vardag, poser_dans, djur, vaxter, "
            "faglar eller en egen fil"
        ),
    ] = None,
    person: Annotated[
        str | None,
        typer.Option(help="En person ur --personer som tar ställningarna i --bok rorelser"),
    ] = None,
    personer: Annotated[
        Path | None,
        typer.Option(help="Mappen med personer gjorda med tools/konst_manniska.py"),
    ] = None,
    device: Device = "rm2",
    send: _KonstSend = False,
    via: Via = None,
    pdf: _KonstPdf = False,
) -> None:
    """En arbetsbok: Huvudet (huvudet, planhuvudet, ögat, näsan, munnen, örat) eller
    Kroppen (en kvinnas kropp, bålen, huvudet, armen, handen, benet, foten). Varje del
    har en sida små vyer i ett rutnät av vinklar, och varje ruta öppnas i stor storlek.

    Rörelser visar kroppen i ställningar ur balett, wushu, tai chi och yoga, från alla
    håll. Med --poser poser_vardag blir det Rörelser 2: sitta, huka, gå och springa,
    hoppa och stretch. poser_dans är pardans, djur är djur, vaxter är blommor och
    växter och faglar är fåglar. Egna ställningar skrivs i en egen fil.

    Med --person och --personer tas ställningarna av en person gjord med MakeHuman
    (exempel/konst/personer.toml), med hår, i stället för av figuren; boken får
    personens namn efter sitt eget.

    Varje vy är pennstreck på lagren Konturer och Skuggor; Hjälplinjer är släckt tills
    du tänder det. Innehåll, vinkelkartor och flikar är fasta och leder mellan sidorna.
    """
    from rmscene.scene_items import Pen

    from rmink.konst import bok
    from rmink.konst.vy import Stil

    try:
        chosen = Stil(stil)
        pen = {"fineliner": Pen.FINELINER_2, "pencil": Pen.PENCIL_2}[penna]
    except (ValueError, KeyError) as e:
        typer.secho(f"fel: okänd stil eller penna: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    if vilken not in ("huvudet", "kroppen", "rorelser"):
        typer.secho(f"fel: okänd bok: {vilken}", fg="red", err=True)
        raise typer.Exit(1)
    if vilken == "rorelser":

        def made(poses):
            return bok.rorelser(poses, chosen, skugga, pen)

    else:
        made = getattr(bok, vilken)(chosen, skugga, pen)
    _konst(made, output, modeller, modell, device, send, via, pdf, poser, person, personer)


karta_app = typer.Typer(
    help="Karta: rita på den med pennan, fråga hur långt det är och få svaret som en ny karta.",
    no_args_is_help=True,
)
app.add_typer(karta_app, name="karta")

KartaNamn = Annotated[
    str | None, typer.Argument(help="Kartans namn; utan det används den som gjordes sist")
]


@karta_app.command("ny")
def karta_ny(
    name: Annotated[str, typer.Argument(help="Kartans namn på plattan")],
    kartdata: Annotated[
        Path | None,
        typer.Option(
            "--kartdata",
            help="Kartfil med OpenStreetMap-data, .pmtiles; utan den hämtas kartan runt --mitt",
        ),
    ] = None,
    mitt: Annotated[
        str | None, typer.Option("--mitt", help="Kartans mitt som LAT,LON; annars kartfilens mitt")
    ] = None,
    radie: Annotated[
        float | None,
        typer.Option("--radie", help="Km från mitten till kanten; annars hela filen, eller 2 km"),
    ] = None,
    tema: Annotated[
        str | None,
        typer.Option("--tema", help="Symbolernas betydelse: allman, trygghet eller en .toml-fil"),
    ] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    send: Annotated[
        bool, typer.Option("--send", help="Lägg den i rmink/Karta/ på plattan")
    ] = False,
    via: Via = None,
) -> None:
    """En karta att rita på: hela området, nio delar och fyra närbilder av varje.

    Utan --kartdata hämtas kartan runt --mitt en gång, från Protomaps dagliga världskarta
    av OpenStreetMap. Deras server ser då vilket område det gäller.
    """
    from rmink.drawing.workflow import safe_name
    from rmink.karta import workflow as karta

    try:
        centre = None
        if mitt:
            try:
                lat, lon = (float(v) for v in mitt.split(","))
            except ValueError as e:
                raise karta.KartaError("Ange mitten som LAT,LON, till exempel 59.33,18.02.") from e
            centre = lon, lat
        if not (kartdata or centre):
            raise karta.KartaError("Ange --mitt som LAT,LON, eller en egen kartfil med --kartdata.")
        way = karta.way(via) if send else None
        title = safe_name(name)
        if not kartdata:
            radie = radie or karta.RADIUS
            kartdata = karta.fetch_tiles(*centre, radie, lambda said: typer.echo(said, err=True))
        path = karta.new(
            name, kartdata, output or Path(f"{title}.rmdoc"), device, centre, radie, tema,
            lambda said: typer.echo(said, err=True),
        )  # fmt: skip
        typer.echo(str(path))
        if way:
            typer.echo(f"Skickad: {karta.send(path, title, way)}")
    except (karta.KartaError, ValueError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


@karta_app.command("sverige")
def karta_sverige(
    name: Annotated[str, typer.Argument(help="Kartans namn på plattan")] = "Sverige",
    tema: Annotated[
        str | None, typer.Option("--tema", help="Temat för de detaljkartor som hämtas")
    ] = None,
    kartdata: Annotated[
        Path | None, typer.Option("--kartdata", help="Egen kartfil; annars hämtas den", exists=True)
    ] = None,
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    send: Annotated[bool, typer.Option("--send", help="Lägg den i rmink/Karta på plattan")] = False,
    via: Via = None,
) -> None:
    """Sverige att bläddra ned i, till sidor som är cirka 60 km breda.

    En ring på kartan hämtar en detaljkarta över platsen när `rmink karta svara` körs.
    Kartdatan kommer från Protomaps dagliga världskarta, av OpenStreetMap, och hämtas en
    gång.
    """
    from rmink.drawing.workflow import safe_name
    from rmink.karta import workflow as karta

    try:
        way = karta.way(via) if send else None
        title = safe_name(name)
        path = karta.new_sverige(
            output or Path(f"{title}.rmdoc"), name, device, tema, kartdata, typer.echo
        )
        typer.echo(f"{path} ({path.stat().st_size / 1e6:.0f} MB)")
        if way:
            typer.echo(f"Skickad: {karta.send(path, title, way)}")
    except (karta.KartaError, ValueError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


def _print_karta(r) -> None:
    from rmink.karta.build import minutes, say
    from rmink.karta.places import layer

    if c := r.choice:
        typer.secho(f"Vald: väg {c['väg']}, {say(c['meter'])} via {', '.join(c['gator'])}",
                    fg="green")  # fmt: skip
    for a in r.answers:
        ends = " till ".join(a["namn"])
        typer.echo(f"{ends} ({a['where']})")
        if a["typ"] == "linje":
            typer.echo(f"  fågelvägen: {say(a['rakt'])}")
        for n, w in enumerate(a["vägar"], 1):
            streets = f", {', '.join(w['gator'])}" if w["gator"] else ""
            typer.echo(f"  väg {n}: {say(w['meter'])}, {minutes(w['meter'])}{streets}")
    for m in r.maps:
        typer.secho(f'Ny karta: "{m.name}". Rita på den, så får du svar där.', fg="green")
    for m in r.records:
        said = " ".join(v for v in (m["typ"], m["text"], m["betyder"], m["grad"]) if v)
        typer.echo(f"{m['nr']}. {said}: nära {m['nära']}")
        for f in m.get("närmast", ()):
            what = f"{f['platser']} platser" if f["platser"] else f["namn"]
            told = ", ".join(v for v in (say(f["meter"]), what, f["nära"]) if v)
            typer.echo(f"   {layer(f['lager']).name.lower()}: {told}")
    if r.route:
        legs = r.route["sträckor"]
        order = " - ".join(str(n) for n in [legs[0]["från"], *(leg["till"] for leg in legs)])
        typer.echo(f"Rutt: {order}, {say(r.route['meter'])}, {minutes(r.route['meter'])}")
    for note in [*r.unclear, *r.notes]:
        typer.secho(f"  obs: {note}", fg="yellow")
    if r.sent:
        typer.echo(f"Ärendet ligger på plattan: {r.sent}. Nu kan du sudda på kartan.")


@karta_app.command("svara")
def karta_svara(
    name: KartaNamn = None,
    vakta: Annotated[
        bool,
        typer.Option("--vakta", help="Fortsätt titta, och svara på allt; utan namn på alla kartor"),
    ] = False,
    kartdata: Annotated[
        Path | None, typer.Option("--kartdata", help="Kartfilen, om den har flyttats", exists=True)
    ] = None,
    texts: Annotated[
        Path | None,
        typer.Option(exists=True, help="JSON med redan läst handstil: {sida: {koder, märken}}"),
    ] = None,
    utan_claude: Annotated[
        bool, typer.Option("--utan-claude", help="Läs inte handstilen; inget lämnar datorn")
    ] = False,
    via: Via = None,
) -> None:
    """Läs allt som är ritat på kartan, och lägg det med svaret som ett eget ärende på plattan.

    Kartan är en master och ändras aldrig. Det du har ritat ligger kvar tills du suddar, och
    räknas med varje gång.

    Ett rakt streck ger fågelvägen och två vägar, en ritad väg sin längd, och kryss,
    rutor och pilar sin plats. En ring runt ett förslag på svaret är ett val. Plattan
    får flera försök när den inte svarar.

    Formerna läses här. Handstilen läses av Claude när ANTHROPIC_API_KEY är satt: då
    skickas en bild av sidan dit. Utan nyckel heter punkterna A och B.
    """
    from rmink.karta import workflow as karta

    try:
        state = karta.State.load(name)
        if kartdata:
            state.tiles = str(kartdata.resolve())
            state.save()
        way = karta.way(via)
        kw = {"use_claude": not utan_claude, "tell": typer.echo}
        if not vakta:
            given = json.loads(texts.read_text("utf-8")) if texts else None
            r = karta.look(state, way, texts=given, **kw)
            _print_karta(r)
            if r.empty and not r.notes:
                typer.echo("Inget är ritat på kartan.")
            return
        states, gone = ([state], []) if name else karta.present(way)
        if gone:
            typer.echo(f"Borttagna på plattan, vaktas inte längre: {', '.join(gone)}.")
        karta.start_lists(states, typer.echo)
        which = ", ".join(s.name for s in states)
        typer.echo(f"Vaktar {which}. Rita på kartan; avsluta med ctrl-C.")
        for r in karta.watch(states, way, **kw):
            if isinstance(r, str):
                typer.echo(r)
                continue
            if len(states) > 1:
                typer.secho(r.name, bold=True)
            _print_karta(r)
    except KeyboardInterrupt:
        typer.echo("\nSlutar vakta.")
    except (karta.KartaError, ValueError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


@karta_app.command("platser")
def karta_platser(
    mall: Annotated[
        bool, typer.Option("--mall", help="Lägg en Excel-mall i mappen, om den inte finns")
    ] = False,
) -> None:
    """Egna platser ur Excel: visa var arken ska ligga, vad som lästes och vad som är fel.

    Alla .xlsx och .csv i mappen läses varje gång en karta görs eller får ett svar.
    Innehållet stannar på datorn. RMINK_EGNA_PLATSER pekar ut en annan mapp.
    """
    from importlib.resources import files

    from rmink.karta import own

    where = own.folder()
    if mall:
        where.mkdir(parents=True, exist_ok=True)
        path = where / own.TEMPLATE
        if path.exists():
            typer.echo(f"{path} finns redan och ändrades inte.")
        else:
            data = files("rmink.karta").joinpath("data", "egna-platser.xlsx").read_bytes()
            path.write_bytes(data)
            typer.echo(f"Mallen ligger i {path}")
    sheets = own.load()
    typer.echo(f"Mapp: {where}")
    typer.echo(f"Filer: {', '.join(sheets.files) or 'inga'}")
    for said in own.describe(sheets):
        typer.echo(f"  {said}")
    for line in sheets.lines:
        km = f"{line.metres / 1000:.1f}".replace(".", ",")
        typer.echo(f"  Sträcka: {line.name}, {km} km")
    for said in sheets.wrong:
        typer.secho(f"  obs: {said}", fg="yellow")


@karta_app.command("lista")
def karta_lista(name: KartaNamn = None) -> None:
    """Kartorna som vaktas, och hur många ärenden var och en har haft."""
    from rmink.karta import workflow as karta

    try:
        states = [karta.State.load(name)] if name else karta.State.every()
    except karta.KartaError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    data = [{"karta": s.name, "ärenden": s.number, "tema": s.theme or "allman"} for s in states]
    typer.echo(json.dumps(data, ensure_ascii=False, indent=2))


sigurd_app = typer.Typer(
    help="Sigurd: en arkitekturmodell som länkad pärm, där noder, vyer och typer leder till "
    "varandra.",
    no_args_is_help=True,
)
app.add_typer(sigurd_app, name="sigurd")


@sigurd_app.command("ny")
def sigurd_ny(
    model: Annotated[
        Path, typer.Argument(help="Modellen som JSON, sparad från Sigurd med ⌘S", exists=True)
    ],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Utfil: .rmdoc för plattan eller .pdf för att titta"),
    ] = None,
    name: Annotated[
        str | None, typer.Option(help="Pärmens namn på plattan; annars modellens titel")
    ] = None,
    device: Device = "rm2",
    send: Annotated[
        bool, typer.Option("--send", help="Lägg pärmen i rmink/Sigurd/<namn>/ på plattan")
    ] = False,
    via: Via = None,
    moln: Annotated[
        bool,
        typer.Option("--moln", help="Tillåt reMarkables moln; utan flaggan går pärmen aldrig dit"),
    ] = False,
) -> None:
    """Modellen som pärm: Start, Vyer, Typer, en sida per nod, A–Ö, Taggar och Status,
    länkade till varandra med flikar i högerkanten.

    En nods sida visar vad den hänger ihop med och har en rad per relation som leder till
    noden i andra änden. En vy som är större än sidan får en översikt och en sida per del.

    Utan --send skrivs bara en fil på datorn. Med --send går pärmen över kabeln eller till
    en mapp; till reMarkables moln bara med --moln.
    """
    from rmink.devices import get_device
    from rmink.sigurd import workflow as sigurd
    from rmink.sigurd.load import SigurdError, load

    try:
        loaded = load(model)
        title = name or loaded.title
        way = sigurd.way(via, moln) if send else None
        revision = sigurd.next_revision(way, title) if way else 1
        out = output or Path(f"{sigurd.revision_title(title, revision)}.rmdoc")
        if send and out.suffix == ".pdf":
            raise SigurdError("Med --send ska utfilen vara en .rmdoc, inte en .pdf.")
        path, binder = sigurd.build_revision(loaded, out, get_device(device), title, revision)
        typer.echo(
            f"{path} ({len(binder.layout.pages)} sidor, {len(loaded.nodes)} noder, "
            f"{len(loaded.links)} relationer, {len(loaded.views)} vyer)"
        )
        for note in loaded.notes:
            typer.secho(f"obs: {note}", fg="yellow", err=True)
        if way:
            sent, left = sigurd.send(binder, path, way)
            typer.echo(f"Skickad: {sent}")
            for old in left:
                typer.secho(
                    f"obs: {old} ligger kvar; flytta eller ta bort den på plattan.",
                    fg="yellow",
                    err=True,
                )
    except SigurdError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


@planner_app.command("new")
def planner_new(
    first: Annotated[str, typer.Option("--from", help="Första månaden eller dagen: 2026-12")],
    last: Annotated[str, typer.Option("--to", help="Sista månaden eller dagen: 2027-02")],
    name: Annotated[str, typer.Option(help="Kalenderns namn på plattan")] = "Kalender",
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    send: Annotated[bool, typer.Option(help="Skicka till rmink/Kalender/ på plattan")] = False,
    via: Via = None,
) -> None:
    """En kalender för de angivna månaderna: en sida per år, månad, vecka och dag, länkade
    till varandra längs överkanten och nedför högerkanten.
    """
    from rmink.devices import get_device
    from rmink.planner import workflow

    try:
        planner = workflow.new(first, last, name)
        out = output or Path(f"{workflow.revision_title(planner)}.rmdoc")
        path = workflow.build_revision(planner, out, get_device(device))
        typer.echo(f"{path} ({len(planner.layout.pages)} sidor)")
        if send:
            sent, left = workflow.send(planner, path, workflow.way(via))
            typer.echo(f"Skickad som {sent!r}")
            _planner_left(left)
    except (workflow.PlannerError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


def _planner_left(left: list[str]) -> None:
    if left:
        typer.secho(
            "  tidigare revisioner ligger kvar bredvid (ta bort dem på plattan): "
            + ", ".join(left),
            fg="yellow",
        )


@planner_app.command("read")
def planner_read(
    notebook: Annotated[
        str,
        typer.Argument(
            help=("En .rmdoc, anteckningsbokens sökväg på plattan, eller kalenderns namn")
        ),
    ] = "Kalender",
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Mapp för läsningen")
    ] = None,
    texts: Annotated[
        Path | None,
        typer.Option(exists=True, help="JSON med den lästa handstilen: {id: text}"),
    ] = None,
    events: Annotated[
        Path | None,
        typer.Option(exists=True, help="JSON med en annan kalenders händelser att ta in"),
    ] = None,
    linked: Annotated[
        Path | None,
        typer.Option(
            exists=True,
            help=(
                'JSON med bokningar gjorda i en kalender: {"source": "google", "ids": {b12: id}}'
            ),
        ),
    ] = None,
    send: Annotated[bool, typer.Option(help="Skicka nästa revision till plattan")] = False,
    via: Via = None,
) -> None:
    """Läs en kalender och skriv nästa revision: bokningar och uppgifter tryckta, längder
    och kryss inritade, och bläcket som inte lästes kvar där det var.

    --events tar in en annan kalenders händelser (Google Kalenders egen JSON, eller formatet
    i docs/planner.md): nya bokas, de som tagits in tidigare ändras där de står.
    till_kalender.json listar bokningarna skrivna på plattan som ingen kalender har; när de
    är gjorda där, kör igen med --linked och de id de fick.

    Kryss, längder och streck genom tryckt text läses utan modell. Sidor med handstil
    sparas som bilder; läs dem, lägg texterna i en JSON-fil under de id som listas och kör
    igen med --texts.
    """
    import json

    from rmink.planner import workflow
    from rmink.planner.read import read_planner

    try:
        local = Path(notebook)
        if local.is_file():
            data = local.read_bytes()
        else:
            way = workflow.way(via)
            data = way.get(notebook if "/" in notebook else workflow.latest(way, notebook))
        reading = read_planner(data)
        out = output or Path("kalender") / f"r{reading.planner.revision:02d}"
        given = json.loads(texts.read_text("utf-8")) if texts else None
        others = json.loads(events.read_text("utf-8")) if events else None
        made = json.loads(linked.read_text("utf-8")) if linked else None
        planner, path = workflow.finish(reading, given, out, events=others, linked=made)
    except (ValueError, workflow.PlannerError, _transport_error()) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{reading.name or notebook}: r{reading.planner.revision:02d}")
    for place, done in reading.boxes.items():
        typer.echo(f"  {place}: {'klar' if done else 'inte klar'}")
    for row, (start, end) in reading.spans.items():
        typer.echo(f"  {row}: {start // 60:02d}.{start % 60:02d}-{end // 60:02d}.{end % 60:02d}")
    for entry in reading.struck:
        typer.echo(f"  struken: {entry}")
    for entry in reading.confirmed:
        typer.echo(f"  bekräftad: {entry}")
    for page in reading.pages:
        typer.echo(f"  skrivet på {page.key} ({page.title}): skrivet-{page.key}.png")
        for f in page.fields:
            text = " = " + given[f.id] if given and f.id in given else ""
            typer.echo(f"    {f.id} ({f.label}){text}")
    for u in reading.unclear:
        typer.secho(f"  otydligt: {u.id} ({u.what}): {u.why}", fg="yellow")
    for note in reading.notes:
        typer.secho(f"  obs: {note}", fg="yellow")
    if reading.added_pages:
        added = _count(reading.added_pages, "sida", "sidor")
        typer.secho(f"  obs: {added} som lagts till på plattan läses inte", fg="yellow")
    if t := reading.taken:
        typer.echo(
            f"  från {t.source}: {_count(t.new, 'ny', 'nya')}, "
            f"{_count(t.changed, 'ändrad', 'ändrade')}, {t.same} som förut, "
            f"{_count(t.removed, 'borttagen', 'borttagna')}, {t.outside} utanför kalenderns dagar"
            + (
                f", {_count(t.unseen, 'gjord', 'gjorda')} där och ännu inte "
                f"{'visad' if t.unseen == 1 else 'visade'}"
                if t.unseen
                else ""
            )
        )
        for why in t.skipped:
            typer.secho(f"  inte intagen: {why}", fg="yellow")
    typer.echo(f"{out / workflow.READING}")
    waiting = json.loads((out / workflow.OUTGOING).read_text("utf-8"))
    if waiting:
        typer.echo(f"  ännu inte i någon kalender: {len(waiting)} ({out / workflow.OUTGOING})")
    bookings = _count(len(planner.bookings), "bokning", "bokningar")
    tasks = _count(len(planner.tasks), "uppgift", "uppgifter")
    typer.echo(f"{path} ({bookings}, {tasks})")
    if send:
        try:
            sent, left = workflow.send(planner, path, workflow.way(via))
            typer.echo(f"Skickad som {sent!r}")
            _planner_left(left)
        except (workflow.PlannerError, _transport_error()) as e:
            typer.secho(f"fel: {e}", fg="red", err=True)
            raise typer.Exit(1) from e


@planner_app.command("selftest")
def planner_selftest(device: Device = "rm2") -> None:
    """Rita i en kalender som en hand skulle och läs tillbaka det: ingen platta behövs."""
    from rmink.planner.selftest import run

    rows = run(device)
    for what, wanted, got, same in rows:
        if not same:
            typer.secho(f"  {what}: väntade {wanted}, läste {got}", fg="red")
    good = sum(same for *_, same in rows)
    typer.echo(f"{good} av {len(rows)} lästes tillbaka som de ritades")
    if good < len(rows):
        raise typer.Exit(1)


sheet_app = typer.Typer(
    help="PDF-ritningar på plattan: skicka en, skriv på den och hämta tillbaka bläcket till PDF:en."
)
app.add_typer(sheet_app, name="sheet")

SHEET_FOLDER = "rmink/Ark"


@sheet_app.command("send")
def sheet_send(
    source: Annotated[Path, typer.Argument(exists=True, help="PDF-ritning")],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    device: Device = "rm2",
    zoom: Annotated[float, typer.Option(help="1 visar ritningen i tryckt storlek")] = 1.0,
    pages: Pages = None,
    orientation: Annotated[
        str,
        typer.Option(
            help=("auto vänder sidorna som de flesta ritningar ligger; eller portrait, landscape")
        ),
    ] = "auto",
    legend: Annotated[
        str,
        typer.Option(
            help=(
                "auto hittar teckenförklaringen eller namnrutan i nedre högra hörnet; none; eller "
                "x0,y0,x1,y1 i mm från ritningens övre vänstra hörn"
            )
        ),
    ] = "auto",
    send: Annotated[bool, typer.Option(help=f"Skicka till {SHEET_FOLDER}/ på plattan")] = False,
) -> None:
    """Dela upp en PDF i sidor för plattan: en översikt, sedan rutor som vet sin plats på
    ritningen.

    Sidorna ligger som ritningarna gör. En teckenförklaring som hittas klistras in bredvid
    varje ruta, eller läggs på en egen sida när den skulle bli för liten där.
    """
    from rmink.bridge.sheet import layout, parse_legend, write_pack
    from rmink.devices import get_device

    out = output or source.with_suffix(".rmdoc")
    try:
        manifest = write_pack(
            source, out, get_device(device), zoom, pages,
            orientation=orientation, legend=parse_legend(legend),
        )  # fmt: skip
    except ValueError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{out} ({len(manifest.tiles)} sidor på plattan, {manifest.orientation})")
    for row in layout(manifest):
        if row["legend"]:
            x0, y0, x1, y1 = row["legend_mm"]
            where = f"teckenförklaring {x0},{y0},{x1},{y1} mm, {row['legend']}"
        else:
            where = "ingen teckenförklaring" + (
                " hittades; ange en med --legend" if legend == "auto" else ""
            )
        typer.echo(f"  ritningens sida {row['sheet_page']}: {row['tablet_pages']} sidor, {where}")
    if send:
        name = _send_sheet(out, manifest.name)
        typer.echo(f"Skickad som {f'/{SHEET_FOLDER}/{name}'!r}")


@sheet_app.command("pull")
def sheet_pull(
    notebook: Annotated[
        str, typer.Argument(help=("En .rmdoc, eller anteckningsbokens sökväg på plattan"))
    ],
    sheet: Annotated[
        Path, typer.Argument(exists=True, help=("PDF:en som anteckningsboken gjordes från"))
    ],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, PDF")] = None,
) -> None:
    """Lägg en anteckningsboks bläck på ritningen som PDF-anteckningar, en per streck."""
    from rmink.bridge.ink_pdf import pull

    data = _notebook(notebook)
    out = output or sheet.with_name(f"{sheet.stem} med bläck.pdf")
    try:
        result = pull(data, sheet.read_bytes())
    except ValueError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out.write_bytes(result.pdf)
    typer.echo(f"{out}: {result.added} streck tillagda, {result.skipped} fanns redan")
    if result.added_pages:
        msg = f"{result.added_pages} sidor som lagts till på plattan har ingen plats på ritningen"
        typer.secho(f"varning: {msg}", fg="yellow", err=True)
    if result.unread:
        msg = f"{result.unread} block gick inte att läsa; en del bläck kan saknas"
        typer.secho(f"varning: {msg}", fg="yellow", err=True)
    if result.on_legend:
        msg = f"{result.on_legend} streck på den inklistrade teckenförklaringen utelämnades"
        typer.secho(f"varning: {msg}", fg="yellow", err=True)


def _notebook(path: str) -> bytes:
    local = Path(path)
    return local.read_bytes() if local.is_file() else _via().get(path)


def _send_sheet(file: Path, name: str) -> str:
    via = _via()
    via.mkdir("/rmink")
    via.mkdir(f"/{SHEET_FOLDER}")
    return via.put(file, folder=f"/{SHEET_FOLDER}", name=name)


@sheet_app.command("points")
def sheet_points(
    notebook: Annotated[
        str, typer.Argument(help=("En .rmdoc, eller anteckningsbokens sökväg på plattan"))
    ],
    sheet: Annotated[Path, typer.Argument(exists=True, help="PDF:en från rmink sheet pull")],
    output: Annotated[Path, typer.Option("--output", "-o", help="Mapp att skriva till")] = Path(
        "punkter"
    ),
) -> None:
    """Gruppera bläcket till numrerade punkter: points.json att fylla i, och en bild av varje."""
    from rmink.bridge.points import find_points, point_image

    points = find_points(_notebook(notebook))
    output.mkdir(parents=True, exist_ok=True)
    data = sheet.read_bytes()
    for p in points.points:
        (output / f"{p.id}.png").write_bytes(point_image(data, p))
    (output / "points.json").write_text(points.model_dump_json(indent=1), encoding="utf-8")
    typer.echo(f"{output / 'points.json'}: {len(points.points)} punkter")


@sheet_app.command("punch")
def sheet_punch(
    points: Annotated[Path, typer.Argument(exists=True, help="points.json, ifylld")],
    sheet: Annotated[Path, typer.Argument(exists=True, help="PDF:en från rmink sheet pull")],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, PDF")] = None,
) -> None:
    """Lägg punkterna på ritningen som numrerade kommentarer, och skriv listan som CSV."""
    from rmink.bridge.points import Points, points_csv, write_points

    data = Points.model_validate_json(points.read_text(encoding="utf-8"))
    out = output or sheet.with_name(f"{sheet.stem} med punkter.pdf")
    try:
        pdf, added, skipped = write_points(sheet.read_bytes(), data)
    except ValueError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out.write_bytes(pdf)
    table = out.with_suffix(".csv")
    table.write_bytes(points_csv(data).encode("utf-8"))
    typer.echo(f"{out}: {added} punkter tillagda, {skipped} fanns redan; lista i {table}")


@sheet_app.command("status-send")
def sheet_status_send(
    points: Annotated[Path, typer.Argument(exists=True, help="points.json")],
    sheet: Annotated[Path, typer.Argument(exists=True, help="PDF:en med punkterna")],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, .rmdoc")] = None,
    people: Annotated[
        str, typer.Option("--ansvariga", help=("Vilka som kan kryssas, t.ex. El,VVS,Bygg"))
    ] = "",
    device: Device = "rm2",
    send: Annotated[bool, typer.Option(help=f"Skicka till {SHEET_FOLDER}/ på plattan")] = False,
) -> None:
    """En statuslista för plattan: en rad per punkt, med rutor att kryssa i."""
    from rmink.bridge.points import Points
    from rmink.bridge.review import write_status_notebook
    from rmink.devices import get_device

    data = Points.model_validate_json(points.read_text(encoding="utf-8"))
    out = output or points.with_name(f"{data.name} status.rmdoc")
    names = [n.strip() for n in people.split(",") if n.strip()]
    count = write_status_notebook(data, sheet.read_bytes(), out, get_device(device), names)
    typer.echo(f"{out} ({count} sidor på plattan)")
    if send:
        name = _send_sheet(out, out.stem)
        typer.echo(f"Skickad som {f'/{SHEET_FOLDER}/{name}'!r}")


@sheet_app.command("status-pull")
def sheet_status_pull(
    notebook: Annotated[
        str, typer.Argument(help=("En .rmdoc, eller anteckningsbokens sökväg på plattan"))
    ],
    points: Annotated[Path, typer.Argument(exists=True, help="points.json; den uppdateras")],
    sheet: Annotated[Path, typer.Argument(exists=True, help="PDF:en med punkterna")],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, PDF")] = None,
) -> None:
    """Läs kryssen och sätt status och ansvarig på ritningen och i listan."""
    from rmink.bridge.points import Points, points_csv, update_points
    from rmink.bridge.review import read_status

    data = Points.model_validate_json(points.read_text(encoding="utf-8"))
    try:
        result = read_status(_notebook(notebook), data)
        pdf, missing = update_points(sheet.read_bytes(), result.points)
    except ValueError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out = output or sheet.with_name(f"{sheet.stem} status.pdf")
    out.write_bytes(pdf)
    table = out.with_suffix(".csv")
    table.write_bytes(points_csv(result.points).encode("utf-8"))
    points.write_text(result.points.model_dump_json(indent=1), encoding="utf-8")
    for point, change in result.changed.items():
        typer.echo(f"{point}: {change}")
    typer.echo(f"{out}: {len(result.changed)} punkter ändrade; lista i {table}")
    if result.unclear:
        msg = f"otydliga, inte ändrade: {', '.join(result.unclear)}"
        typer.secho(f"varning: {msg}", fg="yellow", err=True)
    if missing:
        msg = f"finns inte på ritningen: {', '.join(missing)}"
        typer.secho(f"varning: {msg}", fg="yellow", err=True)


@sheet_app.command("measure")
def sheet_measure(
    notebook: Annotated[
        str, typer.Argument(help=("En .rmdoc, eller anteckningsbokens sökväg på plattan"))
    ],
    sheet: Annotated[Path, typer.Argument(exists=True, help="Ritningen, eller PDF:en från pull")],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, PDF")] = None,
    scale: Annotated[
        int | None, typer.Option(help="N i 1:N, för en ritning som inte anger sin skala")
    ] = None,
) -> None:
    """Längder och antal: ett rakt streck är en längd, ett litet kryss eller en ring är ett."""
    from rmink.bridge.takeoff import find_quantities, quantities_csv, write_quantities

    data = sheet.read_bytes()
    takeoff = find_quantities(_notebook(notebook), data, scale)
    if takeoff.unscaled and not takeoff.quantities:
        typer.secho("fel: ritningen har ingen skala; ange en med --scale", fg="red", err=True)
        raise typer.Exit(1)
    out = output or sheet.with_name(f"{sheet.stem} med mängder.pdf")
    pdf, added, skipped = write_quantities(data, takeoff, scale)
    out.write_bytes(pdf)
    table = out.with_suffix(".csv")
    table.write_bytes(quantities_csv(takeoff).encode("utf-8"))
    for kind, group, n, total in takeoff.totals():
        if kind == "length":
            typer.echo(f"{group}: {n} längder, {total / 1000:.2f} m")
        else:
            typer.echo(f"{group}: {n}")
    typer.echo(f"{out}: {added} tillagda, {skipped} fanns redan; lista i {table}")
    typer.echo("Längderna är som de ritats för hand, inte tagna ur ritningen.")
    if takeoff.underlines:
        msg = f"{takeoff.underlines} raka streck bredvid skrift togs för understrykningar"
        typer.secho(f"obs: {msg}", fg="yellow", err=True)
    if takeoff.unscaled:
        msg = f"{takeoff.unscaled} markeringar på sidor utan skala utelämnades; använd --scale"
        typer.secho(f"varning: {msg}", fg="yellow", err=True)


@sheet_app.command("drawing")
def sheet_drawing(
    drawing: Annotated[Path, typer.Argument(exists=True, help="Drawing-JSON")],
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Utfil, PDF")] = None,
    paper: Annotated[str, typer.Option(help="a4 | a3 | a2 | a1")] = "a3",
    scale: Annotated[
        int | None, typer.Option(help=("N i 1:N; annars den största som får plats"))
    ] = None,
    rectify: Annotated[bool, typer.Option("--rectify/--no-rectify")] = True,
) -> None:
    """Lägg en digital ritning på ett blad i verklig skala, med kategorierna som PDF-lager."""
    from rmink.bridge.drawing_pdf import drawing_pdf
    from rmink.drawing import workflow

    d = workflow.drawing_from_json(drawing.read_text(encoding="utf-8"))
    if rectify:
        d = workflow.rectify(d)
    out = output or drawing.with_suffix(".pdf")
    try:
        sheet = drawing_pdf(d, paper, scale)
    except ValueError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out.write_bytes(sheet.pdf)
    typer.echo(f"{out}: 1:{sheet.scale} på {sheet.paper.upper()}")
    for w in sheet.warnings:
        typer.secho(f"varning: {w}", fg="yellow", err=True)


def _read_sketch(document: str, device: str, note: str, folder: Path | None, yes: bool, send: bool):
    """A page drawn by hand as a Drawing, which the user has seen and said yes to.

    The round works in a store of its own, so a reading that was wrong leaves
    nothing behind and the same page can be read again."""
    import os

    from rmink import cloud, transport
    from rmink.drawing import workflow
    from rmink.drawing.store import MemoryStore, default_store, guess_drawing_name

    def fail(message: str):
        typer.secho(f"fel: {message}", fg="red", err=True)
        raise typer.Exit(1)

    store = default_store()
    name = store.linked(document) or guess_drawing_name(document)
    if saved := store.load(name):
        fail(
            f'"{name}" är redan läst och sparad som r{saved.revision:02d}. Kör rmink 3d "{name}" '
            f'för en 3D-modell av den, eller rmink round "{name}" för att läsa nya markeringar.'
        )
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        fail(
            "det här är en handritning, och den läses av Claude: sätt ANTHROPIC_API_KEY. "
            'En ritning som redan är digital behöver ingen nyckel: rmink 3d "NAMN".'
        )
    try:
        import anthropic

        from rmink.drawing.agent import RoundError, run_round
    except ImportError:
        fail("Att läsa en handritning kräver: pip install 'rmink[rounds]'")
    via = _via() if send else None

    typer.echo("Läser handritningen med Claude. Det tar någon minut och kostar lite.")
    reading = MemoryStore()
    try:
        r = run_round(document, device, reading, send=False, note=note)
    except (RoundError, transport.TransportError, cloud.CloudError, OSError, ValueError) as e:
        fail(str(e))
    except anthropic.APIError as e:
        fail(f"Claude svarade inte som väntat: {e}")
    d = reading.load(r.drawing)

    folder = folder or Path(f"{workflow.revision_title(d)} 3D".replace("/", "-"))
    folder.mkdir(parents=True, exist_ok=True)
    picture = folder / "tolkning.png"
    picture.write_bytes(r.preview_png)
    (folder / "tolkning.json").write_text(d.model_dump_json(indent=1), encoding="utf-8")
    typer.echo(f"{r.summary} ({r.seconds:.0f} s, cirka {r.usage['usd']} USD)")
    _print_reading(d)
    typer.echo(f"Bild av tolkningen: {picture}")
    try:
        right = yes or typer.prompt("Stämmer det? (j/n)", default="n").strip().lower() in (
            "j", "ja", "y", "yes",
        )  # fmt: skip
    except typer.Abort:
        right = False
    if not right:
        typer.echo(
            "Ingen ritning är sparad och ingen 3D-modell gjord. Säg vad som var fel med --note, "
            'till exempel --note "måttet är 4500, inte 4800", eller rätta på plattan, och kör igen.'
        )
        raise typer.Exit(1)
    store.save(d)
    store.link(document, d.name)
    if via is not None:
        import tempfile

        try:
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / f"{workflow.revision_title(d)}.rmdoc"
                rev = workflow.build_revision(d, file, store=store)
                typer.echo(f"Skickad som {workflow.send_revision(rev, via, store)!r}")
        except (transport.TransportError, cloud.CloudError) as e:
            typer.secho(f"varning: ritningen skickades inte: {e}", fg="yellow", err=True)
    return d, folder


def _print_reading(d) -> None:
    from rmink.drawing import workflow

    def rows(label: str, values: list[str]) -> None:
        typer.echo(f"  {label}: {', '.join(values) if values else 'inga'}")

    typer.echo("Så här är handritningen läst:")
    rows("mått", [m.text for m in d.dimensions])
    lines = [e for e in d.elements if e.category == "structure" and e.kind != "text"]
    rows("väggar", [str(sum(len(workflow._segments(e)) for e in lines))] if lines else [])
    for label, kind in (("dörrar", "door"), ("fönster", "window")):
        n = sum(s.kind == kind for s in d.symbols)
        rows(label, [str(n)] if n else [])
    rows("text", [e.text for e in d.elements if e.kind == "text" and e.text])
    for row in workflow.check_dimensions(d)["dimensions"]:
        if not row["consistent"]:
            typer.echo(f"  ? {row['text']} är ritat {row['deviation_pct']:+}% från skalan")
    for a in d.annotations:
        if a.status == "open":
            typer.echo(f"  ? {a.text}")


@app.command("3d")
def tre_d(
    drawing: Annotated[
        str,
        typer.Argument(
            help=(
                "En sparad ritnings namn, en fil med Drawing-JSON, eller en handritning: "
                'en sökväg på plattan som "/rmink/Garage" eller en .rmdoc-fil'
            )
        ),
    ],
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help='Mapp, annars "<namn> r<NN> 3D"')
    ] = None,
    wall_height: Annotated[float | None, typer.Option("--vagghojd", help="mm")] = None,
    wall: Annotated[float | None, typer.Option("--yttervagg", help="Tjocklek, mm")] = None,
    partition: Annotated[float | None, typer.Option("--innervagg", help="Tjocklek, mm")] = None,
    door: Annotated[float | None, typer.Option("--dorrhojd", help="Öppningens höjd, mm")] = None,
    sill: Annotated[float | None, typer.Option("--fonster-fran", help="Underkant, mm")] = None,
    window: Annotated[float | None, typer.Option("--fonsterhojd", help="mm")] = None,
    build_up: Annotated[
        str | None,
        typer.Option("--vagg", help="Ytterväggens uppbyggnad, A, B, C eller D: skikt för skikt"),
    ] = None,
    measured: Annotated[
        str | None,
        typer.Option("--matt", help="Vart ytterväggarnas mått går: utsida, mitt eller insida"),
    ] = None,
    heights: Annotated[
        list[str] | None,
        typer.Option("--hojd", help="Höjd på en sak i rummet, som kamin=750; kan upprepas"),
    ] = None,
    note: Annotated[
        str, typer.Option(help="Handritning: något att säga till Claude som läser den")
    ] = "",
    yes: Annotated[
        bool, typer.Option("--ja", help="Handritning: fråga inte om tolkningen stämmer")
    ] = False,
    send: Annotated[
        bool, typer.Option("--send", help="Handritning: skicka den digitala ritningen till plattan")
    ] = False,
    device: Device = "rm2",
) -> None:
    """Gör en 3D-modell av en planritning: väggar med tjocklek, dörrar, fönster, golv och
    det som står i rummet. Det ritningen inte säger antas, och varje antagande skrivs ut.
    En handritning läses först av Claude (kräver ANTHROPIC_API_KEY) och visas innan den byggs.
    """
    import sys

    from pydantic import ValidationError

    from rmink.drawing import solid, solid_files, workflow
    from rmink.drawing.store import default_store

    def fail(message: str):
        typer.secho(f"fel: {message}", fg="red", err=True)
        raise typer.Exit(1)

    path = Path(drawing).expanduser()
    by_hand = path.suffix.lower() in (".rmdoc", ".rm") if path.is_file() else "/" in drawing
    if path.is_file() and not by_hand and path.suffix.lower() != ".json":
        fail(
            f"{path.name} går inte att läsa som ritning. Ange en sparad ritnings namn, en "
            "JSON-fil, eller en handritning från plattan: en .rmdoc eller en sökväg som "
            "/rmink/Garage."
        )
    if not path.is_file() and path.suffix.lower() in (".json", ".rmdoc", ".rm"):
        fail(f"filen {drawing} finns inte")
    if not by_hand and (note or yes or send):
        fail("--note, --ja och --send gäller bara en handritning")
    try:
        if by_hand:
            source = str(path) if path.is_file() else "/" + drawing.strip("/")
            d, output = _read_sketch(source, device, note, output, yes, send)
        elif path.is_file():
            text = path.read_text(encoding="utf-8")
            d = workflow.rectify(workflow.drawing_from_json(text))
        else:
            d = default_store().load(drawing)
            if d is None:
                fail(
                    f'det finns ingen sparad ritning som heter "{drawing}". Är det en handritning '
                    f'på plattan, skriv sökvägen: "/rmink/{drawing}"'
                )
        said = {
            "wall_height": wall_height,
            "wall_thickness": wall,
            "partition_thickness": partition,
            "door_height": door,
            "window_sill": sill,
            "window_height": window,
        }
        said = {k: v for k, v in said.items() if v is not None}
        if measured is not None:
            words = {v: k for k, v in solid.MEASURED.items()}
            if measured not in words:
                fail("--matt är utsida, mitt eller insida")
            said["measured"] = words[measured]
        things = dict(d.build.heights)
        for row in heights or []:
            id_, _, value = row.partition("=")
            if d.find(id_) is None:
                fail(f"--hojd {row}: ritningen har inget med id {id_}")
            try:
                things[id_] = float(value.replace(",", "."))
            except ValueError:
                fail(f"--hojd {row}: skriv som {id_}=750")
            if not 0 < things[id_] < 100_000:
                fail(f"--hojd {row}: höjden är i mm och större än 0")
        d.build = type(d.build).model_validate(d.build.model_dump() | said | {"heights": things})
        model = solid.build(d)
        if build_up is None and wall is None and model.ask and sys.stdin.isatty():
            _print_walls(model.ask)
            build_up = typer.prompt("Vilken? (Enter hoppar över)", default="", show_default=False)
        if build_up:
            build_up = build_up.strip().upper()
            choice = next((a for a in d.alternatives if solid.about(a) == "outer"), model.ask)
            keys = [o.key for o in choice.options] if choice else []
            if build_up not in keys:
                fail(f"--vagg är {', '.join(keys) or 'inget: ritningen har ingen yttervägg'}")
            choice = choice.model_copy(update={"chosen": build_up})
            others = [a for a in d.alternatives if a.id != choice.id]
            d.alternatives = [*others, choice]
            model = solid.build(d)
    except ValidationError:
        fail("filen är ingen Drawing-JSON, eller så är ett mått inte större än 0")
    except (FileNotFoundError, ValueError) as e:
        fail(str(e))
    out = output or Path(f"{workflow.revision_title(d)} 3D".replace("/", "-"))
    files = solid_files.write(model, out)
    typer.echo(str(files[0]))
    typer.echo(f"{model.size[0]:.0f} x {model.size[1]:.0f} mm, {len(model.solids)} delar")
    if model.assumed:
        typer.echo("Antaget, för att ritningen inte säger det:")
        for a in model.assumed:
            typer.echo(f"  {a}")
    if model.remarks:
        typer.echo("Att titta på:")
        for remark in model.remarks:
            typer.echo(f"  {remark}")
    if model.ask and wall is None:
        _print_walls(model.ask)
        typer.echo("Kör igen med --vagg A så blir varje skikt en egen del i modellen.")


def _print_walls(ask) -> None:
    typer.echo(ask.question)
    for o in ask.options:
        typer.echo(f"  {o.key}  {o.title} ({o.facts[0].lower() if o.facts else 'eget förslag'})")


@app.command()
def export(
    drawing: Annotated[
        str, typer.Argument(help=("Fil med Drawing-JSON, eller en sparad ritnings namn"))
    ],
    fmt: Annotated[str, typer.Option("--format", "-f", help="pdf, svg eller ett tilläggs format")],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
) -> None:
    """Skriv en digital ritning i ett annat programs format."""
    from rmink.drawing import workflow
    from rmink.drawing.export import export as export_drawing

    path = Path(drawing)
    try:
        if path.is_file():
            d = workflow.drawing_from_json(path.read_text(encoding="utf-8"))
        else:
            d = workflow.load_drawing(drawing)
        data = export_drawing(d, fmt)
    except (FileNotFoundError, ValueError) as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    out = output or Path(f"{path.stem if path.is_file() else d.name}.{fmt.lower().lstrip('.')}")
    out.write_bytes(data)
    typer.echo(str(out))


transport_app = typer.Typer(
    help="Var anteckningsböcker lämnas och hämtas: molnet, en mapp eller ett tilläggs väg."
)
app.add_typer(transport_app, name="transport")


@transport_app.command("list")
def transport_list() -> None:
    """Vägarna till plattan som finns, och den som används."""
    from rmink import cloud, transport

    current = transport.spec() or ("cloud" if cloud.load_token() else "")
    for name in transport.names():
        typer.echo(f"{'*' if current.partition(':')[0] == name else ' '} {name}")
    typer.echo(f"Används: {current or 'ingen; kör rmink cloud connect eller rmink transport use'}")


@transport_app.command("use")
def transport_use(
    spec: Annotated[
        str, typer.Argument(help=("cloud, usb, folder:PATH eller ett tilläggs NAME:ARG"))
    ],
) -> None:
    """Välj vägen som varv, arbetsböcker och ritningar skickas och hämtas med."""
    from rmink import transport

    try:
        typer.echo(f"Använder {spec}; sparat i {transport.use(spec)}")
    except transport.TransportError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


@transport_app.command("check")
def transport_check() -> None:
    """Prova vägen som används: finns den, och vad klarar den?"""
    from rmink import transport

    via = _via()
    try:
        lines = via.check() if hasattr(via, "check") else [f"{len(via.ls('/'))} entries in /"]
    except transport.TransportError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(f"{via!r}")
    for line in lines:
        typer.echo(line)


@transport_app.command("ls")
def transport_ls(path: Annotated[str, typer.Argument()] = "/") -> None:
    """Lista anteckningsböcker och mappar på den valda vägen."""
    from rmink import transport

    try:
        for e in _via().ls(path):
            typer.echo(f"{'[d]' if e.folder else '   '} {e.name}")
    except transport.TransportError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


@transport_app.command("get")
def transport_get(
    path: Annotated[
        str, typer.Argument(help=('Anteckningsbokens sökväg, t.ex. "/rmink/Altan/Altan r02"'))
    ],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
) -> None:
    """Hämta en anteckningsbok som .rmdoc."""
    from rmink import transport

    dst = output or Path(f"{path.rstrip('/').rsplit('/', 1)[-1]}.rmdoc")
    try:
        dst.write_bytes(_via().get(path))
    except transport.TransportError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e
    typer.echo(str(dst))


@transport_app.command("put")
def transport_put(
    path: Annotated[Path, typer.Argument(exists=True)],
    folder: Annotated[str, typer.Option(help="Mapp att lämna den i; den måste finnas")] = "/",
) -> None:
    """Lämna en .rmdoc på den valda vägen."""
    from rmink import transport

    try:
        typer.echo(f"Skickad som {_via().put(path, folder=folder)!r}")
    except transport.TransportError as e:
        typer.secho(f"fel: {e}", fg="red", err=True)
        raise typer.Exit(1) from e


plugins_app = typer.Typer(
    help=(
        "Delar som andra paket har med sig: vägar till plattan, paket, format, kommandon, MCP-"
        "verktyg."
    ),
    invoke_without_command=True,
)
app.add_typer(plugins_app, name="plugins")


@plugins_app.callback()
def plugins_list(ctx: typer.Context) -> None:
    """Lista installerade tillägg och innehållspaket."""
    if ctx.invoked_subcommand:
        return
    from rmink import packs, plugins

    if not plugins.enabled():
        typer.echo("Tillägg är avstängda (RMINK_NO_PLUGINS).")
        return
    found = plugins.listing()
    for info in found:
        state = f"gick inte att ladda: {info.error}" if info.error else "ok"
        kind = info.group.removeprefix("rmink.")
        typer.echo(f"{kind:<11} {info.name:<16} {info.package} {info.version}  {state}")
    for pack in packs.all_packs():
        typer.echo(f"{'paket':<11} {pack.name:<16} {pack.version or '-'}  {pack.origin}")
    if not found and not packs.all_packs():
        typer.echo(
            "Inga tillägg eller paket är installerade. Se docs/plugins.md för hur man gör ett."
        )


@plugins_app.command("check")
def plugins_check(
    folder: Annotated[Path, typer.Argument(exists=True, file_okay=False, help="En paketmapp")],
) -> None:
    """Kontrollera ett innehållspaket: filer, obligatoriska fält och korsreferenser."""
    from rmink import packs

    problems = packs.check(folder)
    for problem in problems:
        typer.secho(problem, fg="red", err=True)
    if problems:
        raise typer.Exit(1)
    typer.echo(f"{folder}: ok")


@app.command("recipes")
def recipes_list() -> None:
    """Lista recepten: namngivna uppsättningar inställningar för `convert --recipe`."""
    from rmink import recipes

    try:
        found = recipes.load()
    except ValueError as e:
        typer.secho(str(e), fg="red", err=True)
        raise typer.Exit(1) from e
    for r in found:
        settings = ", ".join(f"{k}={v}" for k, v in r.options.items()) or "the defaults"
        typer.echo(f"{r.id:<14} {r.title:<18} {settings}")
    typer.echo(f"Dina egna läggs i {recipes.path()}")


@app.command()
def studio() -> None:
    """Kör omvandlaren för ett gränssnitt: en JSON-förfrågan per rad på stdin,
    ett svar per rad på stdout, med strecken som data.
    """
    from rmink.studio import serve

    serve()


@app.command()
def mcp() -> None:
    """Kör MCP-servern på stdio (för Claude och andra MCP-klienter)."""
    try:
        from rmink.mcp_server import main
    except ImportError as e:
        typer.secho("MCP-servern kräver: pip install 'rmink[mcp]'", fg="red", err=True)
        raise typer.Exit(1) from e
    main()


def _plugin_commands() -> None:
    """Add each ``rmink.commands`` plugin as ``rmink <name>``; a built-in name stays."""
    from rmink import plugins

    taken = {c.name or c.callback.__name__ for c in app.registered_commands}
    taken |= {g.name for g in app.registered_groups}
    for name in plugins.found("rmink.commands"):
        if name in taken:
            logging.getLogger(__name__).warning("tilläggets kommando %r är ett inbyggt namn", name)
            continue
        command = plugins.load("rmink.commands", name)
        if isinstance(command, typer.Typer):
            app.add_typer(command, name=name)
        elif callable(command):
            app.command(name)(command)


_plugin_commands()

if __name__ == "__main__":
    app()
