"""Export the heads of Blender's Human Base Meshes bundle (CC0) to OBJ.

Run once, with Blender's Python module in an environment of its own; rmink
does not depend on it:

    python -m venv /tmp/bpyenv && /tmp/bpyenv/bin/pip install bpy
    /tmp/bpyenv/bin/python tools/konst_modeller.py BUNDLE.blend exempel/konst/modeller

The bundle: https://www.blender.org/download/demo-files/ (Human Base Meshes).
Each model becomes one OBJ with an `o` group per Blender object, in metres,
x to the model's left as seen from the front, y up, z towards the viewer.
"""

from __future__ import annotations

import sys
from pathlib import Path

import bpy

# name of the file: [(Blender object, group name, multires level, extra subdivisions)]
MODELS = {
    "huvud": [
        ("GEO-head_sculpting_realistic", "hud", 1, 1),
        ("GEO-head_sculpting_realistic.sclera.L", "oga", 0, 1),
        ("GEO-head_sculpting_realistic.sclera.R", "oga", 0, 1),
        ("GEO-head_sculpting_realistic.iris.L", "iris", 0, 0),
        ("GEO-head_sculpting_realistic.iris.R", "iris", 0, 0),
    ],
    "planhuvud": [("Head - Planar", "hud", 3, 0)],
    # the body again, lighter: the one that is posed
    "figur": [
        ("GEO-body_female_realistic", "hud", 1, 0),
        ("GEO-body_female_realistic.eye.L", "oga", 0, 0),
        ("GEO-body_female_realistic.eye.R", "oga", 0, 0),
    ],
    # the man, to be posed beside her
    "man": [
        ("GEO-body_male_realistic", "hud", 1, 0),
        ("GEO-body_male_realistic.eye.L", "oga", 0, 0),
        ("GEO-body_male_realistic.eye.R", "oga", 0, 0),
    ],
    "kropp": [
        ("GEO-body_female_realistic", "hud", 2, 0),
        ("GEO-body_female_realistic.eye.L", "oga", 0, 1),
        ("GEO-body_female_realistic.eye.R", "oga", 0, 1),
    ],
}


def evaluated(name: str, level: int, extra: int):
    obj = bpy.data.objects[name]
    for mod in obj.modifiers:
        if mod.type == "MULTIRES":
            mod.levels = min(level, mod.total_levels)
            mod.show_viewport = True
        elif mod.type == "SUBSURF":
            mod.levels = level
            mod.show_viewport = True
        else:
            mod.show_viewport = False
    if extra:
        mod = obj.modifiers.new("konst", "SUBSURF")
        mod.levels = extra
    # the bundle's objects sit in collections that are switched off
    if obj.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(obj)
    obj.hide_viewport = False
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(deps)
    mesh = ev.to_mesh()
    world = ev.matrix_world
    verts = [world @ v.co for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    ev.to_mesh_clear()
    return verts, faces


def export(blend: Path, out: Path, only: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for model, parts in MODELS.items():
        if only and model not in only:
            continue
        bpy.ops.wm.open_mainfile(filepath=str(blend))
        lines = ["# Human Base Meshes, Blender Studio, CC0", f"# {model}"]
        offset = 1
        total = 0
        for name, group, level, extra in parts:
            verts, faces = evaluated(name, level, extra)
            lines.append(f"o {group}")
            # Blender: z up, the face looks along -y
            lines += [f"v {v.x:.6f} {v.z:.6f} {-v.y:.6f}" for v in verts]
            lines += ["f " + " ".join(str(i + offset) for i in face) for face in faces]
            offset += len(verts)
            total += len(faces)
        (out / f"{model}.obj").write_text("\n".join(lines) + "\n")
        print(f"{model}: {offset - 1} punkter, {total} ytor")


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])  # models to export, or all
