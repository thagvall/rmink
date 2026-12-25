"""People made with MakeHuman, through its Blender add-on MPFB, for rmink konst.

Run with Blender's Python module in an environment of its own, MPFB installed
as an extension in a Blender user folder, and the asset packs "MakeHuman
system assets", "Hair editor" and "Faceunits 01" (all CC0) unpacked in MPFB's
data folder; rmink does not depend on any of it:

    BLENDER_USER_RESOURCES=USER python tools/konst_manniska.py \
        exempel/konst/personer.toml UT [person ...]

Each person becomes three files in UT:

- ``<person>.obj``: the skin as the group ``hud``, the eyes as ``oga`` and a
  ready hair style as ``har``;
- ``<person>.npz``: hairs and marked curves, ``punkter`` (n, K, 3) with one row
  of K points each, and ``slag``, which kind each is, an index into ``namn``
  (iris, har, bryn, fransar, skagg);
- ``<person>.toml``: the name, where the head and the face are, and the
  skeleton the person is posed with.

In metres, x to the person's left, y up, z towards the viewer of the front.
"""

from __future__ import annotations

import importlib
import sys
import tomllib
from pathlib import Path

import bpy
import numpy as np

MACROS = {
    "kon": "gender", "alder": "age", "muskler": "muscle", "vikt": "weight", "langd": "height",
    "proportioner": "proportions", "afrikansk": "african", "asiatisk": "asian",
    "kaukasisk": "caucasian", "byst": "cupsize", "fasthet": "firmness",
}  # fmt: skip
HAIR = ("har", "bryn", "fransar", "skagg")  # the kinds of hair a person may have
POINTS = 16  # points kept of each hair

# The skeleton rmink poses a body with, from MakeHuman's joint markers: bone,
# parent, the joints it runs between, and how thick the body is around it on
# an average person (measured again on each person). Bones of a side are
# given for the left and mirrored.
BONES = [
    ("backen", "", "spine-3", "pelvis", 0.15),
    ("rygg", "backen", "spine-3", "spine-1", 0.15),
    ("brost", "rygg", "spine-1", "neck", 0.16),
    ("hals", "brost", "neck", "head", 0.05),
    ("huvud", "hals", "head", "head-2", 0.16),
]
SIDE = [
    ("nyckel", "brost", "l-clavicle", "l-shoulder", 0.06),
    ("overarm", "nyckel", "l-shoulder", "l-elbow", 0.055),
    ("underarm", "overarm", "l-elbow", "l-hand", 0.045),
    ("hand", "underarm", "l-hand", "l-finger-3-3", 0.05),
    ("lar", "backen", "l-upper-leg", "l-knee", 0.09),
    ("vad", "lar", "l-knee", "l-ankle", 0.06),
    ("fot", "vad", "l-ankle", "l-foot-1", 0.05),
]


def service(package: str, key: str):
    """MPFB is an extension: its packages have names that are not known beforehand."""
    for name in list(sys.modules):
        if name.endswith(package):
            return getattr(importlib.import_module(name), key)
    raise ValueError(f"MPFB är inte startat: {package}")


def ours(points: np.ndarray) -> np.ndarray:
    """Blender's x, y, z (z up, the face towards -y) as x, y up, z forward."""
    return np.column_stack([points[:, 0], points[:, 2], -points[:, 1]])


def world(obj, data) -> np.ndarray:
    count = len(data.points) if hasattr(data, "points") else len(data.vertices)
    flat = np.empty(count * 3, dtype=np.float32)
    if hasattr(data, "points"):
        data.points.foreach_get("position", flat)
    else:
        data.vertices.foreach_get("co", flat)
    m = np.array(obj.matrix_world)
    return flat.reshape(-1, 3).astype(np.float64) @ m[:3, :3].T + m[:3, 3]


def faces_of(obj, level: int) -> tuple[np.ndarray, list[list[int]]]:
    """The object as shown, with ``level`` rounds of subdivision last."""
    for mod in obj.modifiers:
        if mod.type == "SUBSURF":
            obj.modifiers.remove(mod)
    if level:
        obj.modifiers.new("Rundning", "SUBSURF").levels = level
    graph = bpy.context.evaluated_depsgraph_get()
    shown = obj.evaluated_get(graph)
    mesh = shown.to_mesh()
    out = ours(world(shown, mesh)), [list(p.vertices) for p in mesh.polygons]
    shown.to_mesh_clear()
    return out


def joints_of(base) -> dict[str, np.ndarray]:
    """Where MakeHuman's joint markers are on this person: small cubes in the
    mesh that follow its shape and are hidden with the other helpers."""
    hidden = [m for m in base.modifiers if m.type == "MASK" and m.show_viewport]
    for mod in hidden:
        mod.show_viewport = False
    bpy.context.view_layer.update()
    shown = base.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    points = ours(world(shown, mesh))
    names = {g.index: g.name for g in base.vertex_groups if g.name.startswith("joint-")}
    members: dict[str, list[int]] = {}
    for vertex in mesh.vertices:
        for g in vertex.groups:
            if g.group in names:
                members.setdefault(names[g.group][6:], []).append(vertex.index)
    shown.to_mesh_clear()
    for mod in hidden:
        mod.show_viewport = True
    bpy.context.view_layer.update()
    return {name: points[idx].mean(0) for name, idx in members.items()}


def skeleton(joints: dict[str, np.ndarray], skin: np.ndarray) -> str:
    """The person's skeleton as the ``[skelett]`` part of its TOML file."""
    lines = ["[skelett]", "mitt = 0.0"]
    for kind, rows in (("ben", BONES), ("sida", SIDE)):
        for name, parent, a, b, usual in rows:
            start, end = joints[a].copy(), joints[b].copy()
            if name == "backen":  # points down from the small of the back, past the hip joints
                end[1] -= 0.03
            # how far the skin is from the bone around its middle
            along = end - start
            t = (skin - start) @ along / (along @ along)
            away = np.linalg.norm(skin - (start + np.clip(t, 0, 1)[:, None] * along), axis=1)
            near = (t > 0.25) & (t < 0.75) & (away < 2.2 * usual)
            if kind == "sida":
                near &= skin[:, 0] > 0
                reach = 1.1
            else:  # the trunk is measured front to back, where no arm is in the way
                near &= np.abs(skin[:, 0]) < 0.06
                reach = 1.5
            thick = float(np.percentile(away[near], 85)) * reach if near.sum() > 20 else usual
            thick = float(np.clip(thick, 0.7 * usual, 1.8 * usual))
            lines += ["", f"[skelett.{kind}.{name}]"]
            if parent:
                lines.append(f'foralder = "{parent}"')
            lines.append("start = [" + ", ".join(f"{v:.4f}" for v in start) + "]")
            lines.append("slut = [" + ", ".join(f"{v:.4f}" for v in end) + "]")
            lines.append(f"tjocklek = {thick:.4f}")
    return "\n".join(lines) + "\n"


def hair_of(obj, basemesh, keep: int) -> np.ndarray:
    """The hairs of a hair object set on the person, ``POINTS`` points each,
    at most ``keep`` of them."""
    bpy.context.collection.objects.link(obj)
    basemesh.add_rest_position_attribute = True  # the hair follows the skin from its rest shape
    obj.data.surface = basemesh
    obj.parent = basemesh
    obj.matrix_parent_inverse = basemesh.matrix_world.inverted()
    bpy.context.view_layer.update()
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    data = shown.data
    points = ours(world(shown, data))
    count = len(data.curves)
    first = np.empty(count, dtype=np.int32)
    size = np.empty(count, dtype=np.int32)
    data.curves.foreach_get("first_point_index", first)
    data.curves.foreach_get("points_length", size)
    rng = np.random.default_rng(1)
    chosen = np.sort(rng.choice(count, min(keep, count), replace=False))
    out = np.empty((len(chosen), POINTS, 3), dtype=np.float32)
    for row, c in enumerate(chosen):
        p = points[first[c] : first[c] + size[c]]
        along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        at = np.linspace(0.0, along[-1], POINTS)
        out[row] = np.column_stack([np.interp(at, along, p[:, k]) for k in range(3)])
    return out


def person(key: str, spec: dict, uttryck: dict, out: Path, hairs: Path, keep: int) -> None:
    human = service("mpfb.services.humanservice", "HumanService")
    props = service("mpfb.entities.objectproperties", "HumanObjectProperties")
    target = service("mpfb.services.targetservice", "TargetService")
    asset = service("mpfb.services.assetservice", "AssetService")
    face = service("mpfb.services.faceservice", "FaceService")
    location = service("mpfb.services.locationservice", "LocationService")

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    base = human.create_human()
    for ours_name, theirs in MACROS.items():
        if ours_name in spec:
            props.set_value(theirs, float(spec[ours_name]), entity_reference=base)
    target.reapply_macro_details(base)
    for name, weight in spec.get("former", {}).items():  # "nose/nose-hump-incr" = 0.6
        path = Path(location.get_mpfb_data("targets")) / f"{name}.target.gz"
        if not path.exists():
            raise SystemExit(f"Okänd form: {name}")
        target.load_target(base, str(path), weight=float(weight), name=name.split("/")[-1])
    look = uttryck.get(spec.get("uttryck", ""), {}) if isinstance(spec.get("uttryck"), str) else {}
    if spec.get("uttryck") and not look:
        raise SystemExit(f"Okänt uttryck: {spec['uttryck']}")
    if look:
        face.load_targets(base, load_microsoft_visemes=False, load_arkit_faceunits=True)
        for name, weight in look.items():
            base.data.shape_keys.key_blocks[name].value = float(weight)
    joints = joints_of(base)
    eyes = human.add_mhclo_asset(
        asset.find_asset_absolute_path("low-poly.mhclo", asset_subdir="eyes"), base,
        asset_type="Eyes", set_up_rigging=False,
    )  # fmt: skip
    bpy.context.view_layer.update()

    parts = [(base, "hud", int(spec.get("rundning", 1))), (eyes, "oga", 1)]
    if "frisyr" in spec:  # a ready hair style of MakeHuman's, a shell of faces
        path = asset.find_asset_absolute_path(f"{spec['frisyr']}.mhclo", asset_subdir="hair")
        if path is None:
            raise SystemExit(f"Okänd frisyr: {spec['frisyr']}")
        style = human.add_mhclo_asset(path, base, asset_type="Hair", set_up_rigging=False)
        parts.append((style, "har", 1))
        bpy.context.view_layer.update()

    lines = []
    offset = 1
    skin = None
    for obj, group, level in parts:
        points, faces = faces_of(obj, level)
        skin = points if skin is None else skin
        if group == "oga":
            eyeballs = points
        if group == "har":
            hairdo = points
        lines.append(f"o {group}")
        lines += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in points]
        lines += ["f " + " ".join(str(i + offset) for i in f) for f in faces]
        offset += len(points)
    (out / f"{key}.obj").write_text("\n".join(lines) + "\n")

    kinds, rows, which = ["iris"], [], []
    middle = eyeballs[:, 0].mean()
    turn = np.linspace(0.0, 2 * np.pi, POINTS)
    for side in (eyeballs[eyeballs[:, 0] < middle], eyeballs[eyeballs[:, 0] >= middle]):
        centre = (side.min(0) + side.max(0)) / 2
        ball = float(np.ptp(side, axis=0).min()) / 2
        for ring in (0.48, 0.17):  # the iris and the pupil, as parts of the eyeball's radius
            depth = ball * np.sqrt(1 - ring**2)
            circle = np.column_stack(
                [ball * ring * np.cos(turn), ball * ring * np.sin(turn), np.full(POINTS, depth)]
            )
            rows.append((centre + circle)[None].astype(np.float32))
            which.append(np.zeros(1, dtype=np.int8))
    for kind in HAIR:
        names = spec.get(kind, [])
        for name in [names] if isinstance(names, str) else names:
            with bpy.data.libraries.load(str(hairs), link=False) as (src, dst):
                if name not in src.objects:
                    raise SystemExit(f"Okänt hår: {name} (finns: {sorted(src.hair_curves)})")
                dst.objects = [name]
            part = hair_of(dst.objects[0], base, keep if kind in ("har", "skagg") else keep // 8)
            if kind not in kinds:
                kinds.append(kind)
            rows.append(part)
            which.append(np.full(len(part), kinds.index(kind), dtype=np.int8))
    np.savez_compressed(
        out / f"{key}.npz", punkter=np.concatenate(rows), slag=np.concatenate(which),
        namn=np.array(kinds),
    )  # fmt: skip

    # the head: everything above the pit of the neck, taken as a seventh of the height,
    # with the hair on it; the face: the front of the head, closer
    top, low = skin[:, 1].max(), skin[:, 1].min()
    head = skin[skin[:, 1] > top - (top - low) / 7.2]
    face = (head.min(0) + head.max(0)) / 2
    reach = float(np.linalg.norm(head - face, axis=1).max())
    if "frisyr" in spec:
        head = np.vstack([head, hairdo[hairdo[:, 1] > head[:, 1].min()]])
    for part, kind in zip(rows, which, strict=True):
        if kinds[int(kind[0])] in ("har", "skagg"):
            flat = part.reshape(-1, 3)
            head = np.vstack([head, flat[flat[:, 1] > head[:, 1].min() - 0.5 * reach]])
    mitt = (head.min(0) + head.max(0)) / 2
    radie = float(np.linalg.norm(head - mitt, axis=1).max())
    (out / f"{key}.toml").write_text(
        f'namn = "{spec.get("namn", key)}"\n\n[delar.huvud]\nnamn = "Huvudet"\n'
        f"mitt = [{mitt[0]:.4f}, {mitt[1]:.4f}, {mitt[2]:.4f}]\nradie = {radie * 1.05:.4f}\n\n"
        f'[delar.ansikte]\nnamn = "Ansiktet"\n'
        f"mitt = [{face[0]:.4f}, {face[1] - 0.12 * reach:.4f}, {face[2] + 0.2 * reach:.4f}]\n"
        f"radie = {reach * 0.86:.4f}\n\n" + skeleton(joints, skin)
    )
    print(f"{key}: {len(skin)} punkter i huden, {sum(len(r) for r in rows)} hår")


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        raise SystemExit(__doc__)
    data = tomllib.loads(Path(argv[0]).read_text())
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
    location = service("mpfb.services.locationservice", "LocationService")
    hairs = Path(location.get_user_data("hair")) / "haireditor" / "hair.blend"
    people = data["person"]
    for key in argv[2:] or people:
        if key not in people:
            raise SystemExit(f"Okänd person: {key}")
        spec = people[key]
        while "som" in spec:  # the same as another person, but for what is said here
            like = spec["som"]
            spec = {**people[like], **{k: v for k, v in spec.items() if k != "som"}}
        person(key, spec, data.get("uttryck", {}), out, hairs, int(data.get("har", 6000)))


if __name__ == "__main__":
    main(sys.argv[1:])
