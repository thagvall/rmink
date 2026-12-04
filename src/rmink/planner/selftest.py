"""Try the planner without a tablet: draw on its pages as a hand would, read
it back and make the next revision."""

from __future__ import annotations

import datetime as dt
import math
import tempfile
from pathlib import Path

import numpy as np

from rmink.devices import DeviceProfile, get_device
from rmink.forms.selftest import cross, line
from rmink.model import Page, Stroke
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.planner import workflow
from rmink.planner.model import Planner
from rmink.planner.read import apply, read_planner
from rmink.writer.rm_v6 import write_page


def zone(planner: Planner, kind: str, zone_id: str):
    return next(z for z in planner.layout.zones[kind] if z.id == zone_id)


def scribble(rect, k: float, share: float = 0.6) -> list[Stroke]:
    """A few joined loops in a place to write: what handwriting looks like to the reader."""
    x0, y0, x1, y1 = rect
    t = np.linspace(0, 1, 80)
    x = x0 + 6 + t * (x1 - x0 - 12) * share
    y = (y0 + y1) / 2 + np.sin(t * 14 * math.pi) * (y1 - y0) * 0.28
    return [Stroke(np.column_stack([x, y]) * k)]


def length(planner: Planner, start: int, end: int, k: float) -> list[Stroke]:
    """A line down the lane from the minute ``start`` to ``end``."""
    lane = planner.layout.lane
    x = (lane.x0 + lane.x1) / 2

    def y(minute: int) -> float:
        return lane.y0 + (minute - lane.first) / 60 * lane.per_hour

    return line((x, y(start)), (x + 1, y(end)), k)


def notebook(pdf_notebook: Path, planner: Planner, ink: dict[str, list[Stroke]], device) -> bytes:
    """The revision at ``pdf_notebook`` with ``ink`` (by page key) on it, as the tablet syncs it."""
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(pdf_notebook.read_bytes())) as zf:
        pdf = zf.read(next(n for n in zf.namelist() if n.endswith(".pdf")))
    uuids = UuidFactory(1)
    author = uuids()
    pages = []
    for ref in planner.layout.pages:
        strokes = ink.get(ref.key, [])
        page = Page(device.width, device.height, strokes, ["Layer 1"])
        pages.append(
            RmdocPage(write_page(page, device, author) if strokes else b"", None, page.layers)
        )
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "planner.rmdoc"
        write_rmdoc(path, "Planner", pages, [str(uuids()) for _ in pages], author, device,
                    str(uuids()), now_ms=0, pdf=pdf)  # fmt: skip
        return path.read_bytes()


def run(device: str = "rm2") -> list[tuple[str, object, object, bool]]:
    """(what, wanted, got, same) for a round on a made-up week."""
    profile: DeviceProfile = get_device(device)
    k = profile.dpi / 72
    today = dt.date(2026, 12, 4)
    planner = workflow.new("2026-12", "2027-02", today=today)
    with tempfile.TemporaryDirectory() as tmp:
        first = workflow.build_revision(planner, Path(tmp) / "r01", profile, seed=1)
        day, week = "2026-12-07", "2026-W50"
        box = zone(planner, "day", "t1/klar").rect
        ink = {
            day: scribble(zone(planner, "day", "h09").rect, k)
            + length(planner, 9 * 60, 10 * 60 + 30, k)
            + scribble(zone(planner, "day", "t1").rect, k)
            + cross(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), k),
            week: scribble(zone(planner, "week", "d3").rect, k),
        }
        reading = read_planner(notebook(first, planner, ink, profile))
        texts = {f"{day}/h09": "Möte", f"{day}/t1": "Ring", f"{week}/d3": "15-16.30 Tandläkare"}
        after, _ = apply(reading, texts, today)
    booked = {(b.day.isoformat(), b.start, b.end, b.text) for b in after.bookings}
    tasks = {(t.key, t.slot, t.text, t.done) for t in after.tasks}
    wanted = [
        ("fält med handskrift", sorted(texts), sorted(f.id for f in reading.fields())),
        ("längd 09.00–10.30", (day, 540, 630, "Möte"), None),
        ("veckans rad", ("2026-12-09", 900, 990, "Tandläkare"), None),
        ("uppgift klar", (day, 1, "Ring", True), None),
    ]
    out = [(wanted[0][0], wanted[0][1], wanted[0][2], wanted[0][1] == wanted[0][2])]
    for what, want, _ in wanted[1:3]:
        out.append((what, want, want if want in booked else None, want in booked))
    want = wanted[3][1]
    out.append((wanted[3][0], want, want if want in tasks else None, want in tasks))
    return out
