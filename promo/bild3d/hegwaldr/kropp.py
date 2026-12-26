"""The body under the drawing: a MakeHuman man, posed as drawn, saved as plain arrays.

    BLENDER_USER_RESOURCES=$PWD/output/verktyg/mpfb output/verktyg/bpyenv/bin/python promo/bild3d/hegwaldr/kropp.py hjalm|kilt

Blender's axes: x to the viewer's right, y away from the viewer, z up, metres.
"""
import importlib, math, os, sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector as V

FIG = sys.argv[1]                        # hjalm: fists on the hips. kilt: both hands on a hammer.
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output/bild3d/hegwaldr"
DATA = ROOT / "output/verktyg/mpfb/extensions/.user/user_default/mpfb/data"


def service(package, key):
    return getattr(importlib.import_module(next(n for n in sys.modules if n.endswith(package))), key)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
H = service("mpfb.services.humanservice", "HumanService")
P = service("mpfb.entities.objectproperties", "HumanObjectProperties")
T = service("mpfb.services.targetservice", "TargetService")
F = service("mpfb.services.faceservice", "FaceService")
body = H.create_human()
for n, v in dict(gender=1.0, age=.6, muscle=.95, weight=.62, height=.56, proportions=.75).items():
    P.set_value(n, v, entity_reference=body)
T.reapply_macro_details(body)
F.load_targets(body, load_microsoft_visemes=False, load_arkit_faceunits=True)
for n, v in dict(jawOpen=.30, mouthSmileLeft=.55, mouthSmileRight=.55, eyeWideLeft=.75, eyeWideRight=.75,
                 mouthLowerDownLeft=.3, mouthLowerDownRight=.3, browOuterUpLeft=.35, browOuterUpRight=.35).items():
    body.data.shape_keys.key_blocks[n].value = v * (.35 if FIG == "kilt" and n[:3] in ("jaw", "mou") else 1)
bpy.context.view_layer.update()
rig = H.add_builtin_rig(body, "default")
for kind, folder, name in (("Eyes", "eyes", "high-poly"), ("Eyebrows", "eyebrows", "eyebrow006"), ("Teeth", "teeth", "teeth_base")):
    d = DATA / folder / name
    o = H.add_mhclo_asset(str(next(d.glob("*.mhclo"))), body, asset_type=kind, subdiv_levels=0)
    o.name = kind
upd = bpy.context.view_layer.update
bones = rig.pose.bones
for b in bones:
    b.rotation_mode = "QUATERNION"
h = lambda b: rig.matrix_world @ bones[b].head
t = lambda b: rig.matrix_world @ bones[b].tail


def rot(b, q):
    w, p = rig.matrix_world, bones[b]
    c = w @ p.head
    p.matrix = w.inverted() @ (Matrix.Translation(c) @ q.to_matrix().to_4x4() @ Matrix.Translation(-c)) @ w @ p.matrix
    upd()


turn = lambda b, axis, deg: rot(b, Quaternion(V(axis).normalized(), math.radians(deg)))
swing = lambda b, cur, to: rot(b, V(cur).rotation_difference(V(to)))


def palm(d):
    i, p, w = h("finger2-1." + d), h("finger5-1." + d), h("wrist." + d)
    n = (i - w).cross(p - w)
    return (-n if d == "L" else n).normalized()


def roll(bone, along, d, to):
    ax = V(along).normalized()
    f = lambda v: (v - ax * v.dot(ax)).normalized()
    c, g = f(palm(d)), f(V(to))
    return ax, math.degrees(math.atan2(c.cross(g).dot(ax), c.dot(g)))


def arm(d, wrist, pole, hand, facing):
    s, e, w = h("upperarm01." + d), h("lowerarm01." + d), h("wrist." + d)
    a, b = (e - s).length, (w - e).length
    line = V(wrist) - s
    l = min(line.length, (a + b) * .995)
    u = line.normalized()
    x = (a * a - b * b + l * l) / (2 * l)
    p = V(pole)
    p = (p - u * p.dot(u)).normalized()
    e2 = s + u * x + p * math.sqrt(max(0, a * a - x * x))
    swing("upperarm01." + d, e - s, e2 - s)
    swing("lowerarm01." + d, h("wrist." + d) - h("lowerarm01." + d), (s + u * l) - h("lowerarm01." + d))
    ax, an = roll("", h("wrist." + d) - h("lowerarm01." + d), d, facing)
    turn("lowerarm01." + d, ax, an * .25)
    turn("lowerarm02." + d, ax, an * .4)
    swing("wrist." + d, h("finger3-1." + d) - h("wrist." + d), hand)
    ax, an = roll("", h("finger3-1." + d) - h("wrist." + d), d, facing)
    turn("wrist." + d, ax, an)
    for f in (2, 3, 4, 5):
        for j, k in ((1, 92), (2, 100), (3, 70)) if FIG == "hjalm" else ((1, 62), (2, 88), (3, 62)):
            n = f"finger{f}-{j}.{d}"
            turn(n, (t(n) - h(n)).normalized().cross(palm(d)), k)
    n = "finger1-1." + d
    along = (t(n) - h(n)).normalized()
    turn(n, along.cross(h("finger3-1." + d) - h("wrist." + d)), 38)
    for j, k in ((1, 34), (2, 40), (3, 52)):
        n = f"finger1-{j}.{d}"
        turn(n, (t(n) - h(n)).normalized().cross(palm(d)), k)


for d, s in (("L", 1), ("R", -1)):
    # Legs apart, feet a little outwards; fists on the hips, elbows out.
    foot = V((s * (.178 if FIG == "hjalm" else .135), h("foot." + d).y + .02, h("foot." + d).z))
    hip = h("upperleg01." + d)
    swing("upperleg01." + d, h("foot." + d) - hip, foot - hip)
    turn("foot." + d, (0, 0, 1), s * 14)
    if FIG == "hjalm":
        arm(d, (s * .218, -.205, 1.075), (s * 1, .35, -.12), (-s * .74, -.12, -.66), (-s * .10, .98, .05))
if FIG == "kilt":
    # The shaft goes from the lower, left hand up and forward to the right one; the head is beyond that.
    low, high = V((.035, -.385, 1.00)), V((-.035, -.515, 1.165))
    s = (high - low).normalized()
    fwd = V((0, -1, 0))
    fwd = (fwd - s * fwd.dot(s)).normalized()
    for d, p, side in (("R", high, 1), ("L", low, -1)):
        pal = s.cross(fwd).normalized()
        pal = pal if pal.x * side > 0 else -pal
        arm(d, p - fwd * .082 - pal * .036, (-side * .55, .25, -1), fwd, pal)
        # the thumb closes round the shaft from the other side, over the fingers
        up = s if (h("finger1-2." + d) - p).dot(s) > 0 else -s
        for j, goal in ((1, up * .040 - fwd * .030 + pal * .004), (2, up * .034 - fwd * .014 + pal * .032), (3, up * .024 + fwd * .014 + pal * .040)):
            n = f"finger1-{j}.{d}"
            now, want = (t(n) - h(n)).normalized(), (p + goal - h(n)).normalized()
            turn(n, now.cross(want), np.degrees(now.angle(want)))
    arrays_extra = {"shaft": np.array([tuple((h("finger3-1.L") + h("wrist.L")) / 2), tuple(s), tuple(low), tuple(high)])}
upd()

dep = bpy.context.evaluated_depsgraph_get()
groups = {g.index: g.name for g in body.vertex_groups}
arrays = dict(arrays_extra) if FIG == "kilt" else {}
for name, o in (("body", body), ("eyes", bpy.data.objects["Eyes"]), ("brows", bpy.data.objects["Eyebrows"]), ("teeth", bpy.data.objects["Teeth"])):
    e = o.evaluated_get(dep)
    me = e.to_mesh()
    vs = np.array([tuple(o.matrix_world @ v.co) for v in me.vertices])
    me.calc_loop_triangles()
    tri = np.array([tuple(x.vertices) for x in me.loop_triangles])
    uv = np.zeros((len(vs), 2))
    for l in me.loops:
        uv[l.vertex_index] = me.uv_layers.active.data[l.index].uv
    arrays |= {name + "_v": vs, name + "_f": tri, name + "_uv": uv}
    if name == "body":
        near = []
        for v in me.vertices:
            g = [(x.weight, groups[x.group]) for x in v.groups if groups.get(x.group) in bones]
            near.append(max(g)[1] if g else "")
        arrays["body_bone"] = np.array(near)
        names = sorted(b.name for b in bones)                # all weights, for the moving figures of promo/hegwaldr-video
        W = np.zeros((len(vs), len(names)), "f4")
        for i, v in enumerate(me.vertices):
            for x in v.groups:
                if groups.get(x.group) in bones:
                    W[i, names.index(groups[x.group])] += x.weight
        arrays["body_w"] = W
    print(name, len(vs), len(tri), vs.min(0).round(3), vs.max(0).round(3), [m.name for m in o.data.materials])
arrays["joints"] = np.array([tuple(h(b)) for b in sorted(b.name for b in bones)])
arrays["joint_names"] = np.array(sorted(b.name for b in bones))
np.savez_compressed(OUT / f"kropp-{FIG}.npz", **arrays)
