"""A book of views: fixed pages with headings and links, and the views as ink on them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import pymupdf
from rmscene.scene_items import Pen

from .. import cloud, transport
from ..devices import DeviceProfile
from ..drawing.workflow import ARCHIVE, RMINK_FOLDER, _move_into, make_folders, safe_name
from ..forms.blocks import GREY, LIGHT
from ..model import Page, Stroke
from ..package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from ..pages import TOP, Pages, Tab, wrap
from ..sigurd.model import Layout, PageRef
from ..transport import Transport
from ..workbook.build import page_size, plain
from ..writer.rm_v6 import write_page
from . import AREA
from .kamera import Kamera
from .modell import Modell, load_model
from .modell import posed as in_pose
from .modell import weights as follow
from .vy import HAR, HJALP, LAYERS, Ruta, Stil, draw

_REVISION = re.compile(r" r(\d+)$")
HELP = "Sudda, flytta och rita om strecken. Lagren tänds och släcks i lagerpanelen."

TURNS = {
    0: "Framifrån",
    45: "Snett framifrån",
    90: "Profil",
    135: "Snett bakifrån",
    180: "Bakifrån",
    225: "Snett bakifrån, andra sidan",
    270: "Profil, andra sidan",
    315: "Snett framifrån, andra sidan",
}


def view_name(vridning: float, lutning: float) -> str:
    if lutning >= 90:
        return "Rakt uppifrån"
    if lutning <= -90:
        return "Rakt nerifrån"
    name = TURNS[round((vridning % 360) / 45) % 8 * 45]
    if abs(lutning) < 15:
        return name
    how = (
        ("högt " if lutning >= 60 else "") + "uppifrån"
        if lutning > 0
        else (("lågt " if lutning <= -60 else "") + "nerifrån")
    )
    return f"{name}, {how}"


@dataclass
class Sida:
    """A page of the book. With a ``modell`` it holds one view as ink;
    ``kind`` "innehall" lists the parts and "karta" is the grid of angles."""

    key: str
    title: str
    tab: str = ""
    level: int = 0
    kind: str = "vy"
    modell: str = ""
    del_: str = ""
    vridning: float = 0.0
    lutning: float = 0.0
    stil: Stil | None = None  # None: the book's
    pen: Pen | None = None
    note: str = ""
    text: str = ""
    kolumner: int = 4  # of a grid of small views
    upp: str = ""  # the key of the overview this view belongs to


@dataclass
class Bok:
    name: str
    title: str
    intro: str
    sidor: list[Sida]
    tabs: list[Tab] = field(default_factory=list)
    stil: Stil = Stil.blyerts
    skugga: float = 0.6
    pen: Pen = Pen.FINELINER_2
    width: float = 2.0
    revision: int = 1


def _kamera(sida: Sida, modell: Modell) -> Kamera:
    if sida.del_:
        part = modell.delar[sida.del_]
        return Kamera(sida.vridning, sida.lutning, part.mitt, part.radie)
    return Kamera(sida.vridning, sida.lutning, modell.mitt, modell.radie)


def build(bok: Bok, modeller: dict[str, Modell], device: DeviceProfile):
    """The fixed PDF and, per page, the strokes to lay on it."""
    width, height = page_size(device)
    px = device.dpi / 72.0
    refs = [
        PageRef(kind=s.kind, key=s.key, title=s.title, tab=s.tab, level=s.level) for s in bok.sidor
    ]
    layout = Layout(pages=refs)
    doc = pymupdf.open()
    d = Pages(doc, layout, width, height, bok.tabs, f"{bok.name} r{bok.revision:02d}")
    side = d.x1 - d.x0
    ink: list[list[Stroke]] = []
    first = bok.sidor[0].key

    def strokes(sida: Sida, ruta: Ruta, **kw) -> list[Stroke]:
        modell = modeller[sida.modell]
        return draw(
            modell,
            _kamera(sida, modell),
            ruta,
            kw.pop("stil", sida.stil or bok.stil),
            bok.width,
            bok.skugga,
            sida.pen or bok.pen,
            **kw,
        )

    for sida, ref in zip(bok.sidor, refs, strict=True):
        d.start(ref)
        on_page: list[Stroke] = []
        if sida.kind == "innehall":
            d.text(d.x0, TOP + 24, bok.title, 22, bold=True)
            y = TOP + 44
            for line in wrap(bok.intro, side, 9.5):
                d.text(d.x0, y, line, 9.5)
                y += 13
            y = d.head(y + 8, "Innehåll")
            rows = [s for s in bok.sidor if s.level]
            fit = max(1, int((d.bottom - 20 - y) // 16))
            columns = 1 if len(rows) <= fit else 2  # a long list goes in two columns
            wide = (d.x1 - d.x0 - (columns - 1) * 14) / columns
            for n, other in enumerate(rows[: fit * columns]):
                left = d.x0 + (n // fit) * (wide + 14)
                top = y + (n % fit) * 16
                inset = 0 if other.level == 1 else 14
                d.link((left + inset, top, left + wide, top + 15), other.key)
                d.text(left + inset + 2, top + 11, other.title, 10 if other.level == 1 else 9,
                       bold=other.level == 1)  # fmt: skip
                d.text(left + wide - 2, top + 11, str(d.index[other.key] + 1), 8, color=GREY,
                       align="right")  # fmt: skip
                d.page.draw_line((left + inset, top + 15), (left + wide, top + 15), color=LIGHT,
                                 width=0.4)  # fmt: skip
            d.end("Tryck på en rad för att gå dit.")
        elif sida.kind == "karta":
            above = next((s for s in bok.sidor if s.key == sida.upp), None)
            d.bar(sida.title, sida.note or "Tryck på en ruta för att öppna vyn i stor storlek.",
                  (above.title, above.key) if above else ("Innehåll", first))  # fmt: skip
            cells = [s for s in bok.sidor if s.upp == sida.key]
            columns = sida.kolumner
            cell = (side - (columns - 1) * 5) / columns
            if sida.text:
                d.text(d.x0, d.bottom - 4, sida.text, 8.5, color=GREY, width=side)
            for n, other in enumerate(cells):
                x = d.x0 + (n % columns) * (cell + 5)
                y = TOP + 8 + (n // columns) * (cell + 19)
                if y + cell + 14 > d.bottom:
                    break
                d.page.draw_rect((x, y, x + cell, y + cell + 13), color=LIGHT, width=0.5)
                d.link((x, y, x + cell, y + cell + 13), other.key)
                # drawn at the size it is printed in, so the shading is as fine as on the page
                small = cell * px
                for s in strokes(other, Ruta(0, 0, small), hjalp=False):
                    pts = [(x + p[0] / px, y + p[1] / px) for p in s.points]
                    grey = 0.0
                    if s.pressures is not None:  # a pencil's tone
                        grey = 0.85 - 0.6 * float(s.pressures.mean()) / 255
                    d.page.draw_polyline(pts, color=(grey,) * 3, width=max(0.3, s.width / px))
                angles = f"{other.vridning:g}° / {other.lutning:+g}°"
                under = other.title if other.kind == "karta" else angles
                d.text(x + cell / 2, y + cell + 9, under, 6.5, align="center", width=cell - 4)
            d.end()
        else:
            up = next((s for s in bok.sidor if s.key == sida.upp), None)
            d.bar(sida.title, sida.note, (up.title, up.key) if up else ("Innehåll", first))
            top = TOP + 4
            room = min(side, d.bottom - top - 4)
            ruta = Ruta((d.x0 + (side - room) / 2) * px, top * px, room * px)
            on_page = strokes(sida, ruta)
            if sida.text:
                y = top + room + 2
                for line in wrap(sida.text, side, 8.5)[:3]:
                    d.text(d.x0, y, line, 8.5, color=GREY)
                    y += 11
            d.end(HELP)
        ink.append(on_page)
    d.finish_links()
    doc.set_toc([[r.level, plain(r.title), n + 1] for n, r in enumerate(refs) if r.level])
    return doc.tobytes(garbage=3, deflate=True), ink, layout


def revision_title(bok: Bok) -> str:
    return f"{safe_name(bok.name)} r{bok.revision:02d}"


def write(
    bok: Bok,
    modeller: dict[str, Modell],
    output: Path,
    device: DeviceProfile,
    seed: int | None = None,
) -> tuple[Path, list[Page]]:
    """Write the book as a ``.rmdoc``: the PDF with the ink on its pages."""
    pdf, ink, _ = build(bok, modeller, device)
    uuids = UuidFactory(seed)
    author = uuids()
    pages, written = [], []
    for strokes in ink:
        layers = list(LAYERS)
        if any(s.layer == HAR for s in strokes):
            layers.insert(layers.index(HJALP), HAR)
        page = Page(device.width, device.height, strokes, layers)
        page.hidden_layers = {HJALP}
        written.append(page)
        if not strokes:
            pages.append(RmdocPage(b""))
        else:
            pages.append(RmdocPage(write_page(page, device, author), None, page.layers))
    output = Path(output).with_suffix(".rmdoc")
    output.parent.mkdir(parents=True, exist_ok=True)
    write_rmdoc(
        output,
        revision_title(bok),
        pages,
        [str(uuids()) for _ in pages],
        author,
        device,
        str(uuids()),
        now_ms=0 if seed is not None else None,
        pdf=pdf,
    )
    return output, written


def folder() -> str:
    return f"{RMINK_FOLDER}/{AREA}"


def next_revision(via: Transport, name: str) -> int:
    """One more than the newest book of that name on the tablet; 1 if there is none."""
    try:
        entries = via.ls(folder())
    except (transport.TransportError, cloud.CloudError):
        return 1
    stem = safe_name(name)
    found = [
        int(m.group(1))
        for e in entries
        if not e.folder and e.name.startswith(stem + " r") and (m := _REVISION.search(e.name))
    ]
    return max(found, default=0) + 1


def send(bok: Bok, path: Path, via: Transport) -> tuple[str, list[str]]:
    """Leave the book in rmink/Konst. Returns its path there and the earlier
    revisions that could not be moved to Tidigare."""
    where = folder()
    entries = make_folders(via, where)
    title = revision_title(bok)
    sent = f"{where}/{via.put(path, folder=where, name=title)}"
    left = []
    stem = safe_name(bok.name) + " r"
    for name in sorted(e.name for e in entries if not e.folder and e.name.startswith(stem)):
        if name == title or not _REVISION.search(name):
            continue
        try:
            make_folders(via, f"{where}/{ARCHIVE}")
            _move_into(via, f"{where}/{name}", f"{where}/{ARCHIVE}", name)
        except (transport.TransportError, cloud.CloudError):
            left.append(name)
    return sent, left


# --- the books ----------------------------------------------------------------


def _note(vridning: float, lutning: float) -> str:
    return f"Vridning {vridning:g}°, lutning {lutning:+g}°"


def _named(vridning: float, lutning: float) -> str:
    return f"{view_name(vridning, lutning)}. {_note(vridning, lutning)}"


def prov() -> Bok:
    """The trial sheet: the same views in each style, to choose from."""
    sidor = [Sida("start", "Provark", "start", 1, "innehall")]
    styles = [
        (Stil.kontur, None, "A  Bara kontur"),
        (Stil.skraffering, None, "B  Kontur och skraffering"),
        (Stil.blyerts, None, "C  Kontur och blyertston"),
        (Stil.formlinjer, None, "D  Kontur och formlinjer"),
        (Stil.kontur, Pen.PENCIL_2, "E  Kontur med blyertspenna"),
    ]
    for n, (vridning, lutning) in enumerate([(40, 5), (20, -40)]):
        for stil, pen, title in styles:
            sidor.append(
                Sida(
                    f"stil/{n}/{title[0]}",
                    title,
                    "stil",
                    1 if n == 0 else 0,
                    modell="huvud",
                    vridning=vridning,
                    lutning=lutning,
                    stil=stil,
                    pen=pen,
                    note=_named(vridning, lutning),
                )  # fmt: skip
            )
    for n, (vridning, lutning) in enumerate([(40, 5), (0, 0), (90, 0)]):
        sidor.append(
            Sida(
                f"plan/{n}",
                "F  Planhuvudet",
                "plan",
                1 if n == 0 else 0,
                modell="plan",
                vridning=vridning,
                lutning=lutning,
                note=f"{view_name(vridning, lutning)}. {_note(vridning, lutning)}",
            )  # fmt: skip
        )
    for part, title in (("oga", "Ögat"), ("nasa", "Näsan"), ("mun", "Munnen"), ("ora", "Örat")):
        sidor.append(
            Sida(
                f"del/{part}",
                f"G  {title}",
                "del",
                1,
                modell="huvud",
                del_=part,
                vridning=90 if part == "ora" else 30,
                lutning=5,
                note="Från sidan" if part == "ora" else "Snett framifrån",
            )  # fmt: skip
        )
    tabs = [
        Tab("Start", "start", "start"),
        Tab("Stil", "stil", "stil/0/A"),
        Tab("Plan", "plan", "plan/0"),
        Tab("Delar", "del", "del/oga"),
    ]
    intro = (
        "Samma huvud i olika stilar, så att du kan välja hur arbetsboken ska se ut: A till E "
        "är stilar och pennor, F är planhuvudet och G är närbilder av delarna. Säg vilken "
        "stil, vilken penna och hur mycket skugga du vill ha."
    )
    return Bok("Konst prov", "Konst: provark", intro, sidor, tabs)


def without_missing(bok: Bok, modeller: dict[str, Modell]) -> list[str]:
    """Take out the pages of parts that a model does not describe, such as the
    eye of a model of one's own, with their overviews and tabs. Returns the
    titles of what was taken out."""
    missing = [
        s for s in bok.sidor if s.modell and s.del_ and s.del_ not in modeller[s.modell].delar
    ]
    if not missing:
        return []
    gone = {s.key for s in missing}
    full = {s.upp for s in bok.sidor if s.upp and s.key not in gone}
    empty = [s for s in bok.sidor if s.key in {m.upp for m in missing if m.upp} - full]
    gone |= {s.key for s in empty}
    bok.sidor = [s for s in bok.sidor if s.key not in gone]
    first: dict[str, str] = {}  # each tab's first page that is left
    for s in bok.sidor:
        first.setdefault(s.tab, s.key)
    bok.tabs = [
        replace(t, key=first[t.name]) if t.key in gone else t for t in bok.tabs if t.name in first
    ]
    names = [s.title for s in empty] or [s.title for s in missing]
    bok.intro += " Modellen beskriver inte alla delar, så de sidorna är inte med."
    return names


def _things(sidor: list[Sida], tabs: list[Tab], things) -> None:
    """For each thing an overview of small views, then a page per view."""
    for tab, title, label, modell, part, turns, tilts in things:
        over = f"{tab}/alla"
        sidor.append(
            Sida(
                over,
                title,
                tab,
                1,
                "karta",
                kolumner=len(turns),
                text="Kolumnerna är vridning, raderna lutning: uppifrån överst, nerifrån nederst.",
            )  # fmt: skip
        )
        tabs.append(Tab(label, tab, over))
        for lutning in tilts:
            for vridning in turns:
                name = view_name(vridning, lutning)
                sidor.append(
                    Sida(
                        f"{tab}/{vridning}/{lutning}",
                        f"{title.split(' i ')[0]}: {name[0].lower()}{name[1:]}",
                        tab,
                        modell=modell,
                        del_=part,
                        vridning=vridning,
                        lutning=lutning,
                        note=_note(vridning, lutning),
                        upp=over,
                    )  # fmt: skip
                )


def huvudet(stil: Stil = Stil.blyerts, skugga: float = 0.6, pen: Pen = Pen.FINELINER_2) -> Bok:
    """The head, the head as planes, and the eye, the nose, the mouth and the ear:
    each has a page of small views in a grid of angles, and each small view
    opens as a page of its own."""
    sidor = [Sida("start", "Huvudet", "start", 1, "innehall")]
    tabs = [Tab("Start", "start", "start")]
    wide = ([0, 45, 90, 135, 180], [60, 30, 0, -30, -60])
    near = ([0, 30, 60, 90], [30, 0, -30])
    things = [
        ("huvud", "Huvudet i vinklar", "Huvud", "huvud", "", *wide),
        ("plan", "Planhuvudet", "Plan", "plan", "", [0, 45, 90, 135, 180], [30, 0, -30]),
        ("oga", "Ögat", "Öga", "huvud", "oga", *near),
        ("nasa", "Näsan", "Näsa", "huvud", "nasa", *near),
        ("mun", "Munnen", "Mun", "huvud", "mun", *near),
        # the ear sits on the side: it is seen from around the profile
        ("ora", "Örat", "Öra", "huvud", "ora", [50, 90, 130, 170], [30, 0, -30]),
    ]
    _things(sidor, tabs, things)
    intro = (
        "Huvudet, planhuvudet, ögat, näsan, munnen och örat. Varje del har en sida med små "
        "vyer i ett rutnät av vinklar; tryck på en ruta så öppnas vyn i stor storlek, som "
        "pennstreck du kan sudda, flytta och rita om. Konturer, skuggor och hjälplinjer "
        "ligger på egna lager; hjälplinjerna är släckta tills du tänder dem i lagerpanelen."
    )
    return Bok("Huvudet", "Huvudet", intro, sidor, tabs, stil, skugga, pen)


def kroppen(stil: Stil = Stil.blyerts, skugga: float = 0.6, pen: Pen = Pen.FINELINER_2) -> Bok:
    """A woman's body and its parts, each in a grid of angles like :func:`huvudet`."""
    sidor = [Sida("start", "Kroppen", "start", 1, "innehall")]
    tabs = [Tab("Start", "start", "start")]
    around = ([0, 45, 90, 135, 180], [30, 0, -30])
    things = [
        ("kropp", "Kroppen i vinklar", "Kropp", "kropp", "", *around),
        ("bal", "Bålen", "Bål", "kropp", "bal", *around),
        ("huvud", "Huvudet", "Huvud", "kropp", "huvud", *around),
        ("arm", "Armen", "Arm", "kropp", "arm", *around),
        ("hand", "Handen", "Hand", "kropp", "hand", *around),
        ("ben", "Benet", "Ben", "kropp", "ben", *around),
        ("fot", "Foten", "Fot", "kropp", "fot", *around),
    ]
    _things(sidor, tabs, things)
    intro = (
        "En kvinnas kropp: hela kroppen, bålen, huvudet, armen, handen, benet och foten. "
        "Varje del har en sida med små vyer i ett rutnät av vinklar; tryck på en ruta så "
        "öppnas vyn i stor storlek, som pennstreck du kan sudda, flytta och rita om. "
        "Konturer, skuggor och hjälplinjer ligger på egna lager; hjälplinjerna är släckta "
        "tills du tänder dem i lagerpanelen."
    )
    return Bok("Kroppen", "Kroppen", intro, sidor, tabs, stil, skugga, pen)


def figurer(
    modeller: Path, poser: Path, person: str | None = None, personer: Path | None = None
) -> tuple[dict[str, Modell], dict]:
    """The figure in every pose of the file ``poser``, by "tema/ställning",
    and the file's contents. With ``person`` the poses are taken by that
    person, made beforehand and kept in the folder ``personer``, and the
    book is named after them."""
    import tomllib

    import numpy as np

    from .mesh import load_obj
    from .pose import Skelett, join, place, pose

    data = tomllib.loads(Path(poser).read_text(encoding="utf-8"))
    if personer:
        data["personmapp"] = str(Path(personer).resolve())
    if person:
        data["person"] = person
        folder = Path(poser).parent / data.get("personmapp", "modeller/personer")
        if not (folder / f"{person}.obj").exists():
            raise ValueError(f"Hittar inte personen {person} i {folder}.")
        described = tomllib.loads((folder / f"{person}.toml").read_text(encoding="utf-8"))
        data["titel"] = f"{data.get('titel', 'Rörelser')} {described.get('namn', person)}"
    files = {"kvinna": "figur", "man": "man"}
    loaded: dict[str, tuple] = {}

    def figure(who: str) -> tuple:
        if who not in loaded:
            mesh = load_obj(Path(modeller) / f"{files[who]}.obj")
            beside = (Path(modeller) / f"{files[who]}.toml").read_text(encoding="utf-8")
            described = tomllib.loads(beside)
            skelett = Skelett.from_toml(described["skelett"])
            loaded[who] = (mesh, skelett, skelett.weights(mesh))
        return loaded[who]

    out = {}
    people: dict[str, tuple] = {}
    for tema, theme in data.items():
        if not isinstance(theme, dict):  # the file's own keys, such as titel
            continue
        for key, stallning in theme.get("stallning", {}).items():
            if "person" in stallning or ("ben" in stallning and "person" in data):
                # a person made beforehand, with hair and parts; posed if the pose has bones
                who = stallning.get("person", data.get("person"))
                if who not in people:
                    folder = Path(poser).parent / data.get("personmapp", "modeller/personer")
                    if not (folder / f"{who}.obj").exists():
                        raise ValueError(f"Hittar inte personen {who} i {folder}.")
                    made = load_model(folder / f"{who}.obj")
                    people[who] = (made, follow(made) if made.skelett else None)
                made, follows = people[who]
                if "ben" in stallning:
                    made = in_pose(made, stallning["ben"], follows)
                stallning.setdefault("namn", made.namn)  # the person's own name on the pages
                out[f"{tema}/{key}"] = replace(made, namn=stallning["namn"])
                continue
            if "vaxt" in stallning:  # a plant, built from its parts
                from .vaxt import build as grow

                posed = grow(stallning["vaxt"], **stallning.get("matt", {}))
            elif "fagel" in stallning:  # a bird, built the same way
                from .fagel import build as hatch

                posed = hatch(stallning["fagel"])
            elif "fil" in stallning:  # a model that already stands in its pose
                posed = load_obj(Path(modeller) / stallning["fil"])
            elif "ben" in stallning:  # one figure: the woman
                posed = pose(*figure("kvinna"), stallning["ben"])
            else:  # a pair, each with a pose and a place on the floor
                placed = []
                for who in files:
                    if who not in stallning:
                        continue
                    one = stallning[who]
                    mesh, skelett, weights = figure(who)
                    stood = pose(mesh, skelett, weights, one.get("ben", {}))
                    placed.append(
                        place(
                            stood,
                            skelett,
                            one.get("plats", (0.0, 0.0)),
                            one.get("vand", 0.0),
                            one.get("hojd", 0.0),
                        )  # fmt: skip
                    )
                posed = join(placed)
            mitt = (posed.points.min(0) + posed.points.max(0)) / 2
            radie = float(np.linalg.norm(posed.points - mitt, axis=1).max())
            out[f"{tema}/{key}"] = Modell(stallning.get("namn", key), posed, tuple(mitt), radie)
    return out, data


def rorelser(
    poser: dict, stil: Stil = Stil.blyerts, skugga: float = 0.6, pen: Pen = Pen.FINELINER_2
) -> Bok:
    """Poses by theme: a theme's page shows its poses, a pose's page shows it
    from all around and from above, and each small view opens as a page."""
    titel = poser.get("titel", "Rörelser")
    poser_text = poser.get("inledning", "")
    poser_angles = poser.get("vinklar", [])  # the views of each pose, turn and tilt
    turned = poser.get("vridning", 35)  # how the small picture of a pose is turned
    poser = {k: t for k, t in poser.items() if isinstance(t, dict)}
    sidor = [Sida("start", titel, "start", 1, "innehall")]
    tabs = [Tab("Start", "start", "start")]
    angles = [(v, 0) for v in range(0, 360, 45)] + [(v, 35) for v in (0, 90, 180, 270)]
    angles = [tuple(a) for a in poser_angles] or angles
    every = angles
    for tema, theme in poser.items():
        stallningar = theme.get("stallning", {})
        if not stallningar:
            continue
        # a theme may have its own views, and show a part of its models (del)
        angles = [tuple(a) for a in theme.get("vinklar", [])] or every
        part = theme.get("del", "")
        top = f"{tema}/alla"
        sidor.append(
            Sida(
                top,
                theme.get("namn", tema),
                tema,
                1,
                "karta",
                kolumner=min(3, len(stallningar)),
                note="Tryck på en ställning för att se den från alla håll.",
            )  # fmt: skip
        )
        tabs.append(Tab(theme.get("flik", theme.get("namn", tema)[:7]), tema, top))
        for key, stallning in stallningar.items():
            modell = f"{tema}/{key}"
            over = f"{modell}/alla"
            name = stallning.get("namn", key)
            sidor.append(
                Sida(
                    over,
                    name,
                    tema,
                    2,
                    "karta",
                    modell=modell,
                    vridning=theme.get("vridning", turned),
                    lutning=5,
                    kolumner=min(4, len(angles)),
                    upp=top,
                    text=stallning.get("text", ""),
                    del_=part,
                )  # fmt: skip
            )
            for vridning, lutning in angles:
                view = view_name(vridning, lutning)
                sidor.append(
                    Sida(
                        f"{modell}/{vridning}/{lutning}",
                        f"{name}: {view[0].lower()}{view[1:]}",
                        tema,
                        modell=modell,
                        vridning=vridning,
                        lutning=lutning,
                        note=_note(vridning, lutning),
                        upp=over,
                        del_=part,
                    )  # fmt: skip
                )
    names = ", ".join(t.get("namn", k).lower() for k, t in poser.items())
    intro = poser_text or (
        f"Kroppen i ställningar ur {names}. Varje tema har en sida med sina ställningar; "
        "tryck på en så visas den runt om och uppifrån i små vyer, och varje liten vy "
        "öppnas i stor storlek, som pennstreck du kan sudda, flytta och rita om. "
        "Ställningarna är satta för hand efter beskrivningar och är inte granskade av "
        "någon utövare."
    )
    return Bok(titel, titel, intro, sidor, tabs, stil, skugga, pen)
