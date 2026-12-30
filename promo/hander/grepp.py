"""Pose a MakeHuman hand round a pen (or a phone, a tablet), so that the pads of the fingers touch it, and write the posed mesh.
    .venv/bin/python promo/hander/grepp.py erik penna       # or peka, telefon, platta: promo/out/hander/grepp/erik-penna.npz

Page space, metres: x to the right, y up the page, z out of it. The pen's tip is the origin."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R

OUT = Path(__file__).resolve().parents[1] / "out"
FOLK = OUT / "assets/folk"  # MakeHuman bodies (CC0): <name>.json, .bin and -bare.png


def unit(v):
    return np.asarray(v, float) / np.linalg.norm(v)


class Hand:
    def __init__(s, who, side="Right"):
        d = json.loads((FOLK / f"{who}.json").read_text())
        s.raw = (FOLK / f"{who}.bin").read_bytes()
        s.d, s.who, s.side = d, who, side
        s.J = {k: np.array(v) for k, v in d["joints"].items()}
        s.T = {k: np.array(v) for k, v in d["tips"].items()}
        J, H = s.J, s.J[side + "Hand"]

        def j(n):
            return J[f"{side}Finger{n}"]

        s.along = unit(j(31) - H)
        t = j(21) - j(51)
        s.thumb = unit(t - s.along * (t @ s.along))
        s.palm = np.cross(s.along, s.thumb) * (1 if side == "Left" else -1)
        s.size = np.linalg.norm(j(31) - H) / 0.114  # erik's hand is 1
        s.rest, s.axis = {}, {}
        for f in range(1, 6):
            for n in range(1, 4):
                b = f"{f}{n}"
                s.rest[b] = unit(s.T[f"{side}Finger{b}"] - j(b))
                s.axis[b] = unit(
                    np.cross(s.rest[b], s.palm if f > 1 else unit(s.palm * 0.55 - s.thumb * 0.85))
                )  # bends the finger in
        s.len = {b: np.linalg.norm(s.T[f"{side}Finger{b}"] - j(b)) for b in s.rest}

    # x: hand position 3, hand turn 3, then for each finger: flex1 spread1 flex2 flex3; the thumb has a twist too
    def pose(s, x):
        q = {"H": R.from_rotvec(x[3:6])}
        p = {"H": x[:3]}
        k = 6
        for f in range(1, 6):
            a = x[k : k + (5 if f == 1 else 4)]
            k += len(a)
            one = R.from_rotvec(s.axis[f"{f}1"] * a[0]) * R.from_rotvec(
                (s.palm if f > 1 else unit(np.cross(s.axis["11"], s.rest["11"]))) * a[1]
            )
            if f == 1:
                one = one * R.from_rotvec(s.rest["11"] * a[4])
            up, base = "H", s.J[s.side + "Hand"]
            for n, turn in (
                (1, one),
                (2, R.from_rotvec(s.axis[f"{f}2"] * a[2])),
                (3, R.from_rotvec(s.axis[f"{f}3"] * a[3])),
            ):
                b = f"{f}{n}"
                joint = s.J[f"{s.side}Finger{b}"]
                q[b] = q[up] * turn
                p[b] = p[up] + q[up].apply(joint - base)
                up, base = b, joint
        return q, p

    def spot(s, q, p, b, part, off):
        """A point of a finger: `part` of the way along the bone, and `off` metres out of it: (inwards, towards the thumb's side)."""
        inn = np.cross(s.axis[b], s.rest[b])
        side = s.axis[b] * (1 if s.side == "Right" else -1)
        side = side if side @ s.thumb > 0 or b[0] == "1" else -side
        return p[b] + q[b].apply(
            s.rest[b] * s.len[b] * part + inn * off[0] * s.size + side * off[1] * s.size
        )

    def normals(s):
        q = next(q for q in s.d["parts"] if q["name"] == "bare")
        return np.frombuffer(s.raw, np.float32, q["n"][1], q["n"][0]).reshape(-1, 3).astype(float)

    def part(s, name):
        for q in s.d["parts"]:
            if q["name"] == name:

                def g(k, t, n, q=q):
                    return np.frombuffer(s.raw, t, q[k][1], q[k][0]).reshape(-1, n)

                return (
                    g("v", np.float32, 3).astype(float),
                    g("f", np.uint32, 3).astype(int),
                    g("si", np.uint16, 4),
                    g("sw", np.float32, 4).astype(float),
                    (g("uv", np.float32, 2) if q.get("uv") else None),
                    q["look"],
                )

    def mesh(s, name, q, p, keep=None):
        v, f, si, sw, uv, look = s.part(name)
        names = s.d["bones"]
        out = np.zeros_like(v)
        mine = np.zeros(len(v))
        for i, b in enumerate(names):
            w = np.where(si == i, sw, 0).sum(1)
            if not w.any() or b not in q:
                continue
            out += w[:, None] * (q[b].apply(v - s.J[b]) + p[b])
            mine += w
        ok = mine > 0.985
        f = f[ok[f].all(1)]
        used = np.unique(f)
        new = np.full(len(v), -1)
        new[used] = np.arange(len(used))
        return out[used] / mine[used, None], new[f], (uv[used] if uv is not None else None), look

    def bones(s, q, p, elbow, shoulder):
        """The names of all bones of the arm: the fingers as posed, the forearm to `elbow` and the upper arm to `shoulder` (directions)."""
        S = s.side
        Q, P = {S + "Hand": q["H"]}, {S + "Hand": p["H"]}
        for b in s.rest:
            Q[f"{S}Finger{b}"], P[f"{S}Finger{b}"] = q[b], p[b]
        for b in ("FingerBase", "HandFinger1"):
            Q[S + b] = q["H"]
            P[S + b] = p["H"] + q["H"].apply(s.J[S + b] - s.J[S + "Hand"])
        b = S[0] + "Thumb"
        Q[b] = q["H"]
        P[b] = p["H"] + q["H"].apply(s.J[b] - s.J[S + "Hand"])

        def swing(qq, a, to):
            now = unit(qq.apply(a))
            c = np.cross(now, to)
            n = np.linalg.norm(c)
            return (
                R.from_rotvec(c / n * np.arctan2(n, now @ to)) if n > 1e-9 else R.identity()
            ) * qq

        fore = s.J[S + "ForeArm"] - s.J[S + "Hand"]
        qf = swing(q["H"], fore, unit(elbow))
        Q[S + "ForeArm"] = qf
        P[S + "ForeArm"] = p["H"] + qf.apply(fore)
        arm = s.J[S + "Arm"] - s.J[S + "ForeArm"]
        qa = swing(qf, arm, unit(shoulder))
        Q[S + "Arm"] = qa
        P[S + "Arm"] = P[S + "ForeArm"] + qa.apply(arm)
        return Q, P


RAD = 0.0043
x0size, SIDE = 0.7, [0]


def pen(h, lean, elbow, seeds=8):
    z = h.size
    lean0 = lean

    def way(x):
        a, e = x[-2], x[-1]
        return np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])

    def off(pt, L):  # nearest place on the pen's axis: how far up, and the way out to the point
        u = pt @ L
        w = pt - L * u
        return u, np.linalg.norm(w), w / (np.linalg.norm(w) + 1e-9)

    e = unit(elbow)
    rest = np.concatenate(
        [
            [0] * 6,
            [0.35, 0.0, 0.45, 0.35, 0],
            [0.75, 0.0, 0.75, 0.35],
            [0.95, 0.0, 0.95, 0.5],
            [1.15, 0, 1.15, 0.6],
            [1.2, 0.0, 1.2, 0.6],
            lean0,
        ]
    )
    loose = np.concatenate(
        [
            [1e9] * 6,
            [0.5, 0.45, 0.45, 0.4, 0.4],
            [0.35, 0.16, 0.35, 0.25],
            [0.35, 0.1, 0.35, 0.25],
            [0.35, 0.1, 0.4, 0.3],
            [0.4, 0.14, 0.4, 0.3],
            [0.3, 0.16],
        ]
    )
    v, _, si, sw, _, _ = h.part("bare")
    names = h.d["bones"]
    web = np.zeros(len(v))
    for n in ("Hand", "Finger11", "Finger12", "Finger21", "Finger22"):
        web += np.where(si == names.index(h.side + n), sw, 0).sum(1)
    back = (v - h.J[h.side + "Hand"]) @ h.along > 0.035 * z
    keep = np.flatnonzero((web > 0.98) & back)[::2]
    V = v[keep]
    NN = h.normals()[keep]
    W = {
        b: np.where(si[keep] == names.index(h.side + n), sw[keep], 0).sum(1)
        for b, n in (
            ("H", "Hand"),
            ("11", "Finger11"),
            ("12", "Finger12"),
            ("21", "Finger21"),
            ("22", "Finger22"),
        )
    }

    def cost(x):
        L = way(x)
        q, p = h.pose(x)
        r = []

        def mm(v, s=1.0):
            return r.extend(np.atleast_1d(v) * 1000 / s)

        fi = h.spot(q, p, "23", 0.62, (0.0068, 0))
        th = h.spot(q, p, "13", 0.6, (0.0080, 0))
        mi = h.spot(q, p, "33", 0.5, (0.0015, 0.0074))
        out = {}
        for n, pt, up in (("i", fi, 0.037), ("t", th, 0.041), ("m", mi, 0.030)):
            u, d, w = off(pt, L)
            out[n] = w
            mm(d - RAD, 0.35)
            mm(u - up * (0.6 + 0.4 * z), 4)
        # the pads face the pen
        r += [2.5 * (1 + h_in(q, "23") @ out["i"]), 2.5 * (1 + h_in(q, "13") @ out["t"])]
        r += [
            2.2 * (out["i"] @ out["t"] + 0.45),
            2.2 * (out["i"] @ out["m"] + 0.45),
            2.2 * (out["t"] @ out["m"] + 0.4),
        ]
        u, d, w = off(p["21"], L)
        mm(max(0, 0.0125 * z + RAD - d), 0.7)
        mm(max(0, d - 0.019 * z - RAD), 3)  # the pen lies by the knuckle of the index finger
        u, d, w = off(h.spot(q, p, "11", 0.9, (0, 0)), L)
        mm(max(0, 0.013 * z + RAD - d), 1)
        S = sum(
            w[:, None]
            * (q[b].apply(V - h.J[h.side + ("Hand" if b == "H" else "Finger" + b)]) + p[b])
            for b, w in W.items()
        )
        u = S @ L
        d = np.linalg.norm(S - u[:, None] * L, axis=1)
        gap = np.where((u > 0) & (u < 0.15), d - RAD, 1)
        # on which side of the skin the pen lies: out of it, all the way from the fingertips to its end
        N = sum(w[:, None] * q[b].apply(NN) for b, w in W.items())
        A = np.linspace(0.05 * z, 0.125, 14)[:, None] * L
        far = np.linalg.norm(A[:, None] - S[None], axis=2)
        near = far.argmin(1)
        sg = ((A - S[near]) * N[near]).sum(1)
        mm(np.minimum(0, sg - RAD - 0.0004), 0.5)
        flat = unit(L * [1, 1, 0])
        for b in ("13", "23", "33", "43", "53"):
            mm(min(0, h.spot(q, p, b, 1, (0, 0)) @ flat - (0.017 if b < "4" else 0.010)), 1)
        mm(max(0, gap.min() - 0.001), 3)
        SIDE[:] = [sg.min() * 1000]
        # what lies on the paper: the side of the little finger, and the heel of the hand; nothing goes through it
        for b, t, rad in (
            ("53", 1, 0.0055),
            ("52", 1, 0.0070),
            ("51", 0.5, 0.0085),
            ("43", 1, 0.006),
            ("42", 1, 0.0075),
            ("33", 1, 0.0065),
            ("23", 1, 0.006),
            ("13", 1, 0.007),
        ):
            zz = h.spot(q, p, b, t, (0, 0))[2] - rad * z
            mm(min(0, zz), 0.5)
            if b in ("53", "52", "51"):
                mm(max(0, zz), 3)
        heel = p["H"] + q["H"].apply((h.J[h.side + "Finger51"] - h.J[h.side + "Hand"]) * 0.25)
        mm(heel[2] - 0.021 * z, 2.5)
        # neighbours lie beside each other
        for a, b, w in (
            ("23", "33", 0.0155),
            ("32", "42", 0.0165),
            ("33", "43", 0.0150),
            ("42", "52", 0.0155),
            ("43", "53", 0.0140),
            ("22", "32", 0.017),
        ):
            d = np.linalg.norm(h.spot(q, p, a, 0.5, (0, 0)) - h.spot(q, p, b, 0.5, (0, 0)))
            mm(min(0, d - w * z), 0.8)
            mm(max(0, d - w * 1.25 * z), 4)
        # the wrist: a little bent back, straight sideways
        F = q["H"].apply(h.along)
        up = -q["H"].apply(h.palm)
        t = q["H"].apply(h.thumb)
        r += [3 * (F @ -e - 0.93), 5 * (t @ e)]
        r += list(((x - rest) / loose)[6:] * 1.0)
        flex = x[[6, 8, 9, 11, 13, 14, 15, 17, 18, 19, 21, 22, 23, 25, 26]]
        r += list(6 * np.minimum(0, flex + 0.05)) + list(6 * np.maximum(0, flex - 1.75))
        return np.array(r)

    def h_in(q, b):
        return q[b].apply(np.cross(h.axis[b], h.rest[b]))

    best = None
    rng = np.random.default_rng(2)

    def basis(a, pa):
        return R.from_matrix(
            np.stack([a, pa, np.cross(a, pa)], 1)
            @ np.stack([h.along, h.palm, np.cross(h.along, h.palm)], 1).T
        )

    good = Path(__file__).with_name("bra.npy")
    for i in range(5 if good.exists() else seeds):
        a = unit(-e * np.array([1, 1, 0]) + np.array([0, 0, -0.1]) + rng.normal(0, 0.15, 3))
        pa = np.array([-0.55, -0.2, -0.6]) + rng.normal(0, 0.3, 3)
        pa = unit(pa - a * (pa @ a))
        x = rest.copy()
        x[3:6] = basis(a, pa).as_rotvec()
        x[:3] = -a * 0.12 * z + np.array([0.01, 0, 0.05])
        x[6:-2] += rng.normal(0, 0.1, len(x) - 8)
        if good.exists():
            x = np.load(good)
            x[:3] *= z / x0size
            x[6:-2] += rng.normal(0, 0.05 * i, len(x) - 8)
        s = least_squares(cost, x, loss="soft_l1", max_nfev=60)
        if best is None or s.cost < best.cost:
            best = s
    best = least_squares(cost, best.x, max_nfev=60)
    q, p = h.pose(best.x)
    return q, p, best, way(best.x)


def box(pt, half, mid, round_=0.002):
    """How far a point is from a slab with rounded edges; less than 0 inside it."""
    d = np.abs(pt - mid) - half + round_
    return np.linalg.norm(np.maximum(d, 0)) + min(0, d.max()) - round_


def start(h, along, palm, at):
    a = unit(along)
    y = unit(np.asarray(palm, float) - a * (a @ palm))

    def B(a, y):
        return np.stack([a, y, np.cross(a, y)], 1)

    q = R.from_matrix(B(a, y) @ B(h.along, h.palm).T)
    return np.concatenate(
        [np.asarray(at) - q.apply(h.J[h.side + "Finger31"] - h.J[h.side + "Hand"]), q.as_rotvec()]
    )


LIMIT = np.concatenate(
    [
        [1e9] * 6,
        [0.5, 0.5, 0.45, 0.4, 0.5],
        [0.35, 0.12, 0.35, 0.25],
        [0.35, 0.08, 0.35, 0.25],
        [0.35, 0.08, 0.4, 0.3],
        [0.4, 0.12, 0.4, 0.3],
    ]
)


def solve(h, x0, terms, elbow, wrist=3.0, tries=5):
    rest = x0.copy()
    e = unit(elbow)
    rng = np.random.default_rng(3)
    z = h.size

    def cost(x):
        q, p = h.pose(x)
        r = []
        terms(q, p, lambda v, s=1.0: r.extend(np.atleast_1d(v) * 1000 / s), r)
        for a, b, w in (
            ("23", "33", 0.0155),
            ("33", "43", 0.0150),
            ("43", "53", 0.0140),
            ("22", "32", 0.017),
            ("32", "42", 0.0165),
            ("42", "52", 0.0155),
        ):
            d = np.linalg.norm(h.spot(q, p, a, 0.5, (0, 0)) - h.spot(q, p, b, 0.5, (0, 0)))
            r.append(1000 * min(0, d - w * z) / 0.8)
        F, t = q["H"].apply(h.along), q["H"].apply(h.thumb)
        r += [wrist * (F @ -e - 0.93), wrist * (t @ e)]
        r += list(((x - rest) / LIMIT)[6:])
        flex = x[[6, 8, 9, 11, 13, 14, 15, 17, 18, 19, 21, 22, 23, 25, 26]]
        return np.array(
            r + list(6 * np.minimum(0, flex + 0.1)) + list(6 * np.maximum(0, flex - 1.75))
        )

    best = None
    for i in range(tries):
        x = x0.copy()
        x[6:] += rng.normal(0, 0.06 * i, 21)
        x[:3] += rng.normal(0, 0.004 * i, 3)
        s = least_squares(cost, x, loss="soft_l1", max_nfev=50)
        if best is None or s.cost < best.cost:
            best = s
    best = least_squares(cost, best.x, max_nfev=50)
    return *h.pose(best.x), best


FLESH = {"11": 0.012, "12": 0.0100, "13": 0.0085, "1": 0.0095, "2": 0.0085, "3": 0.0070}


def clear(h, q, p, dist, mm, skip=()):
    """No finger goes through the thing: dist gives how far a point is from it."""
    for f in range(1, 6):
        for n in range(1, 4):
            b = f"{f}{n}"
            rad = FLESH[b if b in FLESH else b[1]] * h.size
            if b not in skip:
                for part in (0.3, 0.7, 1.0):
                    mm(
                        min(
                            0,
                            dist(h.spot(q, p, b, part, (0, 0)))
                            - rad
                            + (0.002 if b[1] == "3" else 0),
                        ),
                        0.4,
                    )
    for f in "2345":
        for part in (0.0, 0.35, 0.7):
            c = p["H"] + (p[f + "1"] - p["H"]) * (1 - part)
            mm(min(0, dist(c) - 0.0125 * h.size), 0.4)


def phone(h, elbow):  # its middle is the origin, the glass faces us
    half, mid = np.array([0.0365, 0.0745, 0.0042]), np.array([0, 0, -0.0042])

    def D(pt):
        return box(pt, half, mid)

    x0 = np.concatenate(
        [
            start(h, [0.80, 0.60, 0], [0, 0, 1], [0.004, -0.018, -0.022]),
            [0.1, 0.1, 0.15, 0.15, 0],
            [0.5, 0.05, 0.7, 0.4],
            [0.5, 0, 0.75, 0.45],
            [0.5, 0, 0.8, 0.45],
            [0.5, -0.05, 0.8, 0.45],
        ]
    )
    ys = {"2": 0.036, "3": 0.012, "4": -0.012, "5": -0.034}

    def terms(q, p, mm, r):
        for f, y in ys.items():
            pad = h.spot(q, p, f + "3", 0.65, (0.0068, 0))
            mm(D(pad), 0.5)
            mm(pad[0] - 0.0365, 1.5)
            mm(pad[1] - y, 6)
            mm(min(0, pad[2] + 0.006), 1)
            tip = h.spot(q, p, f + "3", 1, (0, 0))
            mm(max(0, tip[2] - 0.008), 2)
        t = h.spot(q, p, "13", 0.55, (0.0080, 0))
        mm(D(t), 0.5)
        mm(t[0] + 0.0365, 1.2)
        mm(t[1] - 0.030, 6)
        mm(t[2] + 0.001, 2)
        tt = h.spot(q, p, "13", 1, (0, 0))
        mm(max(0, tt[0] + 0.034), 1.5)
        clear(h, q, p, D, mm)

    return solve(h, x0, terms, elbow)


def slate(h, elbow):  # the left edge is x = 0, where it is held is y = 0, the front is z = 0
    half, mid = np.array([0.094, 0.20, 0.0024]), np.array([0.094, 0, -0.0024])

    def D(pt):
        return box(pt, half, mid)

    x0 = np.concatenate(
        [
            start(h, [0.80, 0.60, -0.02], [0, 0, 1], [0.040, 0.004, -0.0195]),
            [0.35, 0.3, 0.25, 0.1, 0.3],
            [0.12, 0.08, 0.15, 0.1],
            [0.12, 0.02, 0.15, 0.1],
            [0.14, -0.02, 0.18, 0.1],
            [0.18, -0.10, 0.2, 0.1],
        ]
    )

    def terms(q, p, mm, r):
        for f in "2345":
            pad = h.spot(q, p, f + "3", 0.65, (0.0068, 0))
            mm(pad[2] + 0.0048, 1.2)
        t = h.spot(q, p, "13", 0.6, (0.0080, 0))
        mm(t[2], 0.4)
        mm(t[0] - 0.013, 1.5)
        mm(t[1] - 0.034, 6)
        mm(p["31"][0] - 0.040, 3)
        mm(max(0, p["11"][0] + 0.012), 0.8)
        r.append(2.5 * (1 + q["13"].apply(np.cross(h.axis["13"], h.rest["13"]))[2] * 1))
        clear(h, q, p, D, mm)

    return solve(h, x0, terms, elbow)


def point(h, elbow):  # the tip of the index finger touches the origin
    z = h.size
    x0 = np.concatenate(
        [
            start(h, [-0.62, 0.55, -0.52], [-0.35, -0.35, -0.75], [0.07 * z, -0.06 * z, 0.055 * z]),
            [0.3, 0.1, 0.4, 0.3, 0],
            [0.12, 0, 0.22, 0.12],
            [1.0, 0, 1.25, 0.7],
            [1.15, 0, 1.3, 0.7],
            [1.2, 0, 1.25, 0.7],
        ]
    )

    def terms(q, p, mm, r):
        t = h.spot(q, p, "23", 0.92, (0.0055, 0))
        mm(t, 0.4)
        t3 = p["23"]
        mm(max(0, 0.017 * z - t3[2]), 1)
        mm(max(0, t3[2] - 0.026 * z), 2)
        for b in ("33", "43", "53", "13", "32", "42", "52", "31", "41", "51"):
            mm(min(0, h.spot(q, p, b, 1, (0, 0))[2] - 0.008 * z), 0.5)
        heel = p["H"]
        mm(max(0, heel[2] - 0.045), 3)
        mm(min(0, heel[2] - 0.024 * z), 1)
        r.append(2 * (q["H"].apply(h.palm)[2] + 0.8))

    return solve(h, x0, terms, elbow, 4.0)


if __name__ == "__main__":
    import time

    t = time.time()
    who, kind = sys.argv[1:3]
    side = "Left" if kind in ("telefon", "platta") else "Right"
    h = Hand(who, side)
    more = {}
    if kind == "penna":
        elbow = np.array([0.70, -0.70, 0.10])
        q, p, s, L = pen(h, np.radians([-28, 46]), elbow)
        more["lean"] = L
        up = [0.72, -0.68, 0.16]
        if "--bra" in sys.argv:
            np.save(Path(__file__).with_name("bra.npy"), s.x)
    else:
        elbow = {
            "telefon": [-0.42, -0.88, -0.12],
            "platta": [-0.60, -0.78, -0.12],
            "peka": [0.70, -0.70, 0.06],
        }[kind]
        up = {"peka": [0.72, -0.68, 0.16]}.get(kind, [elbow[0], elbow[1], 0.05])
        q, p, s = {"telefon": phone, "platta": slate, "peka": point}[kind](h, np.array(elbow))
    Q, P = h.bones(q, p, elbow, unit(up))
    v, f, uv, _ = h.mesh("bare", Q, P)
    (OUT / "hander/grepp").mkdir(parents=True, exist_ok=True)
    np.savez(
        OUT / f"hander/grepp/{who}-{kind}.npz",
        kind=kind,
        size=h.size,
        wrist=P[side + "Hand"],
        elbow=P[side + "ForeArm"],
        shoulder=P[side + "Arm"],
        bare_v=v,
        bare_f=f,
        bare_uv=uv,
        **more,
    )
    print(
        who,
        kind,
        "pennan utanför huden, mm:",
        round(float(SIDE[0]) - RAD * 1000, 1),
        "kostnad",
        round(s.cost, 1),
        f"{time.time() - t:.0f} s",
        np.round(s.x[6:], 2).tolist(),
        np.round(v.min(0), 3),
        np.round(v.max(0), 3),
    )
