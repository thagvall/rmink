"""The planner from the web: read what was written on the tablet, take in the
calendars and send the next revision, with nothing but a phone.

Owner-only, mounted with the rounds (:mod:`rmink.web.rounds`) and behind the
same secret. The planner goes through the reMarkable Cloud
(``RMINK_CLOUD_TOKEN``), since no cable reaches a server. Handwriting is read
by Claude (:mod:`rmink.planner.hand`); the page shows what was read to correct
before it is saved. Other calendars are read from their iCal addresses in
``RMINK_CALENDAR_ICAL``: ``source=address`` pairs parted by spaces or new
lines, as ``google=https://calendar.google.com/calendar/ical/.../basic.ics``.
An address is a secret: it stays on the server and is never sent to the page.
Nothing is written to those calendars.
"""

from __future__ import annotations

import base64
import os
import tempfile
import urllib.request
from pathlib import Path

import anyio
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from rmink import cloud
from rmink.web.rounds import STATIC, _check, _token

NAME = "Kalender"
FEED_BYTES = 20_000_000


class SaveRequest(BaseModel):
    revision: int  # the revision the texts were read from
    texts: dict[str, str] = {}


def feeds() -> dict[str, str]:
    """The calendars to take in, by source."""
    out = {}
    for part in os.environ.get("RMINK_CALENDAR_ICAL", "").split():
        source, sep, url = part.partition("=")
        if sep and url.startswith("https://"):
            out[source] = url
    return out


def _fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "rmink"})  # noqa: S310 - https only
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        return response.read(FEED_BYTES).decode("utf-8", "replace")


def _read():
    from rmink.planner import workflow
    from rmink.planner.read import read_planner

    way = workflow.way("cloud")
    return way, read_planner(way.get(workflow.latest(way, NAME)))


def _marks(reading) -> dict:
    from rmink.planner import dates

    by_id = {b.id: b.text for b in reading.planner.bookings}
    by_id |= {t.id: t.text for t in reading.planner.tasks}
    return {
        "boxes": [{"id": k, "done": v} for k, v in reading.boxes.items()],
        "spans": [
            {"id": k, "start": dates.clock(a), "end": dates.clock(b)}
            for k, (a, b) in reading.spans.items()
        ],
        "struck": [by_id.get(i, i) for i in reading.struck],
        "confirmed": [by_id.get(i, i) for i in reading.confirmed],
        "unclear": [{"what": u.what, "why": u.why} for u in reading.unclear],
        "notes": reading.notes,
    }


def router() -> APIRouter:
    r = APIRouter()

    @r.get("/kalender", response_class=HTMLResponse, include_in_schema=False)
    def page() -> str:
        return (STATIC / "calendar.html").read_text(encoding="utf-8")

    def errors(e: Exception) -> HTTPException:
        from rmink.planner.workflow import PlannerError
        from rmink.transport.errors import TransportError

        if isinstance(e, cloud.CloudAuthError):
            return HTTPException(401, str(e))
        if isinstance(e, PlannerError):
            return HTTPException(422, str(e))
        if isinstance(e, (cloud.CloudError, TransportError)):
            return HTTPException(502, str(e))
        raise e

    @r.post("/api/calendar/read")
    async def read(x_rmink_secret: str | None = Header(None)) -> dict:
        """The newest revision on the tablet: its marks, and its handwriting as read."""
        _check(x_rmink_secret)
        _token()
        from rmink.planner import hand

        def work():
            _, reading = _read()
            texts, usd = hand.read_pages(reading)
            return reading, texts, usd

        try:
            reading, texts, usd = await anyio.to_thread.run_sync(work)
        except Exception as e:  # noqa: BLE001 - mapped to a status, or raised again
            raise errors(e) from e
        return {
            "name": reading.name,
            "revision": reading.planner.revision,
            "feeds": sorted(feeds()),
            "usd": usd,
            "pages": [
                {
                    "key": p.key,
                    "title": p.title,
                    "image": "data:image/png;base64," + base64.b64encode(p.png).decode(),
                    "fields": [
                        {"id": f.id, "label": f.label, "text": texts.get(f.id, "")}
                        for f in p.fields
                    ],
                }
                for p in reading.pages
            ],
            **_marks(reading),
        }

    @r.post("/api/calendar/save")
    async def save(req: SaveRequest, x_rmink_secret: str | None = Header(None)) -> dict:
        """Write the next revision with the texts given and the calendars taken in, and
        send it to the tablet."""
        _check(x_rmink_secret)
        _token()
        from rmink.planner import ics, sync, workflow

        def work():
            way, reading = _read()
            p = reading.planner
            if p.revision != req.revision:
                raise workflow.PlannerError(
                    f"Plattan har nu r{p.revision:02d}, inte r{req.revision:02d}. Läs igen."
                )
            events, failed, skipped = [], [], []
            for source, url in feeds().items():
                try:
                    found = ics.events(_fetch(url), p.first, p.last)
                except (OSError, ValueError) as e:
                    failed.append(f"{source}: {type(e).__name__}")  # never the address
                    continue
                skipped += found["skipped"]
                events.append(
                    {"source": source, "from": p.first.isoformat(), "to": p.last.isoformat(),
                     "events": found["events"]}
                )  # fmt: skip
            texts = {k: v for k, v in req.texts.items() if v.strip()}
            with tempfile.TemporaryDirectory() as tmp:
                made, path = workflow.finish(reading, texts, Path(tmp), events=events or None)
                sent, left = workflow.send(made, path, way)
            return reading, made, sent, left, failed, skipped

        try:
            reading, made, sent, left, failed, skipped = await anyio.to_thread.run_sync(work)
        except Exception as e:  # noqa: BLE001
            raise errors(e) from e
        return {
            "sent_as": sent,
            "revision": made.revision,
            "bookings": len(made.bookings),
            "tasks": len(made.tasks),
            "taken": [
                {
                    "source": t.source,
                    "new": t.new,
                    "changed": t.changed,
                    "removed": t.removed,
                    "same": t.same,
                    "unseen": t.unseen,
                    "skipped": t.skipped,
                }
                for t in reading.taken_all
            ],  # fmt: skip
            "failed": failed,
            "skipped": skipped,
            "waiting": sync.outgoing(made),
            "earlier_left": left,
            "notes": reading.notes,
        }

    return r
