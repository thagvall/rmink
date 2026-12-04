"""Days, weeks and holidays the Swedish way: weeks start on Monday and have
ISO numbers, and the red days are Sweden's public holidays."""

from __future__ import annotations

import datetime as dt

MONTHS = [
    "januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september",
    "oktober", "november", "december",
]  # fmt: skip
MONTHS_SHORT = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
DAYS = ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"]
DAYS_SHORT = ["Mån", "Tis", "Ons", "Tor", "Fre", "Lör", "Sön"]
DAYS_LETTER = "MTOTFLS"
DAY = dt.timedelta(days=1)


def easter(year: int) -> dt.date:
    """Easter Sunday (the anonymous Gregorian algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 19 * m) // 433
    month = (h + m - 7 * n + 90) // 25
    return dt.date(year, month, (h + m - 7 * n + 33 * month + 19) % 32)


def _saturday_from(first: dt.date) -> dt.date:
    return first + dt.timedelta(days=(5 - first.weekday()) % 7)


def holidays(year: int) -> dict[dt.date, str]:
    """Sweden's public holidays of a year, and the eves most people are off."""
    e = easter(year)
    midsummer = _saturday_from(dt.date(year, 6, 20))
    return {
        dt.date(year, 1, 1): "Nyårsdagen",
        dt.date(year, 1, 6): "Trettondedag jul",
        e - 2 * DAY: "Långfredagen",
        e - DAY: "Påskafton",
        e: "Påskdagen",
        e + DAY: "Annandag påsk",
        dt.date(year, 5, 1): "Första maj",
        e + 39 * DAY: "Kristi himmelsfärdsdag",
        e + 49 * DAY: "Pingstdagen",
        dt.date(year, 6, 6): "Nationaldagen",
        midsummer - DAY: "Midsommarafton",
        midsummer: "Midsommardagen",
        _saturday_from(dt.date(year, 10, 31)): "Alla helgons dag",
        dt.date(year, 12, 24): "Julafton",
        dt.date(year, 12, 25): "Juldagen",
        dt.date(year, 12, 26): "Annandag jul",
        dt.date(year, 12, 31): "Nyårsafton",
    }


def monday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def week_key(d: dt.date) -> str:
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def month_key(d: dt.date) -> str:
    return f"{d.year}-{d.month:02d}"


def week_monday(key: str) -> dt.date:
    year, _, week = key.partition("-W")
    return dt.date.fromisocalendar(int(year), int(week), 1)


def month_ends(text: str, last: bool = False) -> dt.date:
    """ "2026-12" as its first day, or its last; a whole date as it is."""
    parts = [int(p) for p in text.split("-")]
    if len(parts) == 3:
        return dt.date(*parts)
    year, month = parts
    if not last:
        return dt.date(year, month, 1)
    return (dt.date(year + month // 12, month % 12 + 1, 1)) - DAY


def clock(minutes: int) -> str:
    """540 as "09.00"."""
    return f"{minutes // 60:02d}.{minutes % 60:02d}"


def day_title(d: dt.date) -> str:
    return f"{DAYS_SHORT[d.weekday()]} {d.day} {MONTHS_SHORT[d.month - 1]} {d.year}"


def week_title(first: dt.date) -> str:
    last = first + 6 * DAY
    week = first.isocalendar().week
    if first.month == last.month:
        days = f"{first.day}–{last.day} {MONTHS_SHORT[last.month - 1]} {last.year}"
    else:
        days = (
            f"{first.day} {MONTHS_SHORT[first.month - 1]} – "
            f"{last.day} {MONTHS_SHORT[last.month - 1]} {last.year}"
        )
    return f"Vecka {week} · {days}"
