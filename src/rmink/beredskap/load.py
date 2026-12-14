"""Read a binder's data from a TOML file: the trygghetspunkt, its households,
needs, stores, events and markers. Ids that are left out are given in order."""

from __future__ import annotations

import datetime as dt
import tomllib
from importlib import resources
from pathlib import Path

from rmink.beredskap.model import MARKORER, OMRADEN, PRODUKTOMRADEN, Parm


class BeredskapError(ValueError):
    pass


def example_text() -> str:
    return resources.files("rmink.beredskap").joinpath("data/exempel.toml").read_text("utf-8")


def _number(rows: list[dict], prefix: str) -> None:
    for n, row in enumerate(rows, 1):
        row.setdefault("id", f"{prefix}{n}")


def load(path: Path | None = None, today: dt.date | None = None) -> Parm:
    """The binder in ``path``, or the example when none is given."""
    try:
        data = tomllib.loads(path.read_text("utf-8") if path else example_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise BeredskapError(f"Kan inte läsa {path}: {e}") from e
    if "tp" not in data:
        raise BeredskapError("Filen saknar [tp] med trygghetspunktens namn")
    _number(data.get("hushall", []), "H")
    for h in data.get("hushall", []):
        _number(h.get("medlemmar", []), "m")
    _number(data.get("behov", []), "B")
    for n, plats in enumerate(data.get("lager", [])):
        plats.setdefault("id", chr(ord("A") + n))
        _number(plats.get("varor", []), "v")
    _number(data.get("handelser", []), "e")
    _number(data.get("markorer", []), "M")
    data.setdefault("built", today or dt.date.today())
    try:
        parm = Parm.model_validate(data)
    except ValueError as e:
        raise BeredskapError(f"Fel i pärmens data: {e}") from e
    _check(parm)
    return parm


def _check(parm: Parm) -> None:
    for b in parm.behov:
        if b.omrade not in OMRADEN:
            raise BeredskapError(f"Behov {b.id}: okänt område {b.omrade!r}")
        if parm.hus(b.hushall) is None:
            raise BeredskapError(f"Behov {b.id}: okänt hushåll {b.hushall!r}")
    known: set[str] | None = None
    for plats in parm.lager:
        for v in plats.varor:
            if v.omrade not in PRODUKTOMRADEN:
                raise BeredskapError(f"{plats.namn}, {v.namn}: okänt produktområde {v.omrade!r}")
            if v.artikel:
                if known is None:
                    from rmink.beredskap import katalog

                    known = katalog.ids()
                if v.artikel not in known:
                    raise BeredskapError(f"{plats.namn}, {v.namn}: okänd artikel {v.artikel!r}")
    for e in parm.handelser:
        plats = parm.plats(e.lager)
        if plats is None or all(v.id != e.vara for v in plats.varor):
            raise BeredskapError(f"Händelse {e.id}: okänd vara {e.lager}/{e.vara}")
    for m in parm.markorer:
        if m.kind not in MARKORER:
            raise BeredskapError(f"Markör {m.namn}: okänd sort {m.kind!r}")
