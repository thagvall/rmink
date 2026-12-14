"""What the binder works out: days per area, what a store holds, the bottleneck
and who could help with a need.

The rules are the app's (``preparedness.ts``): 3 litres of water per person and
day, a pet a quarter of a person, a week as the target and under three days
urgent.
"""

from __future__ import annotations

import datetime as dt
import math

from rmink.beredskap.model import DYGN_OMRADEN, Behov, Hushall, Lagerplats, Parm, Vara

WATER = 3.0  # litres per person and day
PET = 0.25
TARGET = 7.0
CRITICAL = 3.0

# What helps with a need: (kompetenser, resurser).
HJALP: dict[str, tuple[list[str], list[str]]] = {
    "el": (["Elektronik", "IT/Teknik"], ["Generator"]),
    "varme": (["Bygg/Snickeri", "Mekanik"], ["Generator", "Verktyg"]),
    "vatten": (["Logistik"], ["Vattenförråd", "Bil", "Släpvagn"]),
    "mat": (["Matlagning"], ["Matförråd"]),
    "medicin": (["Sjukvård", "Första hjälpen"], ["Sjukvårdsmaterial"]),
    "transport": (["Körkort", "Logistik"], ["Bil", "Större fordon", "Släpvagn"]),
    "omsorg": (["Barnomsorg", "Sjukvård", "Första hjälpen"], []),
    "annat": (["Organisering"], []),
}


def water_per_day(h: Hushall) -> float:
    return (h.personer() + h.djur() * PET) * WATER


def hushall_dygn(h: Hushall) -> dict[str, float | None]:
    """The days a household's own stores last, per area; none where nothing is given."""
    out: dict[str, float | None] = {}
    for area in DYGN_OMRADEN:
        have = h.forrad.get(area)
        if have is None:
            out[area] = None
        elif area == "vatten":
            per_day = water_per_day(h)
            out[area] = have / per_day if per_day else None
        else:
            out[area] = have
    return out


def lowest(days: dict[str, float | None]) -> tuple[str, float] | None:
    """The bottleneck: the area with the fewest days."""
    known = [(v, k) for k, v in days.items() if v is not None]
    if not known:
        return None
    v, k = min(known)
    return k, v


def saldo(parm: Parm, plats: Lagerplats, vara: Vara) -> float:
    """What the store holds now: what it held, plus what went in, minus what went out."""
    total = vara.saldo
    for e in parm.handelser:
        if e.lager == plats.id and e.vara == vara.id:
            total += e.antal if e.typ == "in" else -e.antal
    return total


def niva(have: float, vara: Vara) -> str:
    """'under_min', 'under_mal' or 'over'."""
    if vara.minimum and have < vara.minimum:
        return "under_min"
    if vara.mal and have < vara.mal:
        return "under_mal"
    return "over"


def tone(days: float) -> str:
    return "under_min" if days < CRITICAL else "under_mal" if days < TARGET else "over"


def utgangen(vara: Vara, today: dt.date) -> bool:
    return vara.bast_fore is not None and vara.bast_fore < today


def tp_dygn(parm: Parm) -> dict[str, float | None]:
    """The days the whole trygghetspunkt lasts per area if everything is shared:
    the households' own stores and the shared ones, over everyone."""
    people = sum(h.personer() for h in parm.hushall if h.status != "inaktiv")
    if not people:
        return dict.fromkeys(DYGN_OMRADEN)
    out: dict[str, float | None] = {}
    for area in DYGN_OMRADEN:
        persondygn = 0.0
        known = False
        for h in parm.hushall:
            if h.status == "inaktiv":
                continue
            d = hushall_dygn(h)[area]
            if d is not None:
                persondygn += d * h.personer()
                known = True
        for plats in parm.lager:
            if not plats.gemensam:
                continue
            for v in plats.varor:
                if v.ger == area and v.persondygn:
                    persondygn += saldo(parm, plats, v) * v.persondygn
                    known = True
        out[area] = persondygn / people if known else None
    return out


def distance_km(parm: Parm, a: Hushall, b: Hushall) -> float:
    return math.hypot(a.x - b.x, a.y - b.y) / 50 * parm.tp.radie_km


def matcha(parm: Parm, behov: Behov, most: int = 3) -> list[tuple[Hushall, list[str], float]]:
    """Who could help with a need: the active households with a fitting kompetens
    or resurs, those with most to offer first and then the nearest. Each with what
    fits and the distance in km."""
    who = parm.hus(behov.hushall)
    skills, things = HJALP.get(behov.omrade, ([], []))
    found = []
    for h in parm.hushall:
        if h.id == behov.hushall or h.status != "aktiv":
            continue
        fits = [r for r in things if r in h.resurser] + [k for k in skills if k in h.kompetenser]
        if fits:
            found.append((h, fits, distance_km(parm, who, h) if who else 0.0))
    found.sort(key=lambda f: (-len(f[1]), f[2], f[0].id))
    return found[:most]


def i_lager(parm: Parm, area: str) -> list[tuple[Lagerplats, Vara, float]]:
    """What the shared stores hold towards an area."""
    return [
        (p, v, saldo(parm, p, v))
        for p in parm.lager
        if p.gemensam
        for v in p.varor
        if v.ger == area and saldo(parm, p, v) > 0
    ]


def oppna(parm: Parm) -> list[Behov]:
    order = {"akut": 0, "idag": 1, "imorgon": 2, "iveckan": 3}
    live = [b for b in parm.behov if b.status != "klar"]
    return sorted(live, key=lambda b: (order.get(b.nar, 9), b.id))
