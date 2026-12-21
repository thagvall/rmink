"""What the symbols, grades and codes of a map mean: a theme, kept as a TOML file.

The shapes are the same on every map, since they are read by their form. A theme
gives them names, so a new use of the map is a new file and no new code.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from rmink.karta.places import LAYERS
from rmink.karta.tiles import KartaError

SHAPES = ("kryss", "ruta", "pil")
BEFORE = ("kryss", "ring", "pil")  # on the first maps: a ring is now only a choice
ROWS = 4  # in the legend
CODE = re.compile(r"[A-ZÅÄÖ]\d{1,2}")
DEFAULT = "allman"


@dataclass
class Theme:
    namn: str
    symboler: dict[str, dict[str, str]]  # by shape: its name and a few words
    grader: list[str]  # what !, !! and !!! mean
    egna: list[str]  # the codes the reader gives a meaning
    koder: dict[str, str] = field(default_factory=dict)  # the codes that have one
    lager: list[str] = field(default_factory=list)  # places laid out from the start
    rutt: bool = False  # the crosses of a case are visits, to go round from the square
    privat: bool = False  # no picture of the map goes to Claude, and no place leaves by a tool

    def shape(self, what: str) -> str:
        """The theme's shape for one that was read. A square drawn in haste may look like a
        ring, so the one counts as the other, whichever the theme has."""
        other = {"ring": "ruta", "ruta": "ring"}.get(what, what)
        return what if what in self.symboler else other

    def symbol(self, shape: str) -> str:
        return self.symboler[shape]["namn"]

    def grade(self, text: str) -> str:
        marks = re.search(r"!+", text)
        return self.grader[min(len(marks.group(0)), 3) - 1] if marks else ""


def names() -> list[str]:
    return sorted(p.name.removesuffix(".toml") for p in _files().iterdir()
                  if p.name.endswith(".toml"))  # fmt: skip


def _files():
    return resources.files("rmink.karta") / "data"


def parse(raw: dict, what: str = "Temat") -> Theme:
    """A theme from its data, or a word about what is wrong with it."""

    def wrong(why: str) -> KartaError:
        return KartaError(f"{what}: {why}")

    def text(value, where: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise wrong(f"{where} ska vara en text.")
        return value.strip()

    if extra := set(raw) - set(Theme.__dataclass_fields__):
        raise wrong(f"okänt fält {', '.join(sorted(extra))}.")
    symbols = raw.get("symboler")
    if not isinstance(symbols, dict) or set(symbols) not in (set(SHAPES), set(BEFORE)):
        raise wrong(f"symboler ska ha {', '.join(SHAPES)}.")
    told = {}
    for shape in SHAPES if "ruta" in symbols else BEFORE:
        if not isinstance(symbols[shape], dict):
            raise wrong(f"symboler.{shape} ska ha namn och text.")
        told[shape] = {k: text(symbols[shape].get(k), f"symboler.{shape}.{k}")
                       for k in ("namn", "text")}  # fmt: skip
    grades, own, codes = raw.get("grader"), raw.get("egna", []), raw.get("koder", {})
    if not isinstance(grades, list) or len(grades) != 3:
        raise wrong("grader ska vara tre texter, för !, !! och !!!.")
    if not isinstance(own, list) or not isinstance(codes, dict):
        raise wrong("egna ska vara en lista och koder en tabell.")
    every = [*codes, *own]
    if bad := [c for c in every if not isinstance(c, str) or not CODE.fullmatch(c)]:
        raise wrong(f"{bad[0]} är ingen kod. En kod är en stor bokstav och en siffra, som A1.")
    if len(set(every)) != len(every):
        raise wrong("samma kod finns två gånger.")
    if (len(codes) + 1) // 2 + len(own) > ROWS:
        raise wrong(f"koderna får inte plats: {ROWS} rader, med två färdiga koder per rad.")
    layers = raw.get("lager", [])
    if not isinstance(layers, list) or (bad := [v for v in layers if v not in LAYERS]):
        raise wrong(f"okänt lager {bad[0]}. Välj bland {', '.join(LAYERS)}."
                    if isinstance(layers, list) else "lager ska vara en lista.")  # fmt: skip
    for flag in ("rutt", "privat"):
        if not isinstance(raw.get(flag, False), bool):
            raise wrong(f"{flag} ska vara true eller false.")
    return Theme(
        text(raw.get("namn"), "namn"),
        told,
        [text(g, "grader") for g in grades],
        list(own),
        {k: text(v, f"koder.{k}") for k, v in codes.items()},
        list(dict.fromkeys(layers)),
        raw.get("rutt", False),
        raw.get("privat", False),
    )


def load(name: str | None = None) -> Theme:
    """One of rmink's themes by name, or a theme of your own from a ``.toml`` file."""
    name = name or DEFAULT
    path = Path(name).expanduser()
    try:
        if path.suffix == ".toml":
            return parse(tomllib.loads(path.read_text("utf-8")), path.name)
        if name.lower() not in names():
            raise KartaError(
                f'Det finns inget tema som heter "{name}". Välj {", ".join(names())}, '
                "eller ange en egen .toml-fil."
            )
        return parse(tomllib.loads((_files() / f"{name.lower()}.toml").read_text("utf-8")), name)
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise KartaError(f"Temat {name} gick inte att läsa: {e}") from e
