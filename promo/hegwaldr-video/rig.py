"""Give the two figures of promo/bild3d/hegwaldr a skeleton: out/hegwaldr/<figure>.json, .bin and the textures.

    .venv/bin/python promo/hegwaldr-video/rig.py          (after promo/bild3d/hegwaldr/allt.sh)
    .venv/bin/python promo/hegwaldr-video/rig.py idag     (one figure: hjalm, kilt or idag, the viking of today with a pen in his hand)

Axes as in three.js: x to the viewer's right, y up, z towards the viewer. The bones have no turn of their
own in the bind pose, so a pose is just how much each has turned from there.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
SRC, OUT = ROOT / "output/bild3d/hegwaldr", ROOT / "promo/out/hegwaldr"
OUT.mkdir(parents=True, exist_ok=True)
BONES = ["hips", "spine", "chest", "neck", "head"] + [b + d for d in "LR" for b in ("clav", "uarm", "uarb", "farm", "farb", "hand", "thigh", "shin", "foot")]
ix = {b: i for i, b in enumerate(BONES)}
turn = lambda v: np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def merged(n):
    s = n[-1] if n[-2:] in (".L", ".R") else ""
    b = n.split(".")[0]
    for keys, to in ((("root", "pelvis"), "hips"), (("spine05", "spine04"), "spine"), (("spine", "breast"), "chest"), (("neck",), "neck")):
        if b.startswith(keys): return to
    for keys, to in ((("clavicle", "shoulder"), "clav"), (("upperarm01",), "uarm"), (("upperarm02",), "uarb"), (("lowerarm01",), "farm"), (("lowerarm02",), "farb"),
                     (("wrist", "finger", "metacarpal"), "hand"), (("upperleg",), "thigh"), (("lowerleg",), "shin"), (("foot", "toe"), "foot")):
        if b.startswith(keys): return to + s
    return "head"


def between(a, b):
    """The shortest turn that takes direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); c = np.cross(a, b); n = np.linalg.norm(c); return Rotation.from_rotvec(c / (n + 1e-12) * np.arctan2(n, a @ b))


def close_hand(v, w, names, J, s, a, f, rs):
    """Bend the fingers and the thumb round a shaft of radius rs that goes along a, and give its middle.

    v: the skin, changed in place. w: how much each joint moves each point. f: from the wrist to the knuckles."""
    col = lambda F, j: names.index(f"finger{F}-{j}.{s}"); P = {(F, j): J[f"finger{F}-{j}.{s}"] for F in range(1, 6) for j in (1, 2, 3)}
    thick = {}
    for F in range(1, 6):
        near = w[:, col(F, 3)] > .6; q = v[near] - P[F, 3]; u = q.mean(0); u /= np.linalg.norm(u); P[F, 4] = P[F, 3] + u * (q @ u).max() * .93
        mid = w[:, col(F, 2)] > .6; u = P[F, 3] - P[F, 2]; L = np.linalg.norm(u); u /= L; q = v[mid] - P[F, 2]; t = q @ u; ring = (t > .3 * L) & (t < .8 * L); thick[F] = np.median(np.linalg.norm(q[ring] - t[ring, None] * u, axis=1)) if ring.any() else .009
    knuckles = np.mean([P[F, 1] for F in (2, 3, 4, 5)], 0); n = np.mean([P[F, 3] - P[F, 1] for F in (2, 3, 4, 5)], 0); n -= a * (n @ a) + f * (n @ f); n /= np.linalg.norm(n)   # n: out of the palm
    palm = w[:, [i for i, k in enumerate(names) if k.endswith("." + s) and k.startswith(("metacarpal", "wrist"))]].sum(1) > .5; q = v[palm] - knuckles; flat = (np.abs(q @ a) < .02) & ((q @ f) > -.035) & ((q @ f) < -.005); skin = np.quantile(q[flat] @ n, .97)
    O = knuckles + n * max(rs + .0085, skin + rs - .011) + f * .006; new, turns = {}, {}
    for F in (2, 3, 4, 5):
        p = P[F, 1].copy(); new[F, 1] = p; c = rs + thick[F] * .80
        for j in (1, 2, 3):                              # each link lies against the shaft: along the tangent from its joint
            old = P[F, j + 1] - P[F, j]; L = np.linalg.norm(old); d = O - p; d2 = np.array([d @ f, d @ n]); D = np.linalg.norm(d2); al = np.arcsin(min(1, c / max(D, c))); th = np.arctan2(d2[1], d2[0]) - al
            if D < c * 1.001: th = np.arctan2(d2[1], d2[0]) - np.pi / 2
            u = np.cos(th) * f + np.sin(th) * n; u = u + a * np.clip(old @ a / L, -.12, .12); u /= np.linalg.norm(u); turns[F, j] = between(old, u); p = p + u * L; new[F, j + 1] = p
    # The thumb comes round from the other side and lies over the first finger
    T = [P[1, k] for k in (1, 2, 3, 4)]; c = rs + thick[1] * .85; top = (new[2, 2] - O) @ a

    def thumb(x):
        r1 = Rotation.from_rotvec(x[:3]); r2 = Rotation.from_rotvec(x[3:6]) * r1; r3 = Rotation.from_rotvec(x[6:9]) * r2; p2 = T[0] + r1.apply(T[1] - T[0]); p3 = p2 + r2.apply(T[2] - T[1]); return (r1, r2, r3), (T[0], p2, p3, p3 + r3.apply(T[3] - T[2]))

    others = np.array([new[F, j] * (1 - t) + new[F, j + 1] * t for F in (2, 3) for j in (1, 2, 3) for t in (0, .33, .67)] + [new[2, 4], new[3, 4]])
    def cost(x):
        _, q = thumb(x); e = .012 * (x[:3] @ x[:3]) + .006 * (x[3:] @ x[3:]); line = np.array([q[k] * (1 - t) + q[k + 1] * t for k in (1, 2) for t in (0, .25, .5, .75)] + [q[3]]); d = line - O; al = d @ a; rad = np.linalg.norm(d - al[:, None] * a, axis=1)
        e += 6e3 * (np.clip(c - rad, 0, None) ** 2).sum() + 900 * ((rad[3:] - c) ** 2).sum(); gap = np.linalg.norm(line[:, None] - others[None], axis=2).min(1); e += 6e3 * (np.clip(thick[1] + thick[2] - .003 - gap, 0, None) ** 2).sum()
        tip = d[-1] - al[-1] * a; tip /= np.linalg.norm(tip) + 1e-9; want = .30 * f + .95 * n; return e + .55 * (1 - tip @ want) + 60 * (al[-1] - top - .012) ** 2
    best = min((minimize(cost, x0, method="Powell", options=dict(maxiter=6000)) for x0 in (np.zeros(9), np.r_[a * .5, a * .4, a * .4], np.r_[-a * .5, -a * .4, -a * .4])), key=lambda m: m.fun); rot, q = thumb(best.x)
    for j in (1, 2, 3): turns[1, j] = rot[j - 1]; new[1, j] = q[j - 1]
    move = np.zeros_like(v)
    for (F, j), R in turns.items(): k = w[:, col(F, j)][:, None]; move += k * (R.apply(v - P[F, j]) + new[F, j] - v)
    v += move; return O


def hold_pen(v, w, names, J, s, a, f, rs):
    """A writer's grip: the pen between thumb, first and middle finger, its upper end against the hand at the first knuckle.

    Changes the skin v in place, as close_hand. Gives the point of the pen that the fingers hold, and the way up along it."""
    col = lambda F, j: names.index(f"finger{F}-{j}.{s}"); P = {(F, j): J[f"finger{F}-{j}.{s}"] for F in range(1, 6) for j in (1, 2, 3)}
    for F in range(1, 6): near = w[:, col(F, 3)] > .6; q = v[near] - P[F, 3]; u = q.mean(0); u /= np.linalg.norm(u); P[F, 4] = P[F, 3] + u * (q @ u).max() * .80
    n = np.mean([P[F, 3] - P[F, 1] for F in (2, 3, 4, 5)], 0); n -= a * (n @ a) + f * (n @ f); n /= np.linalg.norm(n)      # out of the palm
    k2 = P[2, 1]; hold = k2 + f * .014 + n * .050 + a * .004; rest = k2 + a * .018 + n * .004 - f * .010; up = rest - hold; up /= np.linalg.norm(up)
    off = lambda d: (lambda q: q / np.linalg.norm(q))(d - up * (d @ up)); pad = {1: .0088, 2: .0075, 3: .0078}
    goal = {2: hold + off(f * .95 + a * .25) * (rs + pad[2]), 3: hold - up * .003 + off(-a * .90 + f * .15) * (rs + pad[3])}
    turns, new = {}, {}

    def finger(F, x):                                    # three links in the plane of f and n, a little to the side
        p, out = P[F, 1], []; ang = 0
        for j in (1, 2, 3):
            ang += x[j]; d = np.cos(ang) * f + np.sin(ang) * n + x[0] * a; d /= np.linalg.norm(d); p = p + d * np.linalg.norm(P[F, j + 1] - P[F, j]); out.append((d, p))
        return out

    line = lambda q: np.linalg.norm((q - hold) - ((q - hold) @ up)[..., None] * up, axis=-1)
    for F in (2, 3, 4, 5):
        easy = {2: [0, .45, .60, .30], 3: [0, .55, .75, .40], 4: [0, .85, 1.05, .55], 5: [0, .95, 1.05, .55]}[F]
        def cost(x):
            out = finger(F, x); e = .02 * ((np.array(x) - easy) ** 2 * [4, 1, 1, 1]).sum() + 2 * sum(max(0, lo - q) ** 2 + max(0, q - 1.7) ** 2 for lo, q in zip((-.2, 0, 0), x[1:], strict=True))
            if F in goal: e += 4e3 * ((out[2][1] - goal[F]) ** 2).sum()
            pts = np.array([P[F, 1] * (1 - t) + out[0][1] * t for t in (.4, .7)] + [out[i][1] * (1 - t) + out[i + 1][1] * t for i in (0, 1) for t in (0, .33, .67)]); return e + 4e3 * (np.clip(rs + .0080 - line(pts), 0, None) ** 2).sum()
        x = min((minimize(cost, np.array(easy) + q, method="Powell", options=dict(maxiter=4000)) for q in (0, .2, -.2)), key=lambda m: m.fun).x; p = P[F, 1]; new[F, 1] = p
        for j, (d, q) in enumerate(finger(F, x), 1): turns[F, j] = between(P[F, j + 1] - P[F, j], d); new[F, j + 1] = q
        print(f"  finger {F}: {np.round(x, 2)}", f"misses by {1000 * np.linalg.norm(new[F, 4] - goal[F]):.1f} mm" if F in goal else "")
    T = [P[1, k] for k in (1, 2, 3, 4)]; want = hold + up * .004 + off(a * .55 - f * .80) * (rs + pad[1])

    def thumb(x):
        r1 = Rotation.from_rotvec(x[:3]); r2 = Rotation.from_rotvec(x[3:6]) * r1; r3 = Rotation.from_rotvec(x[6:9]) * r2; p2 = T[0] + r1.apply(T[1] - T[0]); p3 = p2 + r2.apply(T[2] - T[1]); return (r1, r2, r3), (T[0], p2, p3, p3 + r3.apply(T[3] - T[2]))

    others = np.array([new[F, j] * (1 - t) + new[F, j + 1] * t for F in (2, 3) for j in (1, 2, 3) for t in (0, .33, .67)] + [new[2, 4], new[3, 4]])
    def cost(x):
        _, q = thumb(x); e = .010 * (x[:3] @ x[:3]) + .012 * (x[3:] @ x[3:]) + 4e3 * ((q[3] - want) ** 2).sum(); pts = np.array([q[k] * (1 - t) + q[k + 1] * t for k in (0, 1, 2) for t in (.25, .5, .75)]); gap = np.linalg.norm(pts[:, None] - others[None], axis=2).min(1)
        return e + 4e3 * (np.clip(rs + .0085 - line(pts), 0, None) ** 2).sum() + 4e3 * (np.clip(.0150 - gap, 0, None) ** 2).sum()
    best = min((minimize(cost, x0, method="Powell", options=dict(maxiter=8000)) for x0 in (np.zeros(9), np.r_[a * .4, a * .3, a * .3], np.r_[-a * .4, -a * .3, -a * .3], np.r_[f * .4, f * .2, f * .2])), key=lambda m: m.fun); rot, q = thumb(best.x)
    print(f"  thumb misses by {1000 * np.linalg.norm(q[3] - want):.1f} mm")
    for j in (1, 2, 3): turns[1, j] = rot[j - 1]; new[1, j] = q[j - 1]
    move = np.zeros_like(v)
    for (F, j), R in turns.items(): k = w[:, col(F, j)][:, None]; move += k * (R.apply(v - P[F, j]) + new[F, j] - v)
    v += move; return hold, up


for out in sys.argv[1:] or ("hjalm", "kilt", "idag"):
    fig = "hjalm" if out == "idag" else out
    b, d = np.load(SRC / f"kropp-{fig}.npz"), np.load(SRC / f"delar-{fig}.npz")
    names = [str(n) for n in b["joint_names"]]; J = {n: turn(p) for n, p in zip(names, b["joints"])}
    Wb = np.zeros((len(b["body_v"]), len(BONES)))
    for k, n in enumerate(names): Wb[:, ix[merged(n)]] += b["body_w"][:, k]
    bare = Wb.sum(1) < 1e-6; Wb[bare, ix["head"]] = 1; Wb /= Wb.sum(1, keepdims=True)
    skin = turn(d["hud|v"]).astype(float); used = np.unique(d["hud|f"]); tree = cKDTree(skin[used])
    head = J["neck01"] + (J["head"] - J["neck01"]) * 1.2
    joints = dict(hips=J["root"], spine=J["spine05"], chest=J["spine02"], neck=J["neck01"], head=head)
    for s in "LR":
        for to, n in dict(clav="clavicle", uarm="upperarm01", uarb="upperarm02", farm="lowerarm01", farb="lowerarm02", hand="wrist", thigh="upperleg01", shin="lowerleg01", foot="foot").items(): joints[to + s] = J[f"{n}.{s}"]
    grips = {}; ROD = {"L": .0095, "R": .0134}     # the chisel and the hammer's shaft
    for s in "LR":            # the hole in the closed hand: its middle, the way of a shaft (towards the thumb) and of the knuckles
        k = lambda f, j: J[f"finger{f}-{j}.{s}"]
        a = (k(2, 1) + k(2, 2)) / 2 - (k(5, 1) + k(5, 2)) / 2; a /= np.linalg.norm(a)
        o = np.mean([(k(f, 1) + k(f, 2) + k(f, 3) * 2) / 4 for f in (2, 3, 4, 5)], 0) if fig == "hjalm" else np.mean([(k(f, 2) + k(f, 3) + J[f"metacarpal{min(f, 4)}.{s}"] * .35 + k(f, 1) * .65) / 3 for f in (2, 3, 4, 5)], 0)
        f_ = np.mean([k(f, 1) for f in (2, 3, 4, 5)], 0) - J["wrist." + s]; f_ -= a * (f_ @ a); f_ /= np.linalg.norm(f_)
        if fig == "kilt":
            a2 = turn(b["shaft"][1]); a = a2 / np.linalg.norm(a2) * np.sign(a2 @ a); at = turn(b["shaft"][2 if s == "L" else 3]); o = at; f_ -= a * (f_ @ a); f_ /= np.linalg.norm(f_)
        if out != "idag": o = close_hand(skin, b["body_w"], names, J, s, a, f_, .013 if fig == "hjalm" else ROD[s])
        elif s == "R": o, a = hold_pen(skin, b["body_w"], names, J, s, a, f_, .0045); f_ -= a * (f_ @ a); f_ /= np.linalg.norm(f_)      # the left hand stays open
        grips[s] = dict(o=o.round(5).tolist(), a=a.round(5).tolist(), f=f_.round(5).tolist())
    parts, blob, at0 = [], [], 0

    def put(x, kind):
        global at0
        raw = np.ascontiguousarray(x.astype(kind)).tobytes(); raw += b"\0" * (-len(raw) % 4)
        blob.append(raw); a = at0; at0 += len(raw); return [a, int(np.size(x))]

    for n in dict.fromkeys(k.split("|")[0] for k in d.files):
        v, f, uv = turn(d[n + "|v"]), d[n + "|f"], d[n + "|uv"]; keep = np.unique(f); f = np.searchsorted(keep, f); v, uv = v[keep], uv[keep]
        W = np.zeros((len(v), len(BONES))); x, y = v[:, 0], v[:, 1]; side = n[-1] if n[-2:] in ("-L", "-R") else ("L" if n.endswith("-v") else "R")
        tool = n in ("skaft", "slagga")
        if n == "hud": W = Wb[keep]; v = skin[keep].astype(v.dtype)
        elif n == "tatuering":
            # each dot follows the very triangle of skin it lies on, so the mark never sinks into a bent arm
            sv, sf = turn(d["hud|v"]), d["hud|f"]; sf = sf[np.linalg.norm(sv[sf].mean(1) - v.mean(0), axis=1) < .16]; A, B_, C = (sv[sf[:, k]] for k in range(3))
            e0, e1 = B_ - A, C - A; nn = np.cross(e0, e1); d00, d01, d11 = (e0 * e0).sum(1), (e0 * e1).sum(1), (e1 * e1).sum(1); den = d00 * d11 - d01 * d01 + 1e-20; nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-20
            near = cKDTree((A + B_ + C) / 3).query(v, k=24)[1]; w_ = v[:, None] - A[near]; d20, d21 = (w_ * e0[near]).sum(2), (w_ * e1[near]).sum(2)
            l1 = (d11[near] * d20 - d01[near] * d21) / den[near]; l2 = (d00[near] * d21 - d01[near] * d20) / den[near]; L_ = np.stack([1 - l1 - l2, l1, l2], 2)
            L_ = np.clip(L_, 0, None); L_ /= L_.sum(2, keepdims=True); foot = (L_[..., None] * sv[sf[near]]).sum(2); best = np.linalg.norm(v[:, None] - foot, axis=2).argmin(1); r_ = np.arange(len(v)); tri, lb = sf[near[r_, best]], L_[r_, best]
            W = (Wb[tri] * lb[..., None]).sum(1); up_ = nn[near[r_, best]]; up_ *= np.sign(np.median(((v - foot[r_, best]) * up_).sum(1))); v = (foot[r_, best] + up_ * .0011).astype(v.dtype)
        elif n in ("vast", "tunika"):
            lo, hi = smooth(1.00, 1.14, y), smooth(1.14, 1.32, y); W[:, ix["hips"]] = 1 - lo; W[:, ix["spine"]] = lo * (1 - hi); W[:, ix["chest"]] = lo * hi
            for s, m in (("L", x), ("R", -x)):
                c = .62 * smooth(.09, .20, m) * smooth(1.30, 1.44, y); W *= (1 - c)[:, None]; W[:, ix["clav" + s]] += c
        elif n.startswith("arm-"):               # sleeves
            a, e = joints["uarm" + side], joints["farm" + side]; t = (v - a) @ (e - a) / ((e - a) @ (e - a)); c = smooth(.25, -.12, t); W[:, ix["clav" + side]] = c; lo = smooth(.2, .6, t); W[:, ix["uarm" + side]] = (1 - c) * (1 - lo); W[:, ix["uarb" + side]] = (1 - c) * lo
        elif n == "balte" or n == "balte-ande": W[:, ix["hips"]] = 1
        elif n == "kjol":
            t = smooth(.93, .50, y) * .72; q = smooth(-.13, .13, x); W[:, ix["hips"]] = 1 - t; W[:, ix["thighL"]] = t * q; W[:, ix["thighR"]] = t * (1 - q)
        elif n.startswith("byxben"):
            s = side; t = smooth(.97, .76, y); k = smooth(.60, .44, y); W[:, ix["hips"]] = 1 - t; W[:, ix["thigh" + s]] = t * (1 - k); W[:, ix["shin" + s]] = t * k
        elif n.startswith("sko-"): W[:, ix["foot" + side]] = 1
        elif n.startswith("skaft-"): t = smooth(.09, .16, y); W[:, ix["foot" + side]] = 1 - t; W[:, ix["shin" + side]] = t
        elif n.startswith("armband"): W[:, ix["farb" + side]] = 1
        elif n == "skagg":                       # its lower end rests on the chest
            t = smooth(1.60, 1.44, y) * .92; W[:, ix["head"]] = 1 - t; W[:, ix["chest"]] = t
        else: W[:, ix["head"]] = 1
        if tool:                                 # out of his hands: its own axes, the shaft along y and the head's face along z
            p, s_ = turn(b["shaft"][3]), turn(b["shaft"][1]); s_ /= np.linalg.norm(s_); g = np.array(grips["R"]["f"]); g -= s_ * (g @ s_); g /= np.linalg.norm(g)
            v = (v - p) @ np.stack([np.cross(s_, g), s_, g], 1)
            if n == "skaft": v = v * np.array([.75, 1, .75])     # thin enough for his hand to close round
        o = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, o, 1); w /= w.sum(1, keepdims=True)
        t = f"{fig}-{n}.jpg" if n + "|tex" in d.files else ""
        if t: Image.open(SRC / f"tex-{fig}-{n}.png").convert("RGB").save(OUT / t, quality=93)
        parts.append(dict(name=n, tool=tool, tex=t, color=d[n + "|color"].round(4).tolist(), v=put(v, "<f4"), uv=put(uv, "<f4"), f=put(f, "<u4"), si=put(o, "<u2"), sw=put(w, "<f4")))
    (OUT / f"{out}.bin").write_bytes(b"".join(blob))
    (OUT / f"{out}.json").write_text(json.dumps(dict(bones=BONES, joints={k: joints[k].round(5).tolist() for k in BONES}, grips=grips, parts=parts)))
    print(out, len(parts), "parts", at0 // 1000, "kB", grips)
shutil.copy(SRC / "logga.png", OUT / "logga.png")
