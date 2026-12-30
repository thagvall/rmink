"""Render a posed hand (grepp.py) straight from above as a transparent picture with its shadow.  bild.py in.npz out.png who sleeve [mm wide] [px] [samples]"""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

npz, out, who, sleeve = sys.argv[1:5]
WIDE = float(sys.argv[5]) / 1000 if len(sys.argv) > 5 else 0.30
PX = int(sys.argv[6]) if len(sys.argv) > 6 else 1000
N = int(sys.argv[7]) if len(sys.argv) > 7 else 48
FOLK = Path(__file__).resolve().parents[1] / "out/assets/folk"
d = np.load(npz)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def lin(h):
    return [((int(h[i : i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)] + [1]


def mesh(name, v, f, uv=None, sub=0, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], f.tolist())
    if uv is not None:
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", uv[f.reshape(-1)].reshape(-1).astype(np.float32))
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if uv is not None or sub:
        import bmesh

        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    if sub:
        m = ob.modifiers.new("s", "SUBSURF")
        m.levels = m.render_levels = sub
    return ob


def material(name, **k):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for key, val in k.items():
        b.inputs[key.replace("_", " ")].default_value = val
    return m, m.node_tree, b


# skin: the body's own picture, light that goes a little way in, and fine pores
hand = mesh("hand", d["bare_v"], d["bare_f"], d["bare_uv"], 1)
m, t, b = material(
    "skin",
    Roughness=0.46,
    Subsurface_Weight=0.22,
    Subsurface_Radius=(0.0040, 0.0016, 0.0009),
    Subsurface_Scale=1.0,
)
L = t.links.new
im = t.nodes.new("ShaderNodeTexImage")
im.image = bpy.data.images.load(str(FOLK / f"{who}-bare.png"))
L(im.outputs[0], b.inputs["Base Color"])
no = t.nodes.new("ShaderNodeTexNoise")
no.inputs["Scale"].default_value = 900
co = t.nodes.new("ShaderNodeTexCoord")
L(co.outputs["Object"], no.inputs["Vector"])
bu = t.nodes.new("ShaderNodeBump")
bu.inputs["Strength"].default_value = 0.12
bu.inputs["Distance"].default_value = 0.0004
L(no.outputs[0], bu.inputs["Height"])
L(bu.outputs[0], b.inputs["Normal"])
hand.data.materials.append(m)
# the sleeve: sewn here round the arm, with a ribbed cuff and folds, and long enough to leave any picture
rng = np.random.default_rng(7)
z = float(d["size"])
W0, E0, S0 = (d[k] for k in ("wrist", "elbow", "shoulder"))


def un(x):
    return x / np.linalg.norm(x)


fore, up = un(E0 - W0), un(S0 - E0)
LF, LU = np.linalg.norm(E0 - W0), np.linalg.norm(S0 - E0) + 0.9
START = 0.016 * z
ss = np.concatenate([np.arange(START, LF + 0.30, 0.0016), np.arange(LF + 0.30, LF + LU, 0.006)])
K = 160
ang = np.linspace(0, 2 * np.pi, K, endpoint=False)


def bend(s):
    return 0.5 + 0.5 * np.tanh((s - LF) / (0.045 * z))


tang = np.array([un(fore * (1 - bend(s)) + up * bend(s)) for s in ss])
path = np.concatenate(
    [
        [W0 + fore * START],
        W0 + fore * START + np.cumsum((tang[1:] + tang[:-1]) / 2 * np.diff(ss)[:, None], 0),
    ]
)
path[:, 2] += 0.002
flat = un(np.array([0, 0, 1.0]) - tang[0] * tang[0][2])
side = np.cross(tang[0], flat)


def radius(s):
    return z * np.interp(
        s / z,
        [0, 0.05, 0.06, 0.10, 0.27, 0.40, 0.62],
        [0.0335, 0.0345, 0.040, 0.0425, 0.054, 0.061, 0.072],
    )


folds = [
    (
        rng.uniform(0.075, 0.75) * z if i > 11 else rng.normal(LF, 0.045 * z),
        rng.uniform(0, 2 * np.pi),
        rng.uniform(0.5, 1.25),
        rng.uniform(-0.045, 0.045) * z,
        rng.uniform(0.0016, 0.0042) * z,
        rng.uniform(0.005, 0.010) * z,
    )
    for i in range(46)
]
V, UV = [], []
for i, s in enumerate(ss):
    f_ = un(flat - tang[i] * (flat @ tang[i]))
    s_ = np.cross(tang[i], f_)
    r = np.full(K, radius(s))
    cuff = s < START + 0.042 * z
    if cuff:
        r += 0.0009 * z * np.sign(np.sin(ang * 40)) * np.abs(np.sin(ang * 40)) ** 0.6
    else:
        for c, a0, w, tilt, h, wd in folds:
            da = np.angle(np.exp(1j * (ang - a0)))
            ds = s - c - tilt * da
            r += (
                h
                * np.exp(-((da / w) ** 2))
                * (
                    np.exp(-((ds / wd) ** 2))
                    - 0.55 * np.exp(-(((ds - 1.9 * wd) / (1.2 * wd)) ** 2))
                )
            )
        r += (
            0.006 * z * np.exp(-(((s - START - 0.052 * z) / (0.010 * z)) ** 2))
        )  # the cloth hangs a little over the cuff
    ring = path[i] + np.outer(np.cos(ang) * r * 0.86, f_) + np.outer(np.sin(ang) * r, s_)
    ring[:, 2] = (
        ring[:, 2]
        if str(d["kind"]) in ("telefon", "platta")
        else np.where(ring[:, 2] < 0.004, 0.004 + (ring[:, 2] - 0.004) * 0.12, ring[:, 2])
    )
    V.append(ring)
n = len(ss)
inner = path[0] + (V[0] - path[0]) * 0.93
deep = path[14] + (V[14] - path[14]) * 0.90
V = np.concatenate([deep, inner, *V])
n += 2
F = np.array(
    [
        (i * K + j, i * K + (j + 1) % K, (i + 1) * K + (j + 1) % K, (i + 1) * K + j)
        for i in range(n - 1)
        for j in range(K)
    ]
)
arm = mesh("sleeve", V, F, None, 0)
uvl = arm.data.uv_layers.new(name="uv")
sl = np.concatenate([[ss[0]] * 2, ss])
u = np.array([[(j / K), (sl[i])] for i in range(n - 1) for j in range(K)])
quad = np.stack(
    [
        u,
        u + [1 / K, 0],
        np.stack([u[:, 0] + 1 / K, np.repeat(sl[1:], K)], 1),
        np.stack([u[:, 0], np.repeat(sl[1:], K)], 1),
    ],
    1,
)
uvl.data.foreach_set("uv", quad.reshape(-1).astype(np.float32))
arm.data.update()
m, t, b = material("cloth", Roughness=0.93, Sheen_Weight=0.18, Sheen_Roughness=0.4)
L = t.links.new
b.inputs["Base Color"].default_value = [c * 0.72 for c in lin(sleeve)[:3]] + [1]
uvn = t.nodes.new("ShaderNodeUVMap")
if sleeve.lower() == "#e8792b":
    sx = t.nodes.new("ShaderNodeSeparateXYZ")
    L(uvn.outputs[0], sx.inputs[0])
    cm = t.nodes.new("ShaderNodeMath")
    cm.operation = "COMPARE"
    cm.inputs[1].default_value = 0.150 * z
    cm.inputs[2].default_value = 0.022 * z
    L(sx.outputs[1], cm.inputs[0])
    mx = t.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.inputs[6].default_value = b.inputs["Base Color"].default_value[:]
    mx.inputs[7].default_value = lin("#d9dbd6")
    L(cm.outputs[0], mx.inputs[0])
    L(mx.outputs[2], b.inputs["Base Color"])
mp = t.nodes.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (150, 520, 1)
L(uvn.outputs[0], mp.inputs[0])  # stitches
vo = t.nodes.new("ShaderNodeTexVoronoi")
vo.inputs["Scale"].default_value = 1
vo.inputs["Randomness"].default_value = 0.35
L(mp.outputs[0], vo.inputs["Vector"])
x = t.nodes.new("ShaderNodeBump")
x.invert = True
x.inputs["Strength"].default_value = 0.55
x.inputs["Distance"].default_value = 0.0007
L(vo.outputs["Distance"], x.inputs["Height"])
L(x.outputs[0], b.inputs["Normal"])
arm.data.materials.append(m)
KIND = str(d["kind"])
if KIND == "penna":
    # the pen, as the reMarkable Marker: round, matt, with a soft end
    prof = [
        (0, 0),
        (0.0005, 0.0006),
        (0.0009, 0.004),
        (0.0019, 0.0085),
        (0.0036, 0.019),
        (0.0043, 0.028),
        (0.0043, 0.147),
        (0.0036, 0.1495),
        (0, 0.150),
    ]
    k = 48
    v = np.array(
        [
            [r * np.cos(a), r * np.sin(a), z]
            for r, z in prof
            for a in np.linspace(0, 2 * np.pi, k, endpoint=False)
        ]
    )
    f = [
        (i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j)
        for i in range(len(prof) - 1)
        for j in range(k)
    ]
    me = bpy.data.meshes.new("pen")
    me.from_pydata(v.tolist(), [], f)
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    pen = bpy.data.objects.new("pen", me)
    sc.collection.objects.link(pen)
    pen.matrix_world = Vector(d["lean"]).to_track_quat("Z", "Y").to_matrix().to_4x4()
    m, _, _ = material("pen", Roughness=0.42)
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin("#2f3237")
    me.materials.append(m)


def slab(size, at):  # what the hand holds: it hides what is behind it, and is not seen itself
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    m = o.modifiers.new("b", "BEVEL")
    m.width = min(size) * 0.45 if KIND == "platta" else 0.003
    m.segments = 4
    o.is_holdout = True
    return o


if KIND == "telefon":
    slab((0.073, 0.149, 0.0084), (0, 0, -0.0042))
if KIND == "platta":
    o = slab((0.188, 0.40, 0.0048), (0.094, 0, -0.0024))
    if len(sys.argv) > 8:
        o.is_holdout = False
        o.visible_camera = False  # the whole hand, to lie behind the tablet: the same light
# the page only catches the shadow
if KIND in ("penna", "peka"):
    bpy.ops.mesh.primitive_plane_add(size=4)
    page = bpy.context.object
    page.is_shadow_catcher = True
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.82, 0.88, 1, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.55
bpy.context.view_layer.update()


def light(at, size, power, colour):
    lamp = bpy.data.lights.new("l", "AREA")
    lamp.size = size
    lamp.energy = power
    lamp.color = colour
    o = bpy.data.objects.new("l", lamp)
    sc.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector((0.08, -0.08, 0)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


light((-0.35, 0.80, 1.15), 0.38, 17.5, (1, 0.96, 0.90))
light((0.9, 0.1, 0.7), 0.8, 4, (0.85, 0.92, 1))
bpy.data.objects["l.001"].data.use_shadow = False
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
cam.ortho_scale = WIDE
o = bpy.data.objects.new("c", cam)
sc.collection.objects.link(o)
sc.camera = o
# the tip lies 12 % in from the left and 25 % down
LEFT, TOP = {
    "penna": (0.12, 0.25),
    "peka": (0.12, 0.25),
    "telefon": (0.5, 0.3),
    "platta": (0.62, 0.25),
}[KIND]
o.location = (WIDE * (0.5 - LEFT), -WIDE * (0.5 - TOP), 1.5)
r = sc.render
r.engine = "CYCLES"
r.film_transparent = True
r.resolution_x = r.resolution_y = PX
r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.image_settings.color_depth = "8"
r.filepath = str(Path(out).resolve())
sc.view_settings.view_transform = "Standard"
c = sc.cycles
c.samples = N
c.use_denoising = True
p = (
    bpy.context.preferences.addons["cycles"].preferences
    if "cycles" in bpy.context.preferences.addons
    else None
)
if p:
    p.compute_device_type = "METAL"
    p.get_devices()
    for x in p.devices:
        x.use = x.type == "METAL"
    c.device = "GPU"
bpy.ops.render.render(write_still=True)
print("klar", out)
