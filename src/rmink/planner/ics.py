"""Read a calendar's iCalendar feed (``.ics``) as events for :mod:`rmink.planner.sync`.

Google Calendar gives each calendar a secret address in iCal format. What is
read: the events of a span of days, a repeating event as one event for each
time it falls in the span (daily, weekly, monthly and yearly rules; times left
out and times moved are followed), whole days, and the owner's answer to an
invitation. An event's id is the one Google Calendar's own API gives it, so a
booking taken one way is known the other way.

A rule this cannot follow leaves its event out, with the reason in ``skipped``.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from zoneinfo import ZoneInfo

from rmink.planner.dates import DAY
from rmink.planner.sync import ZONE

DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
ANSWERS = {"ACCEPTED": "confirmed", "TENTATIVE": "tentative", "NEEDS-ACTION": "tentative",
           "DECLINED": "declined"}  # fmt: skip
_BYDAY = re.compile(r"^([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)$")
_MOST = 2000  # times of one rule looked at


class Unfollowed(ValueError):
    """A rule that is not read."""


def _lines(text: str) -> list[tuple[str, dict[str, str], str]]:
    """(name, parameters, value) of each line, with folded lines put together."""
    out = []
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        head, sep, value = line.partition(":")
        if not sep:
            continue
        name, *params = head.split(";")
        out.append(
            (name.upper(), dict(p.split("=", 1) for p in params if "=" in p), value.strip())
        )
    return out


def _text(value: str) -> str:
    return re.sub(r"\\([,;\\nN])", lambda m: " " if m.group(1) in "nN" else m.group(1), value)


def _time(value: str, params: dict[str, str]) -> dt.datetime | dt.date:
    """A date for a whole day, else a time with its zone."""
    if len(value) == 8:
        return dt.datetime.strptime(value, "%Y%m%d").date()
    time = dt.datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return time.replace(tzinfo=dt.UTC)
    try:
        return time.replace(tzinfo=ZoneInfo(params.get("TZID", "")))
    except (KeyError, ValueError):
        return time.replace(tzinfo=ZONE)


def _stamp(when: dt.datetime | dt.date) -> str:
    """As in the id Google gives one time of a repeating event."""
    if isinstance(when, dt.datetime):
        return when.astimezone(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    return when.strftime("%Y%m%d")


def _nth(year: int, month: int, weekday: int, n: int) -> dt.date | None:
    """The n:th (from the end when negative) of a weekday in a month."""
    days = [
        d for d in calendar.Calendar().itermonthdates(year, month)
        if d.month == month and d.weekday() == weekday
    ]  # fmt: skip
    try:
        return days[n - 1] if n > 0 else days[n]
    except IndexError:
        return None


def _days(rule: dict[str, str], start: dt.date, last: dt.date):
    """The days a rule falls on, from ``start`` to ``last``, in order."""
    freq, every = rule.get("FREQ", ""), int(rule.get("INTERVAL", "1"))
    odd = set(rule) - {"FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY", "WKST",
                       "BYMONTH"}  # fmt: skip
    if odd or every < 1:
        raise Unfollowed(f"regeln {', '.join(sorted(odd)) or 'INTERVAL'} läses inte")
    by = []
    for part in filter(None, rule.get("BYDAY", "").split(",")):
        m = _BYDAY.match(part)
        if not m:
            raise Unfollowed(f"regeln BYDAY={part} läses inte")
        by.append((DAYS.index(m.group(2)), int(m.group(1) or 0)))
    month_days = [int(n) for n in filter(None, rule.get("BYMONTHDAY", "").split(","))]
    months = {int(n) for n in filter(None, rule.get("BYMONTH", "").split(","))}

    def ok(d: dt.date) -> bool:
        return d >= start and (not months or d.month in months)

    if freq == "DAILY":
        d = start
        while d <= last:
            if ok(d) and (not by or d.weekday() in {w for w, _ in by}):
                yield d
            d += every * DAY
    elif freq == "WEEKLY":
        week = start - start.weekday() * DAY
        wanted = sorted({w for w, _ in by}) or [start.weekday()]
        while week <= last:
            for w in wanted:
                if ok(d := week + w * DAY) and d <= last:
                    yield d
            week += 7 * every * DAY
    elif freq in ("MONTHLY", "YEARLY"):
        if freq == "YEARLY" and (by or month_days) and not months:
            raise Unfollowed("en årsregel med BYDAY utan BYMONTH läses inte")
        year, month = start.year, start.month
        step = every if freq == "MONTHLY" else 12 * every
        while dt.date(year, month, 1) <= last:
            found = []
            if freq == "YEARLY" and months:
                todo = sorted(months)
            else:
                todo = [month]
            for mo in todo:
                size = calendar.monthrange(year, mo)[1]
                if by:
                    found += [_nth(year, mo, w, n) for w, n in by if n]
                    found += [
                        dt.date(year, mo, n) for n in range(1, size + 1)
                        if any(not nth and dt.date(year, mo, n).weekday() == w for w, nth in by)
                    ]  # fmt: skip
                else:
                    for n in month_days or [start.day]:
                        n = size + 1 + n if n < 0 else n
                        if 1 <= n <= size:
                            found.append(dt.date(year, mo, n))
            for d in sorted({d for d in found if d}):
                if d >= start and d <= last:
                    yield d
            month += step
            year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
    else:
        raise Unfollowed(f"regeln FREQ={freq or '?'} läses inte")


def _times(event: dict, last: dt.date):
    """Each start of a repeating event up to ``last``."""
    start = event["start"]
    rule = dict(p.split("=", 1) for p in event["rrule"].split(";") if "=" in p)
    count = int(rule["COUNT"]) if "COUNT" in rule else None
    until = _time(rule["UNTIL"], {}) if "UNTIL" in rule else None
    whole = not isinstance(start, dt.datetime)
    n = 0
    for day in _days(rule, start if whole else start.date(), last):
        n += 1
        if n > _MOST or (count is not None and n > count):
            return
        when = day if whole else dt.datetime.combine(day, start.time(), start.tzinfo)
        if until is not None:
            if isinstance(when, dt.datetime) and isinstance(until, dt.datetime):
                over = when > until
            else:
                over = _date(when) > _date(until)
            if over:
                return
        yield when


def _date(when: dt.datetime | dt.date) -> dt.date:
    return when.date() if isinstance(when, dt.datetime) else when


def _out(when: dt.datetime | dt.date) -> str:
    if isinstance(when, dt.datetime):
        return when.astimezone(ZONE).replace(tzinfo=None).isoformat()
    return when.isoformat()


def events(text: str, first: dt.date, last: dt.date) -> dict:
    """The feed's events from ``first`` to ``last``: ``{"events": [...], "skipped": [...]}``,
    the events as :func:`rmink.planner.sync.merge` takes them."""
    owner, raw, cur = "", [], None
    for name, params, value in _lines(text):
        if name == "X-WR-CALNAME" and "@" in value:
            owner = value.lower()
        elif name == "BEGIN" and value.upper() == "VEVENT":
            cur = {"exdates": [], "answers": {}}
        elif name == "END" and value.upper() == "VEVENT" and cur is not None:
            raw.append(cur)
            cur = None
        elif cur is None:
            continue
        elif name in ("DTSTART", "DTEND", "RECURRENCE-ID"):
            try:
                cur[{"DTSTART": "start", "DTEND": "end", "RECURRENCE-ID": "moved"}[name]] = _time(
                    value, params
                )
            except ValueError:
                cur["bad"] = f"tiden {value} läses inte"
        elif name == "EXDATE":
            for part in value.split(","):
                try:
                    cur["exdates"].append(_stamp(_time(part, params)))
                except ValueError:
                    pass
        elif name == "ATTENDEE":
            cur["answers"][value.lower().removeprefix("mailto:")] = params.get("PARTSTAT", "")
        elif name in ("UID", "SUMMARY", "STATUS", "RRULE"):
            cur[name.lower()] = value

    moved: dict[str, set[str]] = {}  # times of a repeating event that are events of their own
    for e in raw:
        if "moved" in e and "uid" in e:
            moved.setdefault(e["uid"], set()).add(_stamp(e["moved"]))

    out, skipped = [], []
    for e in raw:
        name = _text(e.get("summary", "")).strip() or "(utan rubrik)"
        if "bad" in e or "start" not in e or "uid" not in e:
            skipped.append(f"{name}: {e.get('bad', 'saknar start eller id')}")
            continue
        if e.get("status", "").upper() == "CANCELLED":
            continue
        base = e["uid"].removesuffix("@google.com")
        start = e["start"]
        length = (e["end"] - start) if "end" in e and type(e["end"]) is type(start) else None
        status = ANSWERS.get(e["answers"].get(owner, "").upper(), "confirmed")
        try:
            if "moved" in e:
                times = [(start, f"{base}_{_stamp(e['moved'])}")]
            elif "rrule" in e:
                gone = set(e["exdates"]) | moved.get(e["uid"], set())
                times = [
                    (t, f"{base}_{_stamp(t)}") for t in _times(e, last) if _stamp(t) not in gone
                ]
            else:
                times = [(start, base)]
        except (Unfollowed, ValueError, KeyError) as why:
            skipped.append(f"{name}: {why}")
            continue
        for when, key in times:
            end = when + length if length is not None else None
            day = when.astimezone(ZONE).date() if isinstance(when, dt.datetime) else when
            until = end if end is not None else day
            until = until.astimezone(ZONE).date() if isinstance(until, dt.datetime) else until
            if until < first or day > last:
                continue
            item = {"id": key, "text": name, "start": _out(when), "status": status}
            if end is not None:
                item["end"] = _out(end)
            out.append(item)
    out.sort(key=lambda item: (item["start"][:10], item["start"], item["id"]))
    return {"events": out, "skipped": skipped}
