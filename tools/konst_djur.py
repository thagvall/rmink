"""Export Quaternius' animals (CC0) in poses from their own animations to OBJ.

Run once, with Blender's Python module in an environment of its own (see
konst_modeller.py); rmink does not depend on it:

    /tmp/bpyenv/bin/python tools/konst_djur.py PACKS exempel/konst/modeller/djur

PACKS is a folder that holds the two unpacked packs, each with a Blends
folder: "Farm Animals" and "Animal Pack Vol.2", from
https://opengameart.org/content/lowpoly-animated-farm-animal-pack and
https://opengameart.org/content/animated-animales-low-poly

The models are low-poly; each is rounded with two levels of subdivision.
A file is one animal at one frame of one of its animations, in the pack's
own units, x to the animal's left, y up, the head towards z.
"""

from __future__ import annotations

import sys
from pathlib import Path

import bpy

LEVELS = 2

# file: (name of the animal in the file names, [(pose, action, part of the action 0..1)])
ANIMALS = {
    "Horse": ("hast", [("star", "Idle", 0), ("gar", "Walk", 0.25), ("galopp", "Run", 0.25),
                       ("hoppar", "Jump", 0.5)]),  # fmt: skip
    "Zebra": ("zebra", [("star", "Idle", 0), ("gar", "Walk", 0.6), ("galopp", "Run", 0.7)]),
    "Cow": ("ko", [("star", "Idle", 0), ("gar", "Walk", 0.25), ("springer", "Run", 0.25)]),
    "Pig": ("gris", [("star", "Idle", 0), ("springer", "Run", 0.25)]),
    "Sheep": ("far", [("star", "Idle", 0), ("hoppar", "Jump", 0.5)]),
    "Llama": ("lama", [("star", "Idle", 0), ("gar", "Walk", 0.25)]),
    "Pug": ("mops", [("star", "Idle", 0), ("springer", "Run", 0.25), ("hoppar", "Jump", 0.5)]),
    "Dog": ("hund", [("star", "Idle", 0), ("gar", "Walking", 0.25)]),
    "Cat": ("katt", [("star", "Idle", 0), ("gar", "Walking", 0.25)]),
    "Wolf": ("varg", [("star", "Idle", 0), ("gar", "Walking", 0.25)]),
    "Eagle": ("orn", [("sankta", "Idle", 0), ("vingarupp", "Flying", 0.2),
                      ("vingarner", "Flying", 0.7)]),  # fmt: skip
    "Piranha": ("piraya", [("simmar", "Swimming", 0.25), ("biter", "Bite", 0.5)]),
}
# animals whose file has the head the other way after the length is laid along z
TURNED: set[str] = set()


def export(packs: Path, out: Path, only: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for blend in sorted(packs.glob("*/Blends/*.blend")):
        if blend.stem not in ANIMALS or (only and blend.stem not in only):
            continue
        name, poses = ANIMALS[blend.stem]
        for pose, action, part in poses:
            bpy.ops.wm.open_mainfile(filepath=str(blend), use_scripts=False)
            mesh = next(o for o in bpy.data.objects if o.type == "MESH")
            rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
            if rig.animation_data is None:
                rig.animation_data_create()
            chosen = bpy.data.actions[action]
            rig.animation_data.action = chosen
            for mod in list(mesh.modifiers):
                if mod.type == "SUBSURF":
                    mesh.modifiers.remove(mod)
            mesh.modifiers.new("konst", "SUBSURF").levels = LEVELS
            first, last = chosen.frame_range
            bpy.context.scene.frame_set(round(first + part * (last - first)))
            bpy.context.view_layer.update()
            ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
            data = ev.to_mesh()
            world = ev.matrix_world
            # Blender: z up; most of the animals look along -y
            points = [(c.x, c.z, -c.y) for c in (world @ v.co for v in data.vertices)]
            xs, zs = [p[0] for p in points], [p[2] for p in points]
            if max(xs) - min(xs) > max(zs) - min(zs):  # the length lies along x: turn it
                points = [(-z, y, x) for x, y, z in points]
            if blend.stem in TURNED:
                points = [(-x, y, -z) for x, y, z in points]
            lines = ["# Quaternius, CC0", f"# {blend.stem}: {action}", "o hud"]
            lines += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in points]
            lines += ["f " + " ".join(str(i + 1) for i in p.vertices) for p in data.polygons]
            ev.to_mesh_clear()
            (out / f"{name}_{pose}.obj").write_text("\n".join(lines) + "\n")
            print(f"{name}_{pose}: {len(points)} punkter")


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])  # animals to export, or all
