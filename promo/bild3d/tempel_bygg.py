"""Bygg templet i Blender ur de uppmätta ringarna: python tempel_bygg.py UT.png [vy] [prov] [skala%]
vy: foto, eller "azimut,höjd,avstånd" (grader från fotots håll, meter i modellens mått)."""

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

UT = Path(__file__).resolve().parents[2] / "output" / "bild3d" / "tempel"
M = json.loads((UT / "matt.json").read_text())
R = {k: tuple(v) for k, v in M["ringar"].items()}
H0 = math.radians(M["horn"])
png = Path(sys.argv[1]).resolve()
vy = sys.argv[2] if len(sys.argv) > 2 else "foto"
prov = int(sys.argv[3]) if len(sys.argv) > 3 else 48
proc = int(sys.argv[4]) if len(sys.argv) > 4 else 150

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

# --- material ----------------------------------------------------------------
MAT = {}


def mat(namn, rgb, grov=0.6, glans=0.3, brus=0.0, skala=3.0):
    m = bpy.data.materials.new(namn)
    m.use_nodes = True
    n = m.node_tree.nodes
    b = n["Principled BSDF"]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = grov
    b.inputs["Specular IOR Level"].default_value = glans
    if brus:
        t, r, g = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeTexCoord")
        t.inputs["Scale"].default_value = skala
        t.inputs["Detail"].default_value = 6
        r.color_ramp.elements[0].color = (*[v * (1 - brus) for v in c], 1)
        r.color_ramp.elements[1].color = (*[min(1, v * (1 + brus)) for v in c], 1)
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.35, 0.65
        lk = m.node_tree.links
        lk.new(g.outputs["Object"], t.inputs["Vector"])
        lk.new(t.outputs["Fac"], r.inputs["Fac"])
        lk.new(r.outputs["Color"], b.inputs["Base Color"])
    MAT[namn] = m


mat("tegel", (0.84, 0.50, 0.24), 0.4, 0.5, 0.3)
mat("tegelskugga", (0.26, 0.12, 0.08), 0.8)
mat("gron", (0.22, 0.44, 0.40), 0.4, 0.5, 0.4)
mat("sparr", (0.12, 0.15, 0.14), 0.9)
mat("gronmork", (0.07, 0.19, 0.18), 0.6)
mat("under", (0.10, 0.13, 0.12), 0.9)
mat("rod", (0.52, 0.12, 0.12), 0.5, 0.3, 0.12)
mat("rodmork", (0.33, 0.08, 0.09), 0.6)
mat("ljus", (0.80, 0.78, 0.68), 0.7)
mat("bla", (0.25, 0.36, 0.55), 0.7)
mat("guld", (0.78, 0.62, 0.30), 0.5, 0.4, 0.15)
mat("ockra", (0.60, 0.42, 0.20), 0.6, 0.3, 0.35, 6)
mat("sten", (0.85, 0.83, 0.77), 0.8, 0.2, 0.08)
mat("galler", (0.72, 0.70, 0.66), 0.8)
mat("glas", (0.16, 0.10, 0.09), 0.3, 0.5)
mat("brun", (0.50, 0.32, 0.18), 0.55, 0.3, 0.2)
mat("mark", (0.52, 0.50, 0.44), 0.95, 0.1, 0.1, 0.5)
mat("vatten", (0.60, 0.71, 0.69), 0.25, 0.4, 0.05, 0.05)

# --- nät, samlade per del och material -------------------------------------------
NAT = {}
LIN = []  # linjer att rita: (tjocklek, punkter, glapp) eller rör: (tjocklek, punkter, radier, "ror")


def linje(w, pts, glapp=0.07):
    LIN.append((w, np.asarray(pts, float), glapp, None))


def lagg(del_, m, v, f):
    a, b = NAT.setdefault((del_, m), ([], []))
    o = len(a)
    a += [tuple(p) for p in v]
    b += [tuple(i + o for i in q) for q in f]


def pol(r, a, z):
    return np.array([r * math.cos(a), r * math.sin(a), z])


def horn(r, z, i):
    return pol(r, H0 + math.pi / 4 * i, z)


def svep(del_, m, prof, lock=True):
    """Åttakantig kropp ur en profil [(r, z), ...]."""
    v = [horn(r, z, i) for r, z in prof for i in range(8)]
    for r, z in prof:
        linje(1.7, [horn(r, z, i) for i in range(9)])
    for i in range(8):
        linje(1.7, [horn(r, z, i) for r, z in prof])
    f = [(8 * j + i, 8 * j + (i + 1) % 8, 8 * j + 8 + (i + 1) % 8, 8 * j + 8 + i) for j in range(len(prof) - 1) for i in range(8)]
    if lock:
        f += [tuple(range(7, -1, -1)), tuple(range(8 * len(prof) - 8, 8 * len(prof)))]
    lagg(del_, m, v, f)


def lada(del_, m, mitt, x, y, z):
    """Låda med halva axlar x, y, z (vektorer)."""
    c, x, y, z = map(np.asarray, (mitt, x, y, z))
    v = [c + a * x + b * y + d * z for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)]
    lagg(del_, m, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])


def ror(del_, m, pts, r, n=8, halv=None):
    """Rör längs en linje; `halv` = uppåtriktning för ett halvrör."""
    pts = [np.asarray(p, float) for p in pts]
    v, f = [], []
    if halv is None and m != "sten" and np.max(r) > 0.03 and np.linalg.norm(pts[-1] - pts[0]) > 0.2:
        LIN.append((1.9 if len(pts) > 5 or m == "rod" else 1.5, np.array(pts), 0.1, np.broadcast_to(r, len(pts)).astype(float)))
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        t /= np.linalg.norm(t) + 1e-9
        u = np.array(halv if halv is not None else ((0, 0, 1) if abs(t[2]) < 0.9 else (1, 0, 0)), float)
        s = np.cross(t, u)
        s /= np.linalg.norm(s) + 1e-9
        u = np.cross(s, t)
        w = np.linspace(0, math.pi, n) if halv is not None else np.linspace(0, 2 * math.pi, n, endpoint=False)
        rr = r[i] if isinstance(r, (list, tuple)) else r
        v += [p + rr * (math.cos(a) * s + math.sin(a) * u) for a in w]
    k = n - 1 if halv is not None else n
    for i in range(len(pts) - 1):
        f += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(k)]
    if halv is None:
        f += [tuple(range(n - 1, -1, -1)), tuple(range(len(v) - n, len(v)))]
    else:
        f += [tuple(range(n))]
    lagg(del_, m, v, f)


def svarv(del_, m, prof, n=28):
    v = [pol(r, 2 * math.pi * i / n, z) for r, z in prof for i in range(n)]
    if m == "brun":
        LIN.append((2.2, np.array([(0, 0, z) for _, z in prof[:-1]]), 0.2, np.array([r for r, _ in prof[:-1]])))
        linje(2.2, [pol(prof[-2][0], a, prof[-2][1]) for a in np.linspace(0, 2 * math.pi, 60)])
    f = [(n * j + i, n * j + (i + 1) % n, n * j + n + (i + 1) % n, n * j + n + i) for j in range(len(prof) - 1) for i in range(n)]
    lagg(del_, m, v, f + [tuple(range(n - 1, -1, -1)), tuple(range(len(v) - n, len(v)))])


# --- taken ---------------------------------------------------------------------
def tak(namn, re, ze, ri, zi, lyft, bukt, rullar, grona=0.22):
    """Ett tak med åtta fall: takfot (re, ze i hörnspetsen), överkant (ri, zi)."""
    for i in range(8):
        e0, e1 = horn(re, 0, i), horn(re, 0, i + 1)
        t0, t1 = horn(ri, 0, i), horn(ri, 0, i + 1)

        def pkt(u, v, upp=0.0):
            a = (1 + u) / 2
            p = (e0 * (1 - a) + e1 * a) * (1 - v) + (t0 * (1 - a) + t1 * a) * v
            fot = ze - lyft * (1 - abs(u) ** 2.6)
            z = fot + (zi - fot) * ((1 - bukt) * v + bukt * v**2.4)
            q = np.array([p[0], p[1], z + upp])
            q[:2] *= 1 - 0.018 * (1 - u * u) * (1 - v)  # takfoten böjer lite inåt mitt på
            return q

        uu, vv = np.linspace(-1, 1, 25), np.linspace(0, 1, 13)
        g = [pkt(u, v) for v in vv for u in uu]
        lagg(namn, "tegelskugga", g, [(25 * j + a, 25 * j + a + 1, 25 * j + 26 + a, 25 * j + 25 + a) for j in range(12) for a in range(24)])
        und = [pkt(u, v, -0.10) for v in vv[:2] for u in uu]
        lagg(namn, "gronmork", und + [pkt(u, 0) for u in uu], [(a, a + 1, 50 + a + 1, 50 + a) for a in range(24)] + [(a, 25 + a, 26 + a, a + 1) for a in range(24)])
        linje(2.4, [pkt(u, 0, 0.07) + (e0 + e1) * [1, 1, 0] * 0.002 for u in np.linspace(-1, 1, 40)], 0.15)
        linje(2.0, [pkt(u, 0, -0.17) + (e0 + e1) * [1, 1, 0] * 0.003 for u in np.linspace(-1, 1, 40)], 0.15)
        nat = np.cross(e1 - e0, [0, 0, 1])
        nat = nat / np.linalg.norm(nat)
        n_ = np.array([nat[0], nat[1], 1.2])
        w = lambda v: 1 - v + v * ri / re  # noqa: E731
        lr = np.linalg.norm(e1 - e0) / rullar * 0.27
        for k in range(rullar):
            x = -1 + 2 * (k + 0.5) / rullar
            slut = 1.0 if abs(x) <= ri / re else (1 - abs(x)) / (1 - ri / re)
            if slut < 0.03:
                continue
            linje(1.3, [pkt(np.clip(x / w(v), -1, 1), v, lr + 0.02) for v in np.linspace(0, slut * 0.985, 12)], 0.12)
            for m, a, b in (("gron", 0, min(grona, slut)), ("tegel", min(grona, slut), slut)):
                if b - a > 0.01:
                    ror(namn, m, [pkt(np.clip(x / w(v), -1, 1), v, 0.01) for v in np.linspace(a, b, 7)], lr, 6, halv=n_)
            ror(namn, "gron", [pkt(x, 0, 0.02) + nat * 0.03, pkt(x, 0, 0.02) - nat * 0.02], lr * 1.15, 8)
        # taksprång: två rader sparrändar under takfoten
        for rad, (in_, ner) in enumerate(((0.05, -0.17), (0.35, -0.30))):
            for x in np.linspace(-0.97, 0.97, rullar):
                p = pkt(x, 0, ner) + nat * -in_
                lada(namn, "sparr" if rad else "gronmork", p, (e1 - e0) / np.linalg.norm(e1 - e0) * 0.045, nat * 0.18, (0, 0, 0.045))
        # nocken i hörnet, med figurer
        k = [pkt(-1, v, 0.10) for v in np.linspace(0, 1, 14)]
        ror(namn, "gron", k, [0.13] + [0.15] * 12 + [0.16], 8)
        ut = (k[0] - k[1]) / np.linalg.norm(k[0] - k[1])
        ror(namn, "gronmork", [k[0], k[0] + ut * 0.22 + [0, 0, 0.06], k[0] + ut * 0.36 + [0, 0, 0.22]], [0.13, 0.10, 0.03], 6)
        langd = np.linalg.norm(k[-1] - k[0])
        for j in range(5):
            v = (0.18 + 0.24 * j) / langd
            q = pkt(-1, v, 0.22)
            ror(namn, "gronmork", [q, q + [0, 0, 0.14], q + [0, 0, 0.27]], [0.06, 0.075, 0.02], 6)
        q = pkt(-1, min(0.8, 1.65 / langd), 0.2)
        ror(namn, "gronmork", [q, q + [0, 0, 0.26], q + ut * 0.18 + [0, 0, 0.5]], [0.15, 0.17, 0.03], 7)
        # nederdelen: lutande undersida från väggen
        yield_ = [pkt(u, 0, -0.34) * [0.965, 0.965, 1] for u in uu]
        UNDER.setdefault(namn, []).append(yield_)


UNDER = {}


def undersida(namn, r, z, rader=3):
    """Konsolerna mellan väggen och takfoten."""
    for i, kant in enumerate(UNDER[namn]):
        a, b = horn(r, z, i), horn(r, z, i + 1)
        n = len(kant)
        vagg = [a + (b - a) * k / (n - 1) for k in range(n)]
        lagg(namn, "under", vagg + kant, [(k, k + 1, n + k + 1, n + k) for k in range(n - 1)])
        ut = np.cross(b - a, [0, 0, 1])
        ut /= np.linalg.norm(ut)
        for rad in range(rader):
            t = (rad + 0.5) / rader * 0.6
            antal = 13
            for k in range(antal):
                s = (k + 0.5) / antal
                p = (a + (b - a) * s) * (1 - t) + kant[int(round(s * (n - 1)))] * t
                lada(namn, ("gronmork", "sparr", "gronmork")[rad % 3], p, (b - a) / np.linalg.norm(b - a) * 0.12, ut * 0.13, (0, 0, 0.07))


# --- väggar, pelare och räcken --------------------------------------------------------
FACK = (0.0, 0.30, 0.70, 1.0)


def fonster(del_, a, b, z0, z1, ut, rutor, ram="rodmork", ljus="galler"):
    """Gallerfönster på väggen a-b, mellan höjderna z0 och z1."""
    d = b - a
    l = np.linalg.norm(d)
    d = d / l
    for k in range(rutor):
        bb = l / rutor
        c = a + d * bb * (k + 0.5)
        c = np.array([c[0], c[1], (z0 + z1) / 2]) + ut * 0.03
        h, w = (z1 - z0) / 2, bb / 2 - 0.05
        lada(del_, "guld", c, d * (w + 0.03), ut * 0.02, (0, 0, h + 0.03))
        c5, zz = c + ut * 0.06, np.array([0, 0, 1.0])
        linje(1.6, [c5 + d * w * a_ + zz * h * b_ for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))])
        for e_ in np.linspace(-1, 1, max(2, round(w / 0.17)) + 1)[1:-1]:
            linje(1.0, [c5 + d * w * e_ - zz * h, c5 + d * w * e_ + zz * h])
        for e_ in np.linspace(-1, 1, max(2, round(h / 0.17)) + 1)[1:-1]:
            linje(1.0, [c5 - d * w + zz * h * e_, c5 + d * w + zz * h * e_])
        lada(del_, "glas", c + ut * 0.012, d * w, ut * 0.02, (0, 0, h))
        nx, nz = max(2, round(w / 0.085)), max(2, round(h / 0.085))
        for j in range(nx + 1):
            lada(del_, ljus, c + ut * 0.04 + d * w * (2 * j / nx - 1), d * 0.013, ut * 0.01, (0, 0, h))
        for j in range(nz + 1):
            lada(del_, ljus, c + ut * 0.04 + np.array([0, 0, h * (2 * j / nz - 1)]), d * w, ut * 0.01, (0, 0, 0.013))


def fris(del_, r, z0, z1, tjock=0.12):
    """Målad bjälke: blått, grönt och guld i fält."""
    svep(del_, "bla", [(r - tjock, z0), (r, z0), (r, z1), (r - tjock, z1)], lock=False)
    for i in range(8):
        a, b = horn(r, 0, i), horn(r, 0, i + 1)
        l = np.linalg.norm(b - a)
        d = (b - a) / l
        ut = -np.cross([0, 0, 1], d) * -1
        ut = np.cross(d, [0, 0, 1])
        n = max(9, int(l / 0.33))
        for k in range(n):
            c = a + d * l * (k + 0.5) / n
            c = np.array([c[0], c[1], (z0 + z1) / 2])
            lada(del_, ("guld", "gron", "ljus", "gron")[k % 4], c + ut * 0.012, d * l / n * 0.36, ut * 0.012, (0, 0, (z1 - z0) * 0.30))


def vaning(del_, rp, ri, z0, z1, frish):
    """Pelargång: ytterpelare, räcke, innervägg med dörrar, bjälke med konsoler."""
    svep(del_, "rodmork", [(ri, z0), (ri, z1)])
    fris(del_, rp + 0.10, z1 - frish, z1)
    svep(del_, "rodmork", [(ri, z1 - 0.05), (rp + 0.1, z1 - 0.05)], lock=False)  # taket i gången
    for i in range(8):
        a, b = horn(rp, 0, i), horn(rp, 0, i + 1)
        ia, ib = horn(ri, 0, i), horn(ri, 0, i + 1)
        l = np.linalg.norm(b - a)
        d = (b - a) / l
        ut = np.cross(d, [0, 0, 1])
        for t in FACK[:-1]:
            for q, rr in ((a + (b - a) * t, 0.17), (ia + (ib - ia) * t, 0.15)):
                ror(del_, "rod", [[q[0], q[1], z0], [q[0], q[1], z1 - 0.05]], rr, 14)
                ror(del_, "sten", [[q[0], q[1], z0], [q[0], q[1], z0 + 0.09]], rr * 1.35, 14)
        for s, e in zip(FACK, FACK[1:], strict=False):
            p, q = a + (b - a) * s + d * 0.17, a + (b - a) * e - d * 0.17
            m, w = (p + q) / 2, np.linalg.norm(q - p) / 2
            for z, hz, mm, tj in ((z0 + 0.24, 0.20, "rod", 0.05), (z0 + 0.86, 0.045, "rod", 0.07), (z0 + 0.50, 0.03, "ljus", 0.055)):
                lada(del_, mm, [m[0], m[1], z], d * w, ut * tj, (0, 0, hz))
                for sg in (-1, 1) if hz > 0.04 else (1,):
                    c = np.array([m[0], m[1], z + sg * hz]) + ut * (tj + 0.01)
                    linje(1.5, [c - d * w, c + d * w])
            n = max(3, round(2 * w / 0.36))
            for k in range(n + 1):
                c = p + (q - p) * k / n
                linje(1.3, [np.array([c[0], c[1], z0 + 0.53]) + ut * 0.06, np.array([c[0], c[1], z0 + 0.81]) + ut * 0.06])
                lada(del_, "rod", [c[0], c[1], z0 + 0.66], d * 0.05, ut * 0.04, (0, 0, 0.17))
                lada(del_, "ljus", [c[0], c[1], z0 + 0.74], d * 0.09, ut * 0.045, (0, 0, 0.05))
            # konsolen under bjälken, trappad som i bilden
            for sida, bas in ((1, p), (-1, q)):
                zk = z1 - frish
                linje(1.5, [np.array([*(bas + d * sida * min(a, w * 0.9))[:2], zk - b]) + ut * 0.07 for a, b in ((0.62, 0), (0.62, 0.1), (0.42, 0.1), (0.42, 0.2), (0.22, 0.2), (0.22, 0.32), (0, 0.32))])
                for j, (ll, hh) in enumerate(((0.62, 0.10), (0.42, 0.20), (0.22, 0.32))):
                    ll = min(ll, w * 0.9)
                    c = bas + d * sida * ll / 2
                    lada(del_, "ljus" if j < 2 else "guld", [c[0], c[1], z1 - frish - hh / 2], d * ll / 2, ut * (0.045 + 0.004 * j), (0, 0, hh / 2))
            ip, iq = ia + (ib - ia) * s, ia + (ib - ia) * e
            dd = (iq - ip) / np.linalg.norm(iq - ip)
            mitt = e - s > 0.35
            fonster(del_, ip + dd * 0.28, iq - dd * 0.28, z0 + 0.75, z1 - frish - 0.45, ut, 4 if mitt else 2)


def terrass(del_, r, z, h, ri):
    svep(del_, "ockra", [(r - 0.02, z - h), (r - 0.02, z - 0.12)])
    svep(del_, "sten", [(r + 0.06, z - 0.12), (r + 0.06, z)])
    fris(del_, ri, z - h - 0.55, z - h)


# --- templet -------------------------------------------------------------------
t2, t3 = R["terrass2"], R["terrass3"]
VAGG = R["vagg4"][0]
# taket överst
tak("tak1", R["takfot1"][0], R["takfot1"][1], R["hals"][0], R["hals"][1], 0.62, 0.62, 25, 0.13)
undersida("tak1", VAGG + 0.12, R["vagg4o"][1] + 0.20)
fris("trumma", VAGG + 0.1, R["vagg4o"][1] - 0.12, R["vagg4o"][1] + 0.22)
svep("trumma", "rodmork", [(VAGG, t3[1]), (VAGG, R["vagg4o"][1])])
zt = R["vagg4"][1]
for i in range(8):
    a, b = horn(VAGG, 0, i), horn(VAGG, 0, i + 1)
    d = (b - a) / np.linalg.norm(b - a)
    ut = np.cross(d, [0, 0, 1])
    for t in FACK[:-1]:
        q = a + (b - a) * t
        ror("trumma", "rod", [[q[0], q[1], zt - 0.3], [q[0], q[1], R["vagg4o"][1] - 0.1]], 0.16, 12)
    for (s, e), n in zip(((0.09, 0.22), (0.35, 0.65), (0.78, 0.91)), (1, 3, 1), strict=True):
        fonster("trumma", a + (b - a) * s, a + (b - a) * e, zt + 0.55, zt + 1.25, ut, n)
# toppen
hr, hz = R["hals"]
svep("topp", "guld", [(hr * 0.95, hz - 0.2), (hr * 1.05, hz + 0.15), (hr * 0.82, hz + 0.3), (hr * 1.08, hz + 0.45), (hr * 1.0, hz + 0.75), (hr * 0.6, hz + 0.95)])
k = M["topp"] - hz - 0.95
svarv("topp", "brun", [(0.42, hz + 0.9), (0.46, hz + 0.95 + k * 0.15), (0.66, hz + 0.95 + k * 0.6), (0.72, hz + 0.95 + k * 0.9), (0.62, hz + 0.95 + k), (0.2, hz + 0.95 + k)])
# två pelargångar med tak
for namn, fot, pel, golv, topp_ri in (("2", "takfot2", "pelare3", t3, VAGG + 0.12), ("3", "takfot3", "pelare2", t2, t3[0] - 0.55)):
    rf, zf = R[fot]
    z_in = R["vagg4"][1] + 0.02 if namn == "2" else R["terrass3u"][1] - 0.62
    tak("tak" + namn, rf, zf, topp_ri, z_in, 0.42, 0.18, 27 if namn == "2" else 29, 0.33)
    svep("tak" + namn, "gron", [(topp_ri + 0.02, z_in - 0.15), (topp_ri + 0.24, z_in - 0.05), (topp_ri + 0.24, z_in + 0.2), (topp_ri + 0.02, z_in + 0.3)])
    rp = R[pel][0]
    zt_ = zf - 0.62
    undersida("tak" + namn, rp + 0.08, zt_, 1)
    vaning("vaning" + namn, rp, max(rp - 1.75, VAGG + 0.03), golv[1], zt_, 0.36)
terrass("terrass3", t3[0], t3[1], t3[1] - R["terrass3u"][1], t3[0] - 0.45)
terrass("terrass2", t2[0], t2[1], t2[1] - R["terrass2u"][1], t2[0] - 0.45)
# nedersta våningen: taket syns i bilden, resten är antaget
rf, zf = R["takfot4"]
zi = R["terrass2u"][1] - 0.55
tak("tak4", rf, zf, t2[0] - 0.45, zi, 0.42, 0.18, 31, 0.33)
svep("tak4", "gron", [(t2[0] - 0.43, zi - 0.15), (t2[0] - 0.2, zi - 0.05), (t2[0] - 0.2, zi + 0.2), (t2[0] - 0.43, zi + 0.3)])
undersida("tak4", 10.7, zf - 0.62, 1)
vaning("vaning4", 10.6, 8.8, zf - 5.0, zf - 0.62, 0.36)
svep("sockel", "sten", [(12.6, zf - 6.6), (12.6, zf - 5.0)])
svep("sockel", "sten", [(13.4, zf - 7.0), (13.4, zf - 6.6)])
svarv("mark", "mark", [(60, zf - 14), (30, zf - 9), (22, zf - 7.05), (14, zf - 7)], 60)
lagg("mark", "vatten", [(-3000, -3000, -40), (3000, -3000, -40), (3000, 3000, -40), (-3000, 3000, -40)], [(0, 1, 2, 3)])

for (del_, m), (v, f) in NAT.items():
    me = bpy.data.meshes.new(f"{del_} {m}")
    me.from_pydata(v, [], f)
    me.validate()
    me.materials.append(MAT[m])
    o = bpy.data.objects.new(me.name, me)
    S.collection.objects.link(o)

# --- ljus och kamera ---------------------------------------------------------------
KAM = M["kamera"]
kp = np.array(KAM["plats"])
az0 = math.atan2(kp[1], kp[0])
w = bpy.data.worlds.new("himmel")
S.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.70, 0.80, 0.93, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
sol.data.energy, sol.data.angle = 3.6, 0.03
sd = pol(1, H0 + math.radians(135 + 5), 0) + np.array([0, 0, 0.95])
sol.rotation_euler = Vector(sd).to_track_quat("Z", "Y").to_euler()
S.collection.objects.link(sol)
cam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
S.collection.objects.link(cam)
S.camera = cam
cam.data.sensor_width = 36
cam.data.clip_end = 9000
S.render.resolution_x, S.render.resolution_y = KAM["storlek"]
if vy == "foto":
    h, u, fr = map(np.array, KAM["axlar"])
    cam.matrix_world = Matrix(np.vstack([np.column_stack([h, u, -fr, kp]), [0, 0, 0, 1]]).tolist())
    cam.data.lens = KAM["f"] / KAM["storlek"][0] * 36
else:
    a, hojd, avst = map(float, vy.split(","))
    p = Vector(pol(avst, az0 + math.radians(a), hojd))
    mal = Vector((0, 0, 6))
    cam.matrix_world = Matrix.Translation(p) @ (p - mal).to_track_quat("Z", "Y").to_matrix().to_4x4()
    S.render.resolution_x, S.render.resolution_y = 640, 800
    cam.data.lens = 40
S.render.resolution_percentage = proc
S.render.engine = "CYCLES"
S.cycles.samples = prov
S.cycles.use_denoising = True
S.view_settings.view_transform = "Standard"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "METAL"
    pr.get_devices()
    for e in pr.devices:
        e.use = True
    S.cycles.device = "GPU"
except Exception as e:  # utan grafikkort går det på processorn
    print("CPU:", e)
if len(sys.argv) > 5:  # fristående, på vitt: underlag för bläcket
    S.render.film_transparent = True
    for o in S.objects:
        if o.name.startswith("mark"):
            o.hide_render = True
if len(sys.argv) > 5 and sys.argv[5] == "linjer":
    from mathutils.bvhtree import BVHTree

    av, af = [], []
    for (del_, _), (v, f) in NAT.items():
        if del_ != "mark":
            o = len(av)
            av += v
            af += [tuple(i + o for i in q) for q in f]
    trad = BVHTree.FromPolygons([tuple(map(float, p)) for p in av], af)
    bpy.context.view_layer.update()
    mw = np.array(cam.matrix_world)
    oga, inv = mw[:3, 3], np.linalg.inv(mw)
    bb, hb = (int(v * proc / 100) for v in (S.render.resolution_x, S.render.resolution_y))
    fpx = cam.data.lens / 36 * max(bb, hb)
    ut_ = []

    def synlig(p, glapp):
        d = oga - p
        l = np.linalg.norm(d)
        d = d / l
        return trad.ray_cast(Vector(p + d * glapp), Vector(d), l)[0] is None

    def ge(w, pts, glapp):
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        if l[-1] < 1e-6:
            return
        n = max(2, int(l[-1] / 0.05) + 1)
        t = np.unique(np.r_[np.linspace(0, l[-1], n), l])
        q = np.column_stack([np.interp(t, l, pts[:, i]) for i in range(3)])
        c = (np.column_stack([q, np.ones(len(q))]) @ inv.T)[:, :3]
        px = np.column_stack([bb / 2 - fpx * c[:, 0] / c[:, 2], hb / 2 + fpx * c[:, 1] / c[:, 2]])
        se = np.array([synlig(a, glapp) for a in q])
        e = np.flatnonzero(np.diff(np.r_[0, se.astype(int), 0]))
        for i, j in zip(e[::2], e[1::2], strict=True):
            if j - i > 1:
                ut_.append([w, px[i:j].round(2).tolist()])

    for w, pts, glapp, rad in LIN:
        if rad is None:
            ge(w, pts, glapp)
            continue
        tan = np.gradient(pts, axis=0)
        sid = np.cross(tan, oga - pts)
        sid /= np.linalg.norm(sid, axis=1)[:, None] + 1e-9
        for sg in (-1, 1):
            ge(w, pts + sid * (sg * rad[:, None]), glapp)
    png.with_suffix(".json").write_text(json.dumps(ut_))
    print("linjer", len(ut_))
    sys.exit()
if len(sys.argv) > 5 and sys.argv[5] == "form":  # ytornas riktning som färg: underlag för konturerna
    m = bpy.data.materials.new("form")
    m.use_nodes = True
    n, lk = m.node_tree.nodes, m.node_tree.links
    n.clear()
    ge, em, ut = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeEmission"), n.new("ShaderNodeOutputMaterial")
    va = n.new("ShaderNodeVectorMath")
    va.operation = "MULTIPLY_ADD"
    va.inputs[1].default_value = va.inputs[2].default_value = (0.5, 0.5, 0.5)
    lk.new(ge.outputs["Normal"], va.inputs[0])
    lk.new(va.outputs[0], em.inputs["Color"])
    lk.new(em.outputs[0], ut.inputs["Surface"])
    S.view_layers[0].material_override = m
    S.cycles.use_denoising = False
    S.view_settings.view_transform = "Raw"
S.render.filepath = str(png)
bpy.ops.render.render(write_still=True)
if vy == "foto":
    bpy.ops.wm.save_as_mainfile(filepath=str(UT / "tempel.blend"))
print("ytor", sum(len(f) for _, f in NAT.values()), "delar", len({d for d, _ in NAT}))
