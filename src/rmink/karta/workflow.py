"""A map's rounds: put it on the tablet, answer what is drawn on it, take the choice.

   rmink/
     Karta/
       Kungsholmen              the map to draw on; its ink is never touched
       Svar Kungsholmen 01      the answers, each round a notebook of its own

A map of Sweden (kind "sverige") is answered otherwise: a ring on it fetches a map of
that place in detail, which is put beside it and watched from then on.

A map straight under rmink/, where the first ones were put, is found there too.

Over the cable the tablet often drops out when it sleeps, so every step is tried a
few times. Which ink has been answered is kept on this computer.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from rmink import transport
from rmink.devices import DeviceProfile, config_dir, get_device
from rmink.drawing.workflow import RMINK_FOLDER, make_folders, safe_name
from rmink.karta import hand, own, places, sverige
from rmink.karta import theme as themes
from rmink.karta.build import around, build_answers, build_map
from rmink.karta.fetch import NoNet, covering, extract, world_map
from rmink.karta.read import (
    MapPage,
    Mark,
    Reading,
    chosen,
    picture,
    read,
    record,
    same_place,
    work_out,
)
from rmink.karta.streets import Streets
from rmink.karta.tiles import KartaError, Tiles, lonlat, world
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.transport import Transport

FOLDER = f"{RMINK_FOLDER}/Karta"
PLACES = (FOLDER, RMINK_FOLDER)  # where a map may be
TRIES = 5
WAIT = 3.0  # seconds between tries
AWAY = "borttagna"  # the maps that are no longer on the tablet
ASLEEP = "Plattan svarar inte. Väck den, och dra ur kabeln och sätt i den igen om det inte hjälper."


def way(via: str | None) -> Transport:
    """The transport named, or the one in use."""
    try:
        found = transport.open(via) if via else transport.default()
    except transport.TransportError as e:
        raise KartaError(str(e)) from e
    if found is None:
        raise KartaError(
            "Ingen väg till plattan är vald. Ange --via usb, --via cloud eller --via folder:MAPP."
        )
    return found


def patiently(call: Callable, tries: int = TRIES, wait: float = WAIT):
    """``call()``, again a few times when the tablet does not answer."""
    for left in range(tries - 1, -1, -1):
        try:
            return call()
        except (transport.NotFoundError, transport.AuthError, transport.ExistsError):
            raise
        except transport.TransportError as e:
            if not left:
                raise KartaError(f"{ASLEEP} ({e})") from e
            time.sleep(wait)


# --- what this computer remembers of a map ------------------------------------------------


def _states() -> Path:
    return config_dir() / "karta"


@dataclass
class State:
    """Which map file a map was made from, and what on it has been answered."""

    name: str
    tiles: str = ""
    device: str = "rm2"
    answered: list[str] = field(default_factory=list)
    codes: dict[str, str] = field(default_factory=dict)
    records: list[dict] = field(default_factory=list)
    choices: list[dict] = field(default_factory=list)
    number: int = 0  # of the latest answers
    waiting: bool = False  # the latest answers have ways to choose between
    kind: str = "karta"  # or "sverige"
    theme: str = ""  # its own, or what the maps fetched from a map of Sweden get
    centre: list[float] = field(default_factory=list)  # lon, lat
    listed: bool = False  # a sheet to start from has been written for it

    @property
    def shelters(self) -> Path:
        return _data() / f"{safe_name(self.name)}.skyddsrum.json"

    @property
    def path(self) -> Path:
        return _states() / f"{safe_name(self.name)}.json"

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".tmp")
        new.write_text(json.dumps(self.__dict__, ensure_ascii=False, indent=1), "utf-8")
        new.replace(self.path)

    @classmethod
    def load(cls, name: str | None) -> State:
        """The map called ``name``, or the one made last."""
        if name:
            path = cls(name).path
        else:
            made = sorted(_states().glob("*.json"), key=lambda p: p.stat().st_mtime)
            if not made:
                raise KartaError("Ingen karta är gjord än. Gör en med `rmink karta ny`.")
            path = made[-1]
        if not path.is_file():
            raise KartaError(f'Ingen karta heter "{name}". Gör den med `rmink karta ny`.')
        known = json.loads(path.read_text("utf-8"))
        return cls(**{k: v for k, v in known.items() if k in cls.__dataclass_fields__})

    @classmethod
    def every(cls) -> list[State]:
        """All the maps made on this computer, the latest first."""
        made = sorted(_states().glob("*.json"), key=lambda p: -p.stat().st_mtime)
        if not made:
            raise KartaError("Ingen karta är gjord än. Gör en med `rmink karta ny`.")
        return [cls.load(json.loads(p.read_text("utf-8"))["name"]) for p in made]

    def forget(self) -> None:
        """Put what is known of the map away: it has been removed from the tablet. Nothing
        is lost, and it is taken out again if the map comes back (see :func:`present`)."""
        self.save()
        away = _states() / AWAY / self.path.name
        away.parent.mkdir(exist_ok=True)
        self.path.replace(away)

    def open_tiles(self) -> Tiles:
        if not Path(self.tiles).is_file():
            raise KartaError(f"Kartfilen {self.tiles} finns inte längre. Ange den med --kartdata.")
        return Tiles(Path(self.tiles))


# --- the map --------------------------------------------------------------------------------


def _write(pdf: bytes, title: str, output: Path, device: DeviceProfile) -> Path:
    import pymupdf

    uuids = UuidFactory()
    pages = [RmdocPage(b"") for _ in pymupdf.open("pdf", pdf)]
    write_rmdoc(output, title, pages, [str(uuids()) for _ in pages], uuids(), device,
                str(uuids()), pdf=pdf)  # fmt: skip
    return output


def new(
    name: str, kartdata: Path, output: Path, device: str = "rm2", centre=None, radius_km=None,
    theme: str | None = None, tell: Callable[[str], None] = lambda _: None,
) -> Path:  # fmt: skip
    """A map document of the ground around ``centre`` (lon, lat), and its memory."""
    kartdata = Path(kartdata).expanduser().resolve()
    if not kartdata.is_file():
        raise KartaError(f"Det finns ingen kartfil {kartdata}.")
    profile = get_device(device)
    chosen_theme = themes.load(theme)
    state = State(name, str(kartdata), device, codes=dict(chosen_theme.koder),
                  centre=list(centre or []), theme=theme or "")  # fmt: skip
    tiles = Tiles(kartdata)
    pdf = build_map(tiles, name, profile, centre, radius_km, chosen_theme,
                    lambda area: _lay(state, tiles, area, chosen_theme, tell))  # fmt: skip
    path = _write(pdf, safe_name(name), Path(output), profile)
    state.save()
    return path


MORE = 0.6  # km round a map that its streets and shelters are fetched for too


def _lay(state: State, tiles: Tiles, area, theme: themes.Theme, tell) -> places.Places:
    """The places of the theme's layers. The shelters are fetched anew each time a map is
    made; those from before are used when they cannot be."""
    if places.SHELTER in theme.lager:
        (west, north), (east, south) = lonlat(*area[:2]), lonlat(*area[2:])
        lat = (north + south) / 2
        radius = (north - south) / 2 * 111.32 + MORE
        try:
            n = places.fetch_shelters(around((west + east) / 2, lat, radius), state.shelters)
            tell(f"{n} skyddsrum på kartan och strax utanför.")
        except KartaError as e:
            old = state.shelters.is_file()
            tell(f"{e} " + ("De som hämtades förut används." if old else
                            "Kartan görs utan skyddsrum."))  # fmt: skip
    sheets = own.load()
    mine, lost = own.lay(sheets, tiles, area, _town(tiles, area) if sheets.rows else ())
    if sheets.rows:
        tell(f"{len(mine)} av {len(sheets.rows)} egna platser ligger på kartan.")
    for said in [*sheets.wrong[:5], *lost[:5]]:
        tell(f"  obs: {said}")
    if len(sheets.wrong) > 5 or len(lost) > 5:
        tell("  Fler rader att rätta: kör `rmink karta platser`.")
    return places.collect(tiles, area, theme.lager, state.shelters, mine)


def _town(tiles: Tiles, area) -> list[str]:
    """The town the area lies in, when the map of Sweden is here to ask."""
    overview = _data() / "sverige.pmtiles"
    middle = lonlat((area[0] + area[2]) / 2, (area[1] + area[3]) / 2)
    try:
        return [sverige.nearest_town(Tiles(overview), *middle, reach=12_000)]
    except (OSError, KartaError):
        return []


def _nearby(state: State, tiles: Tiles, at, theme: themes.Theme) -> tuple[list[dict], str]:
    """What is near a place (0 to 1), and who says so."""
    lon, lat = lonlat(*at)
    area, sheets = around(lon, lat, places.REACH / 1000), own.load()
    if not (theme.lager or sheets.rows):
        return [], ""
    mine, _ = own.lay(sheets, tiles, area, _town(tiles, area) if sheets.rows else ())
    laid = places.collect(tiles, area, theme.lager, state.shelters, mine)
    try:
        return places.near(tiles, laid, at), laid.credit
    except KartaError:  # no streets there
        return [], ""


def _data() -> Path:
    return _states() / "data"


def new_sverige(
    output: Path, name: str = "Sverige", device: str = "rm2", theme: str | None = None,
    kartdata: Path | None = None, tell: Callable[[str], None] = lambda _: None,
) -> Path:  # fmt: skip
    """A map of Sweden to leaf down in. Its tiles are fetched the first time."""
    themes.load(theme)  # to hear about a wrong one now, not at the first ring
    profile = get_device(device)
    tiles = Path(kartdata).expanduser().resolve() if kartdata else _data() / "sverige.pmtiles"
    if not tiles.is_file():
        tell("Letar upp den senaste världskartan ...")
        extract(world_map(), sverige.wanted(), sverige.bounds(), tiles, tell)
    near = tiles if kartdata else _data() / "stader.pmtiles"
    if not near.is_file():
        wanted = sverige.wanted_closer(Tiles(tiles))
        if wanted:
            tell("Hämtar städerna, så att stadsdelarna syns med namn ...")
            extract(world_map(), wanted, sverige.bounds(), near, tell)
    tell("Ritar sidorna. Det tar några minuter ...")
    pdf = sverige.build_overview(Tiles(tiles), name, profile,
                                 Tiles(near) if near.is_file() else None)  # fmt: skip
    path = _write(pdf, safe_name(name), Path(output), profile)
    state = State.load(name) if State(name).path.is_file() else State(name)
    state.tiles, state.device, state.kind, state.theme = str(tiles), device, "sverige", theme or ""
    state.save()
    return path


RADIUS = 2.0  # km from the middle of a fetched map to its edge
ASIDE = 0.8  # km: a ring this near the middle of a map there is asks for the same one


def fetch_map(
    lon: float, lat: float, device: str = "rm2", theme: str | None = None,
    overview: Tiles | None = None, tell: Callable[[str], None] = lambda _: None,
) -> tuple[State, Path]:  # fmt: skip
    """A map in detail of the ground round a place, with tiles fetched for it."""
    area = around(lon, lat, RADIUS + MORE)  # streets a little outside it too
    (west, north), (east, south) = lonlat(*area[:2]), lonlat(*area[2:])
    part = _data() / f"{lat:.4f}_{lon:.4f}.pmtiles"
    if not part.is_file():
        wanted = [t for zoom in (14, 15) for t in covering(area, zoom)]
        extract(world_map(), wanted, (west, south, east, north), part, tell)
    tiles = Tiles(part)
    Streets(tiles, around(lon, lat, 1.0))  # says so when there are none
    name = _free_name(sverige.name_of(tiles, overview, lon, lat))
    output = Path(tempfile.mkdtemp(prefix="rmink-karta-")) / f"{safe_name(name)}.rmdoc"
    if themes.load(theme).lager:
        _start_list(tiles, lon, lat, name, tell)
    tell(f"Ritar kartan {name} ...")
    path = new(name, part, output, device, (lon, lat), RADIUS, theme, tell)
    made = State.load(name)
    made.listed = True
    made.save()
    return made, path


def _start_list(tiles: Tiles, lon: float, lat: float, name: str, tell) -> None:
    """The sheet for a fetched map. That it cannot be written must not stop the map."""
    try:
        path = own.start_list(tiles, around(lon, lat, RADIUS), safe_name(name))
    except OSError as e:
        tell(f"  obs: listan med platser gick inte att skriva: {e}")
        return
    if path:
        tell(f"Excel-listan {path.name} ligger i {path.parent}.")


def start_lists(states: list[State], tell: Callable[[str], None]) -> None:
    """The sheets for maps fetched before there were any. Once each: one that has been
    thrown away does not come back."""
    for s in states:
        fetched = s.centre and not s.listed and Path(s.tiles).parent == _data().resolve()
        if fetched and Path(s.tiles).is_file() and themes.load(s.theme or None).lager:
            _start_list(s.open_tiles(), *s.centre, s.name, tell)
            s.listed = True
            s.save()


def _free_name(name: str) -> str:
    used, n = name, 1
    while State(used).path.is_file():
        n += 1
        used = f"{name} {n}"
    return used


def send(path: Path, title: str, via: Transport) -> str:
    def put() -> str:
        try:
            via.ls(FOLDER)
        except transport.NotFoundError:
            try:
                make_folders(via, FOLDER)
            except transport.TransportError as e:  # over the cable no folder can be made
                raise KartaError(str(e)) from e
        return f"{FOLDER}/{via.put(path, folder=FOLDER, name=title)}"

    return patiently(put)


# --- the answers ---------------------------------------------------------------------------


@dataclass
class Round:
    """What a look at the map came to."""

    answers: list[dict] = field(default_factory=list)
    records: list[dict] = field(default_factory=list)
    choice: dict | None = None
    sent: str = ""
    path: Path | None = None
    usd: float = 0.0
    notes: list[str] = field(default_factory=list)
    name: str = ""  # of the map
    maps: list[State] = field(default_factory=list)  # fetched for a ring on Sweden

    @property
    def empty(self) -> bool:
        return not (self.answers or self.records or self.choice or self.maps)


def can_read_hand() -> bool:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _get(via: Transport, title: str) -> bytes:
    """The notebook from the first place it is found in."""
    for folder in PLACES[:-1]:
        try:
            return via.get(f"{folder}/{title}")
        except transport.NotFoundError:
            pass
    return via.get(f"{PLACES[-1]}/{title}")


def fetch(via: Transport, title: str, device: DeviceProfile) -> Reading:
    try:
        return read(patiently(lambda: _get(via, title)), device)
    except transport.NotFoundError as e:
        raise KartaError(f'"{title}" finns inte i {FOLDER} på plattan.') from e


def _known(state: State, reading: Reading, tiles: Tiles) -> tuple[list[dict], int]:
    """The records of symbols still on the map, and how many have been rubbed out since.

    Records from before they had an id, a number or an address get them here."""
    marks = {page.id(m): (page, m) for page in reading.pages for m in page.marks}
    kept, gone = [], 0
    for nr, old in enumerate(state.records, 1):
        r = {"nr": nr} | old
        if "id" not in r:
            r["id"] = next((i for i, (p, m) in marks.items() if same_place(p, m, r)), "")
            if r["id"]:
                page, mark = marks[r["id"]]
                fresh = record(tiles, page, mark, reading.theme)
                r |= {k: fresh[k] for k in ("nära", "från") if k in fresh}
        there = r["id"] in marks
        gone += not there and not r.get("borttagen")
        r["borttagen"] = not there
        state.records[nr - 1] = r
        if there:
            kept.append(r)
    return kept, gone


def new_marks(reading: Reading, state: State) -> list[tuple[MapPage, dict[str, Mark]]]:
    """The symbols not answered yet, named f1, f2 (questions) and s1, s2 on each page."""
    out = []
    for page in reading.pages:
        ids, count = {}, {"f": 0, "s": 0}
        for mark in page.marks:
            if page.id(mark) in state.answered:
                continue
            kind = "f" if mark.what in ("linje", "väg") else "s"
            count[kind] += 1
            ids[f"{kind}{count[kind]}"] = mark
        if ids:
            out.append((page, ids))
    return out


def describe(page: MapPage, ids: dict[str, Mark]) -> str:
    """The symbols in words, for whoever reads the handwriting."""
    w, h = page.box[2] + 40, page.box[3] + 180
    place = lambda p: f"{p[0] / w:.0%} from the left, {p[1] / h:.0%} from the top"  # noqa: E731
    english = {
        "kryss": "cross",
        "ring": "ring",
        "ruta": "square",
        "pil": "arrow",
        "linje": "line",
        "väg": "way",
    }
    return "\n".join(
        f"- {name}: a {english[m.what]}"
        + (" (small: may be a letter)" if m.unsure else "")
        + (f' ("från" is its end about {place(m.points[0])})' if name[0] == "f" else "")
        for name, m in ids.items()
    )


def _named(text: str, codes: dict[str, str]) -> str:
    """A code with what it means: "A1" is "A1 Hem"."""
    found = re.match(r"([A-ZÅÄÖ]\d{1,2})\b", text.upper())
    if found and (means := codes.get(found.group(1))):
        return f"{found.group(1)} {means}"
    return text


def answer(
    state: State,
    reading: Reading,
    via: Transport | None,
    texts: dict[str, dict] | None = None,
    use_claude: bool = True,
    client=None,
    folder: Path | None = None,
    tell: Callable[[str], None] = lambda _: None,
) -> Round:
    """Work out what is new on the map and leave the answers on the tablet.

    ``texts`` is handwriting someone has read already, by page key. Ink counts as
    answered only once the answers have arrived."""
    out = Round(name=state.name)
    todo = new_marks(reading, state)
    if not todo:
        return out
    if reading.kind == sverige.KIND:
        return _answer_sverige(state, todo, via, out, folder, tell)
    tiles, device = state.open_tiles(), get_device(state.device)
    reads = use_claude and (client is not None or can_read_hand())
    if texts is None and use_claude and not reads:
        out.notes.append(
            "Handstilen lästes inte: ANTHROPIC_API_KEY är inte satt. Punkterna heter A och B."
        )
    codes, done, letters, credit = dict(state.codes), [], [], ""
    for page, ids in todo:
        said = hand.clean((texts or {}).get(page.key))
        if texts is None and reads:
            try:
                png = picture(reading, page, ids)
                said, usd = hand.read_page(png, describe(page, ids), client, reading.theme.koder)
                out.usd += usd
            except Exception as e:  # the answer matters more than its names
                out.notes.append(f"Handstilen på {page.title} gick inte att läsa: {e}")
        codes |= said["koder"]
        for name, mark in ids.items():
            written = said["märken"].get(name, {})
            if mark.unsure and written.get("bokstav"):
                letters.append(page.id(mark))
                continue
            try:
                if name[0] == "f":
                    a = work_out(tiles, page, mark)
                    a["namn"] = [_named(written.get("från", "A"), codes),
                                 _named(written.get("till", "B"), codes)]  # fmt: skip
                    a["fråga"] = said["fråga"]
                    if places.SHELTER in reading.theme.lager:
                        a["närmast"] = []
                        for end in (a["från"], a["till"]):
                            found, whose = _nearby(state, tiles, end, reading.theme)
                            credit = credit or whose
                            first = (f for f in found if f["lager"] == places.SHELTER)
                            a["närmast"].append(next(first, None))
                    out.answers.append(a)
                else:
                    text = written.get("text", "")
                    code = themes.CODE.match(text.upper())
                    r = record(tiles, page, mark, reading.theme) | {"text": text}
                    r["betyder"] = codes.get(code.group(0), "") if code else ""
                    r["grad"] = reading.theme.grade(text)
                    r["närmast"], whose = _nearby(state, tiles, world(r["lon"], r["lat"]),
                                                  reading.theme)  # fmt: skip
                    credit = credit or whose
                    out.records.append(r)
            except KartaError as e:
                out.notes.append(f"{page.title}: {e}")
                letters.append(page.id(mark))
                continue
            done.append(page.id(mark))
    if letters and via is not None:  # not to be asked about again
        state.answered += letters
        state.save()
    if not (out.answers or out.records):
        return out
    every = []
    if out.records:
        known, gone = _known(state, reading, tiles)
        if gone:
            out.notes.append(f"{gone} tidigare {'symbol' if gone == 1 else 'symboler'} är suddade.")
        for nr, r in enumerate(out.records, len(state.records) + 1):
            r["nr"] = nr
        every = known + [r | {"ny": True} for r in out.records]
    number = state.number + 1
    title = f"Svar {safe_name(state.name)} {number:02d}"
    folder = folder or Path(tempfile.mkdtemp(prefix="rmink-karta-"))
    pdf = build_answers(tiles, title, out.answers, every, device, credit)
    for r in out.records:  # the ways there are drawn now, and not kept
        r["närmast"] = [{k: v for k, v in f.items() if k != "punkter"} for f in r["närmast"]]
    out.path = _write(pdf, title, folder / f"{title}.rmdoc", device)
    if via is not None:
        out.sent = send(out.path, title, via)
        state.number = number
        state.waiting = any(len(a["vägar"]) > 1 for a in out.answers)
        state.codes = codes
        state.answered += done
        state.records += out.records
        state.save()
    return out


def _answer_sverige(
    state: State, todo, via: Transport | None, out: Round, folder: Path | None, tell
) -> Round:
    """A ring on Sweden is a map in detail, a line the distance as the crow flies."""
    tiles, device = state.open_tiles(), get_device(state.device)

    def settled(page: MapPage, mark: Mark) -> None:
        if via is not None:
            state.answered.append(page.id(mark))
            state.save()

    lines = []
    for page, ids in todo:
        for mark in ids.values():
            ends = [lonlat(*page.ground(p)) for p in mark.points]
            if mark.what in ("linje", "väg"):
                far = sum(sverige.metres(a, b) for a, b in zip(ends, ends[1:], strict=False))
                names = [sverige.nearest_town(tiles, *p) for p in (ends[0], ends[-1])]
                if not all(names) or names[0] == names[1]:
                    names = ["A", "B"]
                out.answers.append({
                    "typ": "linje", "where": page.title, "area": page.area, "rakt": far,
                    "från": page.ground(mark.points[0]), "till": page.ground(mark.points[-1]),
                    "vägar": [], "namn": names,
                })  # fmt: skip
                lines.append((page, mark))
                continue
            if mark.what not in ("ring", "ruta"):
                out.notes.append("Kryss och pilar läses på detaljkartorna, inte på Sverige.")
            elif page.info["depth"] < sverige.NEAR:
                out.notes.append(f"{page.title}: gå närmare innan du ringar in en plats.")
            elif near := _made_near(*ends[0]):
                if via is None or _there(via, near.name):
                    out.notes.append(f'Det finns redan en karta där: "{near.name}".')
                else:
                    _send_again(near, via, tell)
                    out.maps.append(near)
            else:
                try:
                    tell(f"Ringen på {page.title}: en detaljkarta ska hämtas.")
                    made, path = fetch_map(*ends[0], state.device, state.theme or None, tiles, tell)
                    _send_made(made, path, via, tell)
                    out.maps.append(made)
                except NoNet as e:  # the ring is still there the next time
                    out.notes.append(f"{e} Ringen väntar tills datorn har nät.")
                    continue
                except KartaError as e:
                    out.notes.append(f"{page.title}: {e}")
            settled(page, mark)
    if out.answers:
        number = state.number + 1
        title = f"Svar {safe_name(state.name)} {number:02d}"
        folder = folder or Path(tempfile.mkdtemp(prefix="rmink-karta-"))
        pdf = build_answers(tiles, title, out.answers, [], device)
        out.path = _write(pdf, title, folder / f"{title}.rmdoc", device)
        if via is not None:
            out.sent = send(out.path, title, via)
            state.number = number
        for page, mark in lines:
            settled(page, mark)
    return out


class NotSent(transport.TransportError):
    """The tablet went away before a fetched map arrived."""


def _send_made(made: State, path: Path, via: Transport | None, tell) -> None:
    if via is None:
        return
    try:
        sent = send(path, path.stem, via)
    except KartaError as e:
        made.path.unlink()  # or the ring would be taken for answered
        raise NotSent(str(e)) from e
    tell(f"Kartan ligger på plattan: {sent}")


def _there(via: Transport, name: str) -> bool:
    """Whether a map made before is still on the tablet."""

    def listed() -> bool:
        for folder in PLACES:
            try:
                if any(e.name == safe_name(name) and not e.folder for e in via.ls(folder)):
                    return True
            except transport.NotFoundError:
                pass
        return False

    try:
        return patiently(listed)
    except KartaError as e:
        raise NotSent(str(e)) from e


def _send_again(state: State, via: Transport, tell) -> None:
    """Put a map that was removed from the tablet there again, clean."""
    tell(f"Kartan {state.name} finns på datorn men inte på plattan. Den läggs dit igen.")
    profile, title = get_device(state.device), safe_name(state.name)
    theme, tiles = themes.load(state.theme or None), state.open_tiles()
    pdf = build_map(tiles, state.name, profile, tuple(state.centre), RADIUS, theme,
                    lambda area: _lay(state, tiles, area, theme, tell))  # fmt: skip
    path = _write(pdf, title, Path(tempfile.mkdtemp()) / f"{title}.rmdoc", profile)
    try:
        send(path, title, via)
    except KartaError as e:
        raise NotSent(str(e)) from e


def _made_near(lon: float, lat: float) -> State | None:
    for s in State.every():
        if s.centre and sverige.metres(s.centre, (lon, lat)) < ASIDE * 1000:
            return s
    return None


def take_choice(state: State, via: Transport) -> dict | None:
    """The way ringed on the latest answers, the first time it is seen."""
    if not state.waiting:
        return None
    title = f"Svar {safe_name(state.name)} {state.number:02d}"
    try:
        reading = fetch(via, title, get_device(state.device))
    except KartaError:
        return None
    for page in reading.pages:
        if (n := chosen(page)) is None:
            continue
        way_ = page.info["vägar"][n - 1]
        choice = {"svar": title, "väg": n, "namn": page.info["namn"], **way_}
        state.choices.append(choice)
        state.waiting = False
        state.save()
        return choice
    return None


def look(state: State, via: Transport, **kw) -> Round:
    """One round: take the choice on the latest answers, then answer what is new."""
    choice = take_choice(state, via)
    reading = fetch(via, safe_name(state.name), get_device(state.device))
    out = answer(state, reading, via, **kw)
    out.choice = choice
    return out


def present(via: Transport) -> tuple[list[State], list[str]]:
    """The maps to watch, and the names of those just forgotten because they have been
    removed from the tablet. When it does not answer, or has no maps at all, every map is
    still to be watched: that says nothing about what was removed."""

    def listed() -> set[str]:
        out = set()
        for folder in PLACES:
            try:
                out |= {e.name for e in via.ls(folder) if not e.folder}
            except transport.NotFoundError:
                pass
        return out

    try:
        there = patiently(listed, tries=2)
    except KartaError:
        return State.every(), []
    for path in sorted((_states() / AWAY).glob("*.json")):
        if path.stem in there and not (_states() / path.name).exists():
            path.replace(_states() / path.name)
    states = State.every()
    if not any(safe_name(s.name) in there for s in states):
        return states, []
    gone = [s for s in states if safe_name(s.name) not in there]
    for s in gone:
        s.forget()
    return [s for s in states if s not in gone], [s.name for s in gone]


def watch(
    states: State | list[State], via: Transport, pause: float = 8.0, rounds: int | None = None, **kw
):
    """Look at one map or several again and again, and give each round that came to
    something, or a word about the tablet. New ink is answered once it has stood still
    between two looks: then the question is finished."""
    watched = [states] if isinstance(states, State) else list(states)
    looks: dict[str, _Look] = {}
    awake, n = True, 0
    while rounds is None or n < rounds:
        n += 1
        for state in list(watched):
            seen = looks.setdefault(state.name, _Look())
            try:
                reading = seen.read(via, state)
                if not awake:
                    yield "Plattan svarar igen."
                awake = True
                if reading.print == seen.before:
                    if new_marks(reading, state):
                        out = answer(state, reading, via, **kw)
                        if not out.empty or out.notes != seen.notes:
                            yield out
                        seen.notes = out.notes
                        watched += out.maps
                    elif choice := take_choice(state, via):
                        yield Round(choice=choice, name=state.name)
                seen.before = reading.print
            except transport.NotFoundError as e:
                watched.remove(state)
                if not watched:
                    raise KartaError(f'"{state.name}" finns inte i {FOLDER} på plattan.') from e
                state.forget()
                yield f'"{state.name}" är borttagen på plattan och vaktas inte längre.'
            except transport.AuthError as e:
                raise KartaError(str(e)) from e
            except (transport.TransportError, OSError):
                if awake:
                    yield ASLEEP + " Jag fortsätter försöka."
                awake = False
                break  # no use asking for the next map
        if rounds is None or n < rounds:
            time.sleep(pause)


class _Look:
    """What was seen of a map the last time, so that one that has not changed is not
    fetched again: the one of Sweden is large, and the tablet packs it each time."""

    def __init__(self) -> None:
        self.before: str | None = None
        self.notes: list[str] = []
        self.reading: Reading | None = None
        self.stamp: str | None = None
        self.fetched = 0  # times since the stamp changed

    def read(self, via: Transport, state: State) -> Reading:
        title, stamp = safe_name(state.name), None
        if ask := getattr(via, "stamp", None):
            stamp = next((s for f in PLACES if (s := ask(f"{f}/{title}"))), None)
        if not stamp or stamp != self.stamp:
            self.fetched = 0
        self.stamp = stamp
        # fetched twice: the tablet may say that it has changed before the ink is in the file
        if self.fetched < 2 or self.reading is None:
            self.reading = read(_get(via, title), get_device(state.device))
            self.fetched += 1
        return self.reading
