"""Write a planner revision, put it on the tablet and finish a reading.

   rmink/
     Kalender/
       Kalender r02             the revision to write in
       Tidigare/                earlier revisions, where the transport can move them

Each reading gives the next revision: what was written is printed, the marks
are drawn in, and the ink that was not read stays on its page.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import re
from pathlib import Path

from rmink import cloud, transport
from rmink.devices import DeviceProfile, get_device
from rmink.drawing.workflow import ARCHIVE, RMINK_FOLDER, _move_into, make_folders, safe_name
from rmink.model import Page, Stroke
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.planner import dates, sync
from rmink.planner.build import build_pdf
from rmink.planner.model import AREA, Planner
from rmink.planner.read import Reading, apply, kept_ink
from rmink.transport import Transport
from rmink.writer.rm_v6 import write_page

_REVISION = re.compile(r" r(\d\d)\b")
READING = "lasning.json"
CALENDAR = "kalender.json"
OUTGOING = "till_kalender.json"
FOLDER = f"{RMINK_FOLDER}/{AREA}"


class PlannerError(Exception):
    """Something the user can act on; the message is in Swedish."""


def new(first: str, last: str, name: str = "Kalender", today: dt.date | None = None) -> Planner:
    """A planner from the month or day ``first`` to the month or day ``last``."""
    try:
        start, end = dates.month_ends(first), dates.month_ends(last, last=True)
    except (ValueError, TypeError) as e:
        raise PlannerError("Ange perioden som 2026-12 eller 2026-12-01.") from e
    if end < start:
        raise PlannerError("Perioden slutar före den börjar.")
    if (end - start).days > 800:
        raise PlannerError("Perioden är längre än två år.")
    return Planner(name=name, first=start, last=end, built=today or dt.date.today())


def revision_title(planner: Planner) -> str:
    return f"{safe_name(planner.name)} r{planner.revision:02d}"


def build_revision(
    planner: Planner,
    output: Path,
    device: DeviceProfile,
    ink: dict[str, list[Stroke]] | None = None,
    seed: int | None = None,
) -> Path:
    """Write the revision as a PDF ``.rmdoc``, with ``ink`` (by page key) on its pages."""
    try:
        pdf = build_pdf(planner, device)
    except ValueError as e:
        raise PlannerError(f"Kalendern får inte plats på {device.key}: sidan är för smal.") from e
    ink = ink or {}
    uuids = UuidFactory(seed)
    author = uuids()
    pages = []
    for ref in planner.layout.pages:
        strokes = ink.get(ref.key, [])
        if not strokes:
            pages.append(RmdocPage(b""))
            continue
        page = Page(device.width, device.height, list(strokes), ["Layer 1"])
        pages.append(RmdocPage(write_page(page, device, author), None, page.layers))
    output = Path(output)
    output = output.with_name(output.name + ".rmdoc") if output.suffix != ".rmdoc" else output
    write_rmdoc(
        output,
        revision_title(planner),
        pages,
        [str(uuids()) for _ in pages],
        author,
        device,
        str(uuids()),
        now_ms=0 if seed is not None else None,
        pdf=pdf,
    )
    return output


def way(via: str | None) -> Transport:
    """The transport named, or the one in use."""
    try:
        found = transport.open(via) if via else transport.default()
    except transport.TransportError as e:
        raise PlannerError(str(e)) from e
    if found is None:
        raise PlannerError(
            "Ingen väg till plattan är vald. Ange --via usb, --via cloud eller --via folder:MAPP."
        )
    return found


def send(planner: Planner, path: Path, via: Transport) -> tuple[str, list[str]]:
    """Leave a revision in rmink/Kalender. Returns its path there and the
    earlier revisions that could not be moved to Tidigare (over the cable
    nothing can be moved): they are the user's to remove."""
    entries = make_folders(via, FOLDER)
    title = revision_title(planner)
    sent = f"{FOLDER}/{via.put(path, folder=FOLDER, name=title)}"
    stem = safe_name(planner.name)
    older = [
        e.name for e in entries
        if not e.folder and e.name.startswith(stem) and _REVISION.search(e.name) and e.name != title
    ]  # fmt: skip
    left = []
    for name in sorted(older):
        try:
            make_folders(via, f"{FOLDER}/{ARCHIVE}")
            _move_into(via, f"{FOLDER}/{name}", f"{FOLDER}/{ARCHIVE}", name)
        except (transport.TransportError, cloud.CloudError):
            left.append(name)
    return sent, left


def latest(via: Transport, name: str = "Kalender") -> str:
    """The path of the planner's newest revision on the tablet."""
    try:
        entries = via.ls(FOLDER)
    except transport.NotFoundError as e:
        raise PlannerError(f'Det finns ingen mapp "{FOLDER}" på plattan.') from e
    stem = safe_name(name)
    revisions = [
        (int(m.group(1)), e.name)
        for e in entries
        if not e.folder and e.name.startswith(stem) and (m := _REVISION.search(e.name))
    ]
    if not revisions:
        raise PlannerError(f'Det finns ingen "{name}" med varvnummer i "{FOLDER}".')
    return f"{FOLDER}/{max(revisions)[1]}"


def calendar(planner: Planner) -> dict:
    """The bookings and tasks as plain data, for other calendars to take."""
    return {
        "format": "rmink/calendar",
        "namn": planner.name,
        "varv": planner.revision,
        "bokningar": [
            {
                "id": b.id,
                "dag": b.day.isoformat(),
                "start": dates.clock(b.start) if b.start is not None else None,
                "slut": dates.clock(b.end) if b.end is not None else None,
                "text": b.text,
                "status": {
                    "confirmed": "bekräftad",
                    "tentative": "preliminär",
                    "declined": "tackat nej",
                }[b.status],
                "kalla": b.source,
                "externt_id": b.external_id,
            }
            for b in sorted(planner.bookings, key=lambda b: (b.day, b.start or 0))
        ],
        "uppgifter": [
            {"id": t.id, "sida": t.key, "rad": t.slot, "text": t.text, "klar": t.done}
            for t in sorted(planner.tasks, key=lambda t: (t.key, t.slot))
        ],
    }


def finish(
    reading: Reading,
    texts: dict[str, str] | None,
    out: Path,
    today: dt.date | None = None,
    events: dict | list | None = None,
    linked: dict | None = None,
) -> tuple[Planner, Path]:
    """Save a reading in the folder ``out``: the pages with handwriting as
    images, ``lasning.json``, ``kalender.json`` and the next revision as a
    notebook, with the ink that was not read still on it. ``events`` are
    another calendar's, taken in after the reading (:mod:`rmink.planner.sync`);
    a list of such objects is several calendars, each with its own source.
    ``linked`` says which bookings were made in a calendar since: ``{"source":
    "google", "ids": {booking: id there}}``. ``till_kalender.json`` lists the
    bookings no calendar has yet."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        planner, used = apply(reading, texts, today)
        if linked:
            sync.link(planner, linked.get("ids", {}), linked.get("source") or "google")
        several = isinstance(events, list) and any("events" in e for e in events)
        feeds = events if several else [] if events is None else [events]
        reading.taken_all = [sync.merge(planner, feed) for feed in feeds]
        taken = reading.taken_all[0] if feeds else None
    except ValueError as e:
        raise PlannerError(str(e)) from e
    reading.taken = taken
    given = texts or {}
    pages = []
    for page in reading.pages:
        name = f"skrivet-{page.key}.png"
        (out / name).write_bytes(page.png)
        pages.append(
            {
                "sida": page.key,
                "rubrik": page.title,
                "bild": name,
                "falt": [
                    {"id": f.id, "etikett": f.label, "text": given.get(f.id, "")}
                    for f in page.fields
                ],
            }
        )
    path = build_revision(
        planner, out / revision_title(planner), get_device(planner.device),
        kept_ink(reading, used),
    )  # fmt: skip
    (out / READING).write_text(
        json.dumps(
            {
                "format": "rmink/planner-reading",
                "last": reading.name,
                "klara": reading.boxes,
                "langder": {
                    row: [dates.clock(a), dates.clock(b)] for row, (a, b) in reading.spans.items()
                },
                "strukna": reading.struck,
                "bekräftade": reading.confirmed,
                "skrivet": pages,
                "otydligt": [{"id": u.id, "vad": u.what, "varfor": u.why} for u in reading.unclear],
                "noteringar": reading.notes,
                "hämtat": dataclasses.asdict(taken) if taken else None,
                "planner": json.loads(planner.model_dump_json()),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (out / CALENDAR).write_text(
        json.dumps(calendar(planner), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out / OUTGOING).write_text(
        json.dumps(sync.outgoing(planner), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return planner, path
