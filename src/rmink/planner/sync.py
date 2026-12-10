"""Take another calendar's events into a planner. One way: nothing goes back.

A file of events is a list, or an object with the days it covers::

    {"source": "google", "from": "2026-12-07", "to": "2026-12-20",
     "events": [{"id": "abc", "start": "2026-12-07T09:30:00+01:00",
                 "end": "2026-12-07T10:30:00+01:00", "text": "STD UP",
                 "status": "tentative"}]}

``start`` and ``end`` are a time or, for a whole day, a date (``end`` is then
the day after the last, as calendars give it). ``status`` is confirmed,
tentative or declined. Google Calendar's own events are taken as they are:
``summary``, ``start.dateTime`` or ``start.date``, and the user's answer among
``attendees``.

An event that was taken before is found by its id and changed where it is.
With the days given, a booking from the same source in those days that is no
longer among the events is removed. What was written on the tablet is never
touched.

The other way goes in two steps, since rmink does not talk to a calendar
itself. :func:`outgoing` lists the bookings written on the tablet that no
calendar has yet; whoever creates them there gives the ids back to
:func:`link`, and from then on they are that calendar's. A calendar's feed can
be behind: a booking linked this way is not removed for being absent until the
calendar has shown it once.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo

from rmink.planner.dates import DAY
from rmink.planner.model import Booking, Planner, Status

ZONE = ZoneInfo("Europe/Stockholm")
ANSWERS: dict[str, Status] = {
    "accepted": "confirmed",
    "confirmed": "confirmed",
    "bekräftad": "confirmed",
    "tentative": "tentative",
    "needsAction": "tentative",
    "preliminär": "tentative",
    "declined": "declined",
    "tackat nej": "declined",
}


@dataclass
class Taken:
    """What an import did."""

    source: str
    new: int = 0
    changed: int = 0
    same: int = 0
    removed: int = 0
    unseen: int = 0  # made there from here and not shown by the calendar yet: left as they are
    outside: int = 0  # events on days the planner does not have
    skipped: list[str] = field(default_factory=list)  # events that could not be read, and why


def _when(value) -> dt.datetime | dt.date:
    """A time in Swedish time, or a date for a whole day."""
    if isinstance(value, dict):  # Google: {"dateTime": ...} or {"date": ...}
        value = value.get("dateTime") or value.get("date")
    if not isinstance(value, str) or not value:
        raise ValueError("no start")
    if len(value) == 10:
        return dt.date.fromisoformat(value)
    time = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return time.astimezone(ZONE).replace(tzinfo=None) if time.tzinfo else time


def _status(event: dict) -> Status:
    mine = next((a for a in event.get("attendees") or [] if a.get("self")), None)
    answer = (mine or {}).get("responseStatus") or event.get("status") or "confirmed"
    return ANSWERS.get(answer, "confirmed")


def _parts(event: dict) -> list[tuple[str, dt.date, int | None, int | None]]:
    """The event as (id, day, start, end), one for each day of several whole days."""
    key = str(event.get("id") or "")
    if not key:
        raise ValueError("no id")
    start = _when(event.get("start"))
    end = _when(event["end"]) if event.get("end") else None
    if not isinstance(start, dt.datetime):
        last = end - DAY if isinstance(end, dt.date) and end > start else start
        days = [start + n * DAY for n in range((last - start).days + 1)]
        return [(key if len(days) == 1 else f"{key}/{d}", d, None, None) for d in days]
    a = start.hour * 60 + start.minute
    b = a + 60
    if isinstance(end, dt.datetime) and end > start:  # past midnight: to the end of its day
        b = end.hour * 60 + end.minute if end.date() == start.date() else 24 * 60
    return [(key, start.date(), a, max(b, a + 1))]


def merge(planner: Planner, data: dict | list) -> Taken:
    """Put the events of ``data`` into ``planner``."""
    if isinstance(data, list):
        data = {"events": data}
    events = data.get("events", data.get("items"))
    if not isinstance(events, list):
        raise ValueError('Filen har ingen lista "events".')
    source = str(data.get("source") or "google")
    if source == "platta":
        raise ValueError('"platta" är det som skrivs på plattan: ange en annan källa.')
    taken = Taken(source)
    had = {b.external_id: b for b in planner.bookings if b.source == source and b.external_id}
    seen: set[str] = set()
    for event in events:
        name = str(event.get("text") or event.get("summary") or "").strip() or "(utan rubrik)"
        if event.get("status") == "cancelled":
            continue
        try:
            parts = _parts(event)
        except (ValueError, TypeError, KeyError) as e:
            taken.skipped.append(f"{name}: {e}")
            continue
        status = _status(event)
        for key, day, start, end in parts:
            if not planner.has(day):
                taken.outside += 1
                continue
            seen.add(key)
            new = {"day": day, "start": start, "end": end, "text": name, "status": status}
            if old := had.get(key):
                old.unseen = False
                if all(getattr(old, k) == v for k, v in new.items()):
                    taken.same += 1
                    continue
                for k, v in new.items():
                    setattr(old, k, v)
                old.part = ""
                taken.changed += 1
            else:
                planner.counter += 1
                planner.bookings.append(
                    Booking(id=f"b{planner.counter}", source=source, external_id=key, **new)
                )
                taken.new += 1
    if data.get("from") and data.get("to"):
        first, last = dt.date.fromisoformat(data["from"]), dt.date.fromisoformat(data["to"])
        absent = [b for b in had.values() if first <= b.day <= last and b.external_id not in seen]
        gone = {b.id for b in absent if not b.unseen}
        taken.unseen = len(absent) - len(gone)
        planner.bookings = [b for b in planner.bookings if b.id not in gone]
        taken.removed = len(gone)
    planner.log.append(
        f"r{planner.revision - 1:02d}: från {source}: {taken.new} nya, {taken.changed} ändrade, "
        f"{taken.removed} borttagna"
    )
    return taken


def outgoing(planner: Planner) -> list[dict]:
    """The bookings written on the tablet that no calendar has: new events to make there.
    ``start`` and ``end`` are local times, or dates for a whole day (``end`` the day after)."""
    out = []
    for b in sorted(planner.bookings, key=lambda b: (b.day, b.start or 0, b.id)):
        if b.external_id or b.source != "platta" or b.status == "declined":
            continue
        whole = b.start is None
        first = dt.datetime.combine(b.day, dt.time())
        end = b.end if b.end is not None else (b.start or 0) + 60
        out.append(
            {
                "booking": b.id,
                "summary": ("? " if b.status == "tentative" else "") + b.text,
                "all_day": whole,
                "start": b.day.isoformat() if whole
                else (first + dt.timedelta(minutes=b.start)).isoformat(),
                "end": (b.day + DAY).isoformat() if whole
                else (first + dt.timedelta(minutes=end)).isoformat(),
            }
        )  # fmt: skip
    return out


def link(planner: Planner, ids: dict[str, str], source: str = "google") -> int:
    """Note that bookings are now in the calendar ``source``: ``ids`` gives, by booking,
    the id each got there. Returns how many."""
    if unknown := sorted(set(ids) - {b.id for b in planner.bookings}):
        raise ValueError(f"Det finns ingen sådan bokning: {', '.join(unknown)}")
    for b in planner.bookings:
        if b.id in ids:
            b.source, b.external_id, b.unseen = source, str(ids[b.id]), True
    return len(ids)
