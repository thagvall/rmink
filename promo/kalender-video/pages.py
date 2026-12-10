"""The planner's real pages for the calendar video, as rmink prints them.

Usage (from the repo root, with the project venv):
  python promo/kalender-video/pages.py     # → promo/out/kalender/*.png and pages.json

Three revisions of one planner, built with rmink.planner itself:
  r01  new and empty
  r02  what was written on the tablet as bookings and a task, and Google's events
  r03  the task ticked off, the tentative booking confirmed, the lunch given to Google
pages.json holds where things lie on a page (pt), so the video can put ink there.
"""

import datetime as dt
import json
from pathlib import Path

import pymupdf

from rmink.devices import get_device
from rmink.planner import sync, workflow
from rmink.planner.build import build_pdf
from rmink.planner.model import Booking, Task

OUT = Path(__file__).resolve().parent.parent / "out" / "kalender"
DAY = dt.date(2026, 12, 14)
KEYS = ["2026", "2026-12", "2026-W51", DAY.isoformat()]
GOOGLE = {
    "source": "google",
    "events": [
        {"id": "g1", "start": "2026-12-14T09:00:00+01:00", "end": "2026-12-14T09:30:00+01:00",
         "text": "Ståuppmöte", "status": "confirmed"},
        {"id": "g2", "start": "2026-12-14T10:00:00+01:00", "end": "2026-12-14T11:00:00+01:00",
         "text": "Budget 2027", "status": "tentative"},
        {"id": "g3", "start": "2026-12-16T16:30:00+01:00", "end": "2026-12-16T17:30:00+01:00",
         "text": "Tandläkare", "status": "confirmed"},
        {"id": "g4", "start": "2026-12-18T18:00:00+01:00", "end": "2026-12-18T21:00:00+01:00",
         "text": "Julbord", "status": "confirmed"},
    ],
}  # fmt: skip


def render(planner, device, tag: str, info: dict) -> None:
    pdf = pymupdf.open(stream=build_pdf(planner, device), filetype="pdf")
    keys = [p.key for p in planner.layout.pages]
    for key in KEYS:
        page = pdf[keys.index(key)]
        page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).save(OUT / f"{tag}-{key}.png")
        info["size"] = [page.rect.width, page.rect.height]
    lay = planner.layout
    info[tag] = {
        "shown": {k: [[s.id, *s.rect] for s in v] for k, v in lay.shown.items() if k in KEYS},
        "confirm": {k: [[s.id, *s.rect] for s in v] for k, v in lay.confirm.items() if k in KEYS},
    }
    info["zones"] = {kind: {z.id: list(z.rect) for z in zs} for kind, zs in lay.zones.items()}
    info["lane"] = lay.lane.model_dump()
    info["nav"] = [list(r) for r in lay.nav]
    links = {}
    for key in KEYS:
        page = pdf[keys.index(key)]
        links[key] = [[keys[l["page"]], *l["from"]] for l in page.get_links() if "page" in l and keys[l["page"]] in KEYS]
    info["links"] = links


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    device = get_device("rm2")
    info: dict = {}
    p = workflow.new("2026-12", "2027-02", today=dt.date(2026, 12, 13))
    render(p, device, "r01", info)

    # What the pen wrote, read: a lunch with its length drawn, one with its times written, a tentative meeting, a task.
    p.revision = 2
    p.counter = 3
    p.bookings += [
        Booking(id="b1", day=DAY, start=12 * 60, end=13 * 60 + 30, text="Lunch Anna"),
        Booking(id="b3", day=DAY, start=14 * 60, end=14 * 60 + 45, text="Offert"),
        Booking(id="b2", day=DAY, start=15 * 60, end=16 * 60, text="Kundmöte", status="tentative"),
    ]
    p.tasks.append(Task(id="t3", key=DAY.isoformat(), slot=1, text="Ring banken"))
    sync.merge(p, GOOGLE)
    render(p, device, "r02", info)
    info["outgoing"] = sync.outgoing(p)

    p.revision = 3
    p.tasks[0].done = True
    next(b for b in p.bookings if b.id == "b2").status = "confirmed"
    sync.link(p, {"b1": "g-lunch", "b3": "g-offert", "b2": "g-kund"})
    render(p, device, "r03", info)
    (OUT / "pages.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print(OUT)


if __name__ == "__main__":
    main()
