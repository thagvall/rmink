"""The files of a :class:`rmink.drawing.solid.Model`.

``write`` makes a folder with an OBJ file (metres, y up, one object per wall,
door and thing; Preview on a Mac, Blender and most 3D programs open it) and a
folder ``3D Builds`` with the same model as Partdown, the text format of the
artifact type 3D Builds in Claude, where the heights stay adjustable.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from rmink import knowledge
from rmink.drawing.solid import DEFAULTS, FLOOR, Model, Solid

# kind -> colour, material and its density in kg/m3 (a wall's is an average)
LOOKS: dict[str, tuple[str, str, int]] = {
    "wall": ("#cfa878", "Träregelvägg", 220),
    "partition": ("#dfc49a", "Träregelvägg", 220),
    "floor": ("#b9b2a6", "Golv", 450),
    "door": ("#a9743f", "Furu", 500),
    "window": ("#9cc3cf", "Glas", 2500),
    "column": ("#8d6a45", "Furu", 500),
    "thing": ("#d8d3c8", "Förenklad volym", 300),
    "fire": ("#6b6f73", "Förenklad volym", 300),
}


# Words in a material the drawing names -> colour (None: the part's own) and density
MATERIALS: list[tuple[tuple[str, ...], str | None, int]] = [
    (("glas",), "#9cc3cf", 2500),
    (("betong",), "#b4b4b0", 2400),
    (("tegel",), "#a8583f", 1700),
    (("stål", "plåt"), "#8b9095", 7850),
    (("trä", "furu", "gran", "asp"), None, 500),
]


# A wall's layers, by the material's id or its group in the knowledge base
LAYERS = {
    "lakt": "#e6cf9f", "konstruktionsvirke": "#dcb878", "panel_tra": "#b9824c", "tra": "#cfa878",
    "skiva": "#d9d6cc", "trafiberskiva": "#8a6a4a", "isolering": "#ecd9a0", "pir": "#f0c987",
    "bastufolie": "#c3c9ce", "folie": "#7f9db0", "mur": "#b9967c", "betong": "#b4b4b0",
    "stal": "#8b9095",
}  # fmt: skip
STUDS = 0.12  # the share of a wall that is wood, studs or battens at 600


def _layer_look(s: Solid) -> tuple[str, str, int]:
    found = {m["id"]: m for m in knowledge.load()["materials"]["material"]}
    own = found.get(s.layer.material, {})
    colour = LAYERS.get(s.layer.material) or LAYERS.get(own.get("group"), LOOKS[s.kind][0])
    density = own.get("density") or 900
    if s.layer.fill:
        colour = LAYERS["isolering"]
        density = STUDS * density + (1 - STUDS) * (found[s.layer.fill].get("density") or 30)
    elif s.layer.material == "lakt":
        density *= STUDS
    return colour, s.layer.name, round(density)


def look(s: Solid) -> tuple[str, str, int]:
    """Colour, material and density: the drawing's own word for it goes first."""
    if s.layer:
        return _layer_look(s)
    colour, material, density = LOOKS[s.kind]
    if not s.material:
        return colour, material, density
    for words, own, weight in MATERIALS:
        if any(w in s.material.lower() for w in words):
            # A wall is mostly hollow, so it keeps its average.
            hollow = s.kind in ("wall", "partition") and own is None
            return own or colour, s.material, density if hollow else weight
    return colour, s.material, density


def file_name(text: str) -> str:
    """``text`` as a name with a-z, 0-9 and _ only."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_") or "del"


# OBJ


def _triangles(p: np.ndarray) -> list[tuple[int, int, int]]:
    """A counter-clockwise outline as triangles, by cutting off ears."""

    def turn(a, b, c) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    left, out = list(range(len(p))), []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, m = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = p[i], p[j], p[m]
            if turn(a, b, c) <= 1e-6:
                continue
            rest = (p[q] for q in left if q not in (i, j, m))
            if any(turn(a, b, q) >= 0 and turn(b, c, q) >= 0 and turn(c, a, q) >= 0 for q in rest):
                continue
            out.append((i, j, m))
            left.pop(k)
            break
        else:  # only points on a line are left
            left.pop(0)
    return [*out, tuple(left)]


def obj(model: Model, mtl: str) -> str:
    rows = [f"# {model.name} r{model.revision:02d}, rmink. Meter, y uppåt.", f"mtllib {mtl}"]
    n = 1
    for s in model.solids:
        rows += [f"o {file_name(s.label)}_{file_name(s.id)}", f"usemtl {_mtl(s)}"]
        for outline, z0, z1 in model.pieces(s):
            k = len(outline)
            for z in (z0, z1):
                rows += [f"v {x / 1000:.4f} {z / 1000:.4f} {-y / 1000:.4f}" for x, y in outline]
            for a, b, c in _triangles(outline):
                rows.append(f"f {n + c} {n + b} {n + a}")
                rows.append(f"f {n + k + a} {n + k + b} {n + k + c}")
            for i in range(k):
                j = (i + 1) % k
                rows.append(f"f {n + i} {n + j} {n + k + j} {n + k + i}")
            n += 2 * k
    return "\n".join(rows) + "\n"


def _mtl(s: Solid) -> str:
    return f"{s.kind}_{file_name(s.material)}" if s.material else s.kind


def mtl(model: Model) -> str:
    rows = []
    for kind, colour in sorted({(_mtl(s), look(s)[0]) for s in model.solids}):
        rgb = " ".join(f"{int(colour[i : i + 2], 16) / 255:.3f}" for i in (1, 3, 5))
        rows += [f"newmtl {kind}", f"Kd {rgb}", "Ka 0 0 0", "Ks 0 0 0", ""]
    return "\n".join(rows)


# Partdown


def _mm(v: float) -> str:
    return f"{round(float(v), 1) + 0:g} mm"


def _polygon(p: np.ndarray) -> str:
    return "polygon([" + ", ".join(f"[{_mm(x)}, {_mm(y)}]" for x, y in p) + "])"


def _quoted(text: str) -> str:
    return '"' + re.sub(r'["\\\n]', " ", text) + '"'


def _param(name: str, value: float, label: str, said: bool) -> str:
    low, high = value * 0.5, value * 1.5
    where = "" if said else ", antagen"
    return f'  param {name} = {_mm(value)} in {low:g}..{high:g} mm "{label}{where}"'


_LEVELS = {
    "vagg_h": "wall_height",
    "dorr_h": "door_height",
    "fonster_z": "window_sill",
    "fonster_h": "window_height",
}


def partdown(model: Model) -> dict[str, str]:
    """File name in the artifact -> text."""
    assumed = {a.key for a in model.assumed}
    files, uses, joints, params = {}, [], [], []
    wanted: list[str] = []

    def part(s: Solid) -> None:
        name = file_name(f"{s.label}_{s.id}")
        colour, material, density = look(s)
        takes: list[tuple[str, str]] = []  # the part's param, what the assembly gives it
        body: list[str] = []
        levels = {k: model.levels[v] for k, v in _LEVELS.items()}

        def level(key: str) -> str:
            if key not in [t for t, _ in takes]:
                takes.append((key, key))
                if key not in wanted:
                    wanted.append(key)
            return key

        base = "xy"
        if s.kind in ("wall", "partition", "column"):
            height = level("vagg_h")
        elif s.kind == "floor":
            base, height = f"xy({_mm(-FLOOR)})", _mm(FLOOR)
        elif s.kind == "door":
            base, height = f"xy({_mm(s.z0)})", f"{level('dorr_h')} - 20 mm"
        elif s.kind == "window":
            base, height = f"xy({level('fonster_z')})", level("fonster_h")
        else:
            key = f"hojd_{file_name(s.id)}"
            levels[key] = s.z1
            said = f"heights.{s.id}" not in assumed
            params.append(_param(key, s.z1, "Höjd på " + re.sub(r"[^\w ]", " ", s.label), said))
            takes.append((key, key))
            height = key
        body += [
            f"  sketch plan on {base} {{ yta = {_polygon(s.outline)} }}",
            f"  kropp = extrude(plan, {height})",
        ]
        for i, o in enumerate(s.openings, 1):
            hole = _polygon(s.hole(o, 10))
            if o.kind == "door":
                top, depth = level("dorr_h"), f"{level('dorr_h')} + 10 mm"
            else:
                top = f"{level('fonster_z')} + {level('fonster_h')}"
                depth = level("fonster_h")
            body += [
                f"  // {'Dörr' if o.kind == 'door' else 'Fönster'} {_quoted(o.id)}, ur ritningen",
                f"  sketch oppning_{i} on xy({top}) {{ hal = {hole} }}",
                f"  hal_{i} = cut(oppning_{i}, depth: {depth})",
            ]
        files[f"project/{name}.part.txt"] = "\n".join(
            [
                "partdown 3",
                f"part {_quoted(s.label)} {{",
                f"  material {_quoted(material)} (density: {density} kg/m3)",
                f'  color "{colour}"',
                *(f"  param {key} = {_mm(levels[key])}" for key, _ in takes),
                *body,
                "  frame bas = place(origin: [0, 0, 0], z: [0, 0, 1])",
                "}",
                "",
            ]
        )
        given = "".join(f", {key}: {value}" for key, value in takes)
        uses.append(f'  use {name} = part("{name}.part"{given})')
        joints.append(f"  joint p_{name} = fixed(world, {name}.bas, same_way: true)")

    for s in model.solids:
        part(s)
    top = [
        _param(
            key,
            model.levels[_LEVELS[key]],
            DEFAULTS[_LEVELS[key]][1].capitalize(),
            _LEVELS[key] not in assumed,
        )
        for key in _LEVELS
        if key in wanted
    ]
    title = f"{model.name} r{model.revision:02d}"
    files["project/main.asm.txt"] = "\n".join(
        ["partdown 3", f"assembly {_quoted(title)} {{", *top, *params, *uses, *joints, "}", ""]
    )
    fire = any(s.kind == "fire" for s in model.solids)
    files["project/design.json"] = json.dumps(
        {
            "v": 1,
            "createdOnFiles": {"v": 1, "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")},
            "title": f"{title} i 3D",
            "units": "engineering",
            "couldInjure": True,
            "risks": ["injury"] if fire else [],
        },
        ensure_ascii=False,
    )
    return files


def report(model: Model) -> dict:
    """What was assumed and what the model showed, for a program to read."""
    return {
        "name": model.name,
        "revision": model.revision,
        "size_mm": [round(v) for v in model.size],
        "assumed": [
            {"field": a.key, "label": a.label, "value": a.value, "text": str(a)}
            for a in model.assumed
        ],
        "remarks": model.remarks,
        "wall_question": model.ask.model_dump() if model.ask else None,
        "parts": [{"id": s.id, "label": s.label, "material": s.material} for s in model.solids],
    }


def write(model: Model, folder: Path) -> list[Path]:
    """The model's files in ``folder``. What an earlier run left in its
    ``3D Builds/project`` and is no longer part of the model is removed."""
    name = file_name(f"{model.name}_r{model.revision:02d}")
    texts = {f"{name}.obj": obj(model, f"{name}.mtl"), f"{name}.mtl": mtl(model)}
    texts |= {f"3D Builds/{k}": v for k, v in partdown(model).items()}
    for old in (folder / "3D Builds" / "project").glob("*.part.txt"):
        if f"3D Builds/project/{old.name}" not in texts:
            old.unlink()
    out = []
    for path, text in texts.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        out.append(target)
    return out
