"""A map's rounds: put it on the tablet, answer what is drawn on it, take the choice.

   rmink/
     Karta/
       Kungsholmen              the map to draw on; its ink is never touched
       Svar Kungsholmen 01      the answers, each round a notebook of its own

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
from rmink.karta import hand
from rmink.karta import theme as themes
from rmink.karta.build import build_answers, build_map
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
from rmink.karta.tiles import KartaError, Tiles
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.transport import Transport

FOLDER = f"{RMINK_FOLDER}/Karta"
PLACES = (FOLDER, RMINK_FOLDER)  # where a map may be
TRIES = 5
WAIT = 3.0  # seconds between tries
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
    theme: str | None = None,
) -> Path:  # fmt: skip
    """A map document of the ground around ``centre`` (lon, lat), and its memory."""
    kartdata = Path(kartdata).expanduser().resolve()
    if not kartdata.is_file():
        raise KartaError(f"Det finns ingen kartfil {kartdata}.")
    profile = get_device(device)
    chosen_theme = themes.load(theme)
    pdf = build_map(Tiles(kartdata), name, profile, centre, radius_km, chosen_theme)
    path = _write(pdf, safe_name(name), Path(output), profile)
    State(name, str(kartdata), device, codes=dict(chosen_theme.koder)).save()
    return path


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

    @property
    def empty(self) -> bool:
        return not (self.answers or self.records or self.choice)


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
    english = {"kryss": "cross", "ring": "ring", "pil": "arrow", "linje": "line", "väg": "way"}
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
) -> Round:
    """Work out what is new on the map and leave the answers on the tablet.

    ``texts`` is handwriting someone has read already, by page key. Ink counts as
    answered only once the answers have arrived."""
    out = Round(name=state.name)
    todo = new_marks(reading, state)
    if not todo:
        return out
    tiles, device = state.open_tiles(), get_device(state.device)
    reads = use_claude and (client is not None or can_read_hand())
    if texts is None and use_claude and not reads:
        out.notes.append(
            "Handstilen lästes inte: ANTHROPIC_API_KEY är inte satt. Punkterna heter A och B."
        )
    codes, done, letters = dict(state.codes), [], []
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
                    out.answers.append(a)
                else:
                    text = written.get("text", "")
                    code = themes.CODE.match(text.upper())
                    r = record(tiles, page, mark, reading.theme) | {"text": text}
                    r["betyder"] = codes.get(code.group(0), "") if code else ""
                    r["grad"] = reading.theme.grade(text)
                    out.records.append(r)
            except KartaError as e:
                out.notes.append(f"{page.title}: {e}")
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
    pdf = build_answers(tiles, title, out.answers, every, device)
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


def watch(
    states: State | list[State], via: Transport, pause: float = 8.0, rounds: int | None = None, **kw
):
    """Look at one map or several again and again, and give each round that came to
    something, or a word about the tablet. New ink is answered once it has stood still
    between two looks: then the question is finished."""
    watched = [states] if isinstance(states, State) else list(states)
    before: dict[str, str] = {}
    awake, n = True, 0
    while rounds is None or n < rounds:
        n += 1
        for state in list(watched):
            try:
                reading = read(_get(via, safe_name(state.name)), get_device(state.device))
                if not awake:
                    yield "Plattan svarar igen."
                awake = True
                if reading.print == before.get(state.name):
                    if new_marks(reading, state):
                        out = answer(state, reading, via, **kw)
                        if not out.empty or out.notes:
                            yield out
                    elif choice := take_choice(state, via):
                        yield Round(choice=choice, name=state.name)
                before[state.name] = reading.print
            except transport.NotFoundError as e:
                watched.remove(state)
                if not watched:
                    raise KartaError(f'"{state.name}" finns inte i {FOLDER} på plattan.') from e
                yield f'"{state.name}" finns inte på plattan och vaktas inte.'
            except transport.AuthError as e:
                raise KartaError(str(e)) from e
            except (transport.TransportError, OSError):
                if awake:
                    yield ASLEEP + " Jag fortsätter försöka."
                awake = False
                break  # no use asking for the next map
        if rounds is None or n < rounds:
            time.sleep(pause)
