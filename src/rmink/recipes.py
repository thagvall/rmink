"""Recipes: named sets of conversion options ("Pencil", "Portrait", ...).

The built-in ones come first; the user's own are in
``~/.config/rmink/recipes.toml`` and win over a built-in one with the same id::

    [recipe.portratt]
    title = "Porträtt"
    shading = "pencil"
    shade_contrast = 1.3

A recipe only holds how the ink is drawn. The device, the pages and the
notebook's name belong to the conversion it is used in.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from rmink.options import ConvertOptions

FIELDS = (
    "mode", "colors", "pen", "width", "fill", "shading", "shade_density", "shade_contrast",
    "fit", "margin_mm", "threshold", "simplify", "thick_px", "max_points",
)  # fmt: skip

BUILTIN: dict[str, dict] = {
    "lines": {"title": "Lines"},
    "pencil": {"title": "Pencil", "shading": "pencil", "pen": "pencil"},
    "hatch": {"title": "Hatching", "shading": "hatch"},
    "crosshatch": {"title": "Crosshatching", "shading": "crosshatch", "shade_density": 1.2},
    "stipple": {"title": "Dots", "shading": "stipple"},
    "bold": {"title": "Bold marker", "pen": "marker", "width": 3.0, "simplify": 1.0},
}


@dataclass
class Recipe:
    id: str
    title: str
    options: dict = field(default_factory=dict)
    builtin: bool = False

    def apply(self, opts: ConvertOptions) -> ConvertOptions:
        """``opts`` drawn this recipe's way."""
        return ConvertOptions(**{**opts.model_dump(), **self.options})

    def to_json(self) -> dict:
        return {"id": self.id, "title": self.title, "options": self.options,
                "builtin": self.builtin}  # fmt: skip


def path() -> Path:
    from rmink.devices import config_dir

    return config_dir() / "recipes.toml"


def check(options: dict) -> dict:
    """``options`` with only a recipe's fields, in their plain form; ValueError
    names a field that is not one or a value that is not allowed."""
    unknown = sorted(set(options) - set(FIELDS))
    if unknown:
        raise ValueError(f"Ingen inställning i ett recept: {', '.join(unknown)}")
    full = ConvertOptions(**options).model_dump(mode="json")
    return {k: full[k] for k in FIELDS if k in options}


def _recipe(key: str, table: dict, builtin: bool) -> Recipe:
    table = dict(table)
    title = str(table.pop("title", key))
    return Recipe(key, title, check(table), builtin)


def _own() -> dict[str, dict]:
    file = path()
    if not file.is_file():
        return {}
    return tomllib.loads(file.read_text(encoding="utf-8")).get("recipe", {})


def load() -> list[Recipe]:
    """Every recipe: the built-in ones, then the user's own."""
    own = _own()
    out = [_recipe(k, t, True) for k, t in BUILTIN.items() if k not in own]
    for key, table in own.items():
        try:
            out.append(_recipe(key, table, False))
        except (ValueError, TypeError) as e:
            raise ValueError(f"{path()}: recipe {key}: {e}") from e
    return out


def get(key: str) -> Recipe:
    for recipe in load():
        if recipe.id == key:
            return recipe
    raise ValueError(f'Det finns inget recept "{key}". Välj ett av: '
                     + ", ".join(r.id for r in load()))  # fmt: skip


def slug(title: str) -> str:
    text = title.lower().translate(str.maketrans("åäöé", "aaoe"))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "recipe"


def _value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _write(tables: dict[str, dict]) -> None:
    lines = []
    for key, table in tables.items():
        lines.append(f"[recipe.{key}]")
        lines += [f"{k} = {_value(v)}" for k, v in table.items()]
        lines.append("")
    file = path()
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("\n".join(lines), encoding="utf-8")


def save(title: str, options: dict, key: str | None = None) -> Recipe:
    """Keep a recipe of the user's own; one with the same id is replaced."""
    key = key or slug(title)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key):
        raise ValueError("Ett recept-id består av små bokstäver, siffror, - och _")
    options = check(options)
    tables = _own()
    tables[key] = {"title": title, **options}
    _write(tables)
    return Recipe(key, title, options)


def delete(key: str) -> None:
    """Remove one of the user's own recipes; a built-in one stays."""
    tables = _own()
    if key not in tables:
        raise ValueError(f'"{key}" är inget av dina egna recept')
    del tables[key]
    _write(tables)
