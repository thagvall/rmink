"""Helmet, beard, waistcoat, trousers and shoes on the body, sized after the drawing.

    .venv/bin/python promo/bild3d/hegwaldr/bygg.py hjalm|kilt

The front of the clothes is painted in the drawing's own pixels (18.png): px() and py() turn a place on the figure
into the place on the paper. Sides and back are not in the drawing; what is there is a guess, marked GUESS.
"""
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter, map_coordinates

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "output/bild3d/hegwaldr"
FIG = sys.argv[1]
K, X0, Y0 = .001744, 209, 1180          # metres per pixel; the middle and the ground of the drawing
px = lambda x: x / K + X0
py = lambda z: Y0 - z / K
Z = lambda y: (Y0 - y) * K
rng = np.random.default_rng(4)
WHITE, BLACK, BLUE, GOLD, GREY = (np.array(c, float) for c in ((252, 251, 247), (22, 22, 24), (43, 78, 214), (250, 208, 66), (150, 151, 154)))
parts = {}


def part(name, v, f, uv=None, tex=None, color=WHITE):
    v, f = np.asarray(v, float), np.asarray(f, int)
    parts[name] = dict(v=v, f=f, uv=np.zeros((len(v), 2)) if uv is None else np.asarray(uv, float), color=np.asarray(color) / 255)
    if tex is not None:
        Image.fromarray(np.clip(tex, 0, 255).astype(np.uint8)).save(OUT / f"tex-{FIG}-{name}.png")
        parts[name]["tex"] = True


def grid(rows, cols, close=True, flip=False):
    """Triangles of a sheet of rows x cols points; with close, the last column repeats the first (a seam in the UV)."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    a = (i * cols + j).ravel(); b, c, d = a + 1, a + cols, a + cols + 1
    f = np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, c], 1)])
    return f[:, ::-1] if flip else f


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(p, scale, seed):
    """Soft lumps in space, for folds."""
    r = np.random.default_rng(seed); out = 0
    for _ in range(6):
        d = r.normal(size=3) * scale
        out = out + np.sin(p @ d + r.uniform(0, 6.28))
    return out / 6


class Paint:
    """A texture where every dot knows its place on the figure."""

    def __init__(self, P, base=WHITE):
        self.P = P; self.c = np.broadcast_to(base, (*P.shape[:2], 3)).astype(float).copy()
        self.x, self.y = px(P[..., 0]), py(P[..., 2]); self.d = P[..., 1]

    def fill(self, mask, color):
        self.c[mask] = color

    def line(self, pts, w=4, where=True, color=BLACK, rough=.9):
        """A pen line through points on the paper, uneven like a hand's."""
        q = np.asarray(pts, float); best = np.full(self.x.shape, 1e9)
        for a, b in zip(q[:-1], q[1:]):
            d = b - a; t = np.clip(((self.x - a[0]) * d[0] + (self.y - a[1]) * d[1]) / (d @ d), 0, 1)
            best = np.minimum(best, np.hypot(self.x - a[0] - t * d[0], self.y - a[1] - t * d[1]))
        wob = rough * np.sin(self.y * .31 + self.x * .17 + q[0, 0])
        self.c[(best < w / 2 + wob * .5) & where] = color

    def hatch(self, mask, angle, gap=5, share=.7, color=BLACK):
        a = np.radians(angle); u = self.x * np.cos(a) + self.y * np.sin(a); w = -self.x * np.sin(a) + self.y * np.cos(a)
        keep = ((u + 1.2 * np.sin(w * .09)) % gap) < gap * share * (.8 + .3 * np.sin(w * .05 + np.floor(u / gap) * 2.1))
        self.c[mask & keep] = color


body = dict(np.load(OUT / f"kropp-{FIG}.npz"))
J = {str(n): p for n, p in zip(body["joint_names"], body["joints"])}

# ---- the head is drawn large: 1.2 times life, growing from the neck
bone = body["body_bone"].astype(str)
neck = J["neck01"]; S = 1.2
def grow(v, w=None):
    w = np.ones(len(v)) if w is None else w[:, None] if np.ndim(w) else w
    w = np.reshape(w, (-1, 1)); return v + w * (neck + (v - neck) * S - v)
torso_z = body["body_v"][:, 2]
armlike = np.array([b.startswith(("upperarm", "lowerarm", "wrist", "finger", "metacarpal", "shoulder", "clavicle")) for b in bone])
w = smooth(1.49, 1.57, torso_z) * ~armlike
B = grow(body["body_v"], w)
top_ = np.interp(np.abs(B[:, 0]), [.16, .24, .30], [1.455, 1.468, 1.50])          # the arm goes in under the waistcoat's shoulder
over_ = armlike & (np.abs(B[:, 0]) > .12) & (B[:, 2] > top_ - .05); B[over_, 2] = (top_ - .05 + .05 * np.tanh((B[:, 2] - top_ + .05) / .05))[over_]
in_ = np.array([b.startswith(("spine", "breast", "clavicle")) for b in bone]) & (B[:, 2] < 1.46); SK = B.copy(); SK[in_, :2] *= .86
eyes, teeth, brows = (grow(body[n + "_v"]) for n in ("eyes", "teeth", "brows"))
F = body["body_f"]; UV = body["body_uv"]
STONE = {"upperarm01.": [1.26, 1.42, 1.62, 1.58, 1.42], "lowerarm01.": [1.42, 1.60, 1.50, 1.28, 1.16]}       # a stonemason's arms, as drawn
swell = lambda t, k: CubicSpline(np.linspace(0, 1, 5), k)(np.clip(t, 0, 1))
if FIG == "hjalm": STONE["upperarm01."] = [1.16, 1.40, 1.62, 1.58, 1.42]           # as strong, from a shoulder that fits the waistcoat's armhole
for d in "LR":                                                # his arms are thicker than life too
    for b0, b1 in (("upperarm01.", "lowerarm01."), ("lowerarm01.", "wrist.")):
        a, b = J[b0 + d], J[b1 + d]; ax = b - a; t = (B - a) @ ax / (ax @ ax)
        sel = np.array([n.endswith("." + d) and n.startswith(b0[:8]) for n in bone]); foot = a + t[:, None] * ax
        B[sel] = (foot + (B - foot) * swell(t, STONE[b0])[:, None])[sel]
    if FIG == "kilt":
        a, b = J["lowerleg01." + d], J["foot." + d]; ax = b - a; t = (B - a) @ ax / (ax @ ax); sel = np.array([n.endswith("." + d) and n.startswith("lowerleg") for n in bone]); foot = a + t[:, None] * ax
        B[sel] = (foot + (B - foot) * swell(t, [1.10, 1.24, 1.26, 1.12, 1.0])[:, None])[sel]
if FIG == "hjalm": own_ = np.array([n.startswith(("upperarm", "lowerarm")) for n in bone]); SK[own_] = B[own_]
if FIG == "hjalm":                    # a full shoulder that reaches the waistcoat all the way round
    for d in "LR":
        a, b = J["upperarm01." + d], J["lowerarm01." + d]; ax = b - a; t = (SK - a) @ ax / (ax @ ax); foot = a + t[:, None] * ax
        sel = np.array([n.endswith("." + d) and n.startswith(("upperarm", "shoulder01")) for n in bone]); k_ = np.where([n.startswith("shoulder01") for n in bone], swell(t, STONE["upperarm01."]), 1)      # the shoulder grows with the arm, without a fold between them
        SK[sel] = (foot + (SK - foot) * k_[:, None])[sel]
        cap = np.interp(np.abs(SK[:, 0]), [.16, .21, .235, .26, .285, .31], [1.462, 1.476, 1.474, 1.466, 1.452, 1.43]); hi = sel & (SK[:, 2] > cap - .03); SK[hi, 2] = (cap - .03 + .03 * np.tanh((SK[:, 2] - cap + .03) / .03))[hi]
        lim = np.interp(np.abs(SK[:, 0]), [.15, .19, .23], [-.074, -.088, -.16]); fo = sel & (SK[:, 1] < lim + .02); SK[fo, 1] = (lim + .02 - .02 * np.tanh((lim + .02 - SK[:, 1]) / .02))[fo]          # no fold of skin sticking out in front of the armpit
if FIG == "kilt": own_ = armlike | np.array([n.startswith("lowerleg") for n in bone]); SK[own_] = B[own_]


def posmap(v, f, uv, size):
    """The place in space of every dot of a texture."""
    P = np.full((size, size, 3), np.nan); q = np.stack([uv[:, 0] * size, (1 - uv[:, 1]) * size], 1)
    for t in f:
        a, b, c = q[t]; lo = np.floor(np.min((a, b, c), 0)).astype(int) - 1; hi = np.ceil(np.max((a, b, c), 0)).astype(int) + 1
        if (hi - lo).max() > size / 4: continue
        yy, xx = np.mgrid[max(lo[1], 0):min(hi[1], size), max(lo[0], 0):min(hi[0], size)]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9 or not xx.size: continue
        l0 = ((b[1] - c[1]) * (xx + .5 - c[0]) + (c[0] - b[0]) * (yy + .5 - c[1])) / d
        l1 = ((c[1] - a[1]) * (xx + .5 - c[0]) + (a[0] - c[0]) * (yy + .5 - c[1])) / d; l2 = 1 - l0 - l1
        m = (l0 > -.25) & (l1 > -.25) & (l2 > -.25)
        P[yy[m], xx[m]] = l0[m][:, None] * v[t[0]] + l1[m][:, None] * v[t[1]] + l2[m][:, None] * v[t[2]]
    return P


# ---- skin: head, arms and shins; the rest is under the clothes
c = B[F].mean(1); fb = bone[F[:, 0]]
arm = np.array([b.startswith(("upperarm", "lowerarm", "wrist", "finger", "metacarpal", "shoulder01")) for b in fb])
nr_ = np.hypot(c[:, 0], c[:, 1] + .02)
keep = arm | (c[:, 2] > 1.55) | ((c[:, 2] > 1.40) & (nr_ < .088)) | ((c[:, 2] > 1.15) & (c[:, 2] < 1.42)) | ((c[:, 2] < (.40 if FIG == "hjalm" else .62)) & (c[:, 2] > .13))
if FIG == "kilt":                      # no skin under the sleeves
    for d in "LR":
        a, b = J["upperarm01." + d], J["lowerarm01." + d]; own_ = np.array([n.startswith(("upperarm", "shoulder01", "clav")) and n.endswith("." + d) for n in fb])
        keep &= ~(own_ & ((c - a) @ (b - a) / ((b - a) @ (b - a)) < .36))
sf = F[keep]
P = Paint(np.nan_to_num(posmap(B, sf, UV, 2048), nan=9.))
skin = ROOT / "output/verktyg/mpfb/extensions/.user/user_default/mpfb/data/skins/young_caucasian_male/"
src = np.asarray(Image.open(next(p for p in skin.glob("*.png") if "diffuse" in p.name.lower())).convert("RGB").resize((2048, 2048)), float)
red = gaussian_filter(src[..., 0] - src[..., 1], 3)
mouth = np.array([0, teeth[:, 1].min(), (teeth[:, 2].min() + teeth[:, 2].max()) / 2])
near = (np.abs(P.P[..., 0]) < .045) & (np.abs(P.P[..., 2] - mouth[2]) < .034) & (P.P[..., 1] < mouth[1] + .05)
P.fill(near & (red > np.percentile(red[near], 62)), (190, 112, 196))
nz = B[(np.abs(B[:, 0]) < .012) & (B[:, 2] > mouth[2] + .02) & (B[:, 2] < J["eye.L"][2] + .02)]; tipz = nz[nz[:, 1].argmin(), 2]; ez = eyes[:, 2].mean()
nose = P.P[..., 1] < mouth[1] + .04
P.line([(X0 + .017 / K, py(ez + .012)), (X0 + .011 / K, py(ez - .008)), (X0 + .013 / K, py(tipz + .016)), (X0 + .023 / K, py(tipz + .001)), (X0 + .018 / K, py(tipz - .009))], 1.5, nose, rough=.2)
P.line([(X0 - .022 / K, py(tipz + .004)), (X0 - .021 / K, py(tipz - .007)), (X0 - .013 / K, py(tipz - .010))], 1.4, nose, rough=.2)
part("hud", SK, sf, UV, P.c)
# the tattoo: Hegwaldr's mark (logga.png, made by logga.py) laid on his left upper arm, facing forwards and out
logo = np.asarray(Image.open(OUT / "logga.png").convert("RGBA"), float); lh, lw = logo.shape[:2]
D_ = ".R"; m1 = -1; face_ = np.radians(44 if FIG == "hjalm" else 72)     # always on his right arm (Tommy's choice)
a0, a1_ = J["upperarm01" + D_], J["lowerarm01" + D_]
n_ = np.array([m1 * np.sin(face_), -np.cos(face_), 0]); right = np.array([np.cos(face_), m1 * np.sin(face_), 0]); up = np.array([0, 0, 1.])
mid0 = a0 + (a1_ - a0) * (.46 if FIG == "hjalm" else .74); axis = a0 - a1_
lean = np.radians(-31) if FIG == "hjalm" else np.arctan2(-axis @ right, axis @ up) + np.radians(8)       # along the arm; 31: halfway between its two edges
right, up = right * np.cos(lean) + up * np.sin(lean), up * np.cos(lean) - right * np.sin(lean); mid0 = mid0 + right * .002 * m1
tall = .086 if FIG == "hjalm" else .078; wide = tall * lw / lh; M_ = 300
uu, vv = np.meshgrid(np.linspace(-.5, .5, M_), np.linspace(.5, -.5, M_)); at = np.stack([uu.ravel() * wide, vv.ravel() * tall], 1)
dep = np.full(len(at), -1.)
rolled = FIG == "hjalm"                # his mark is rolled round the bare arm: no stretching at the sides, and straight along it
if rolled:
    up = axis / np.linalg.norm(axis); n_ = n_ - up * (n_ @ up); n_ /= np.linalg.norm(n_); right = right - up * (right @ up) - n_ * (right @ n_); right /= np.linalg.norm(right); R0 = .080
for tr in SK[F[np.array([b.startswith(("upperarm", "lowerarm01", "shoulder")) and b.endswith(D_) for b in fb])]] - mid0:      # the arm's nearest surface under every dot
    if rolled:
        ang = np.arctan2(tr @ right, tr @ n_); a, b, c_ = np.stack([ang * R0, tr @ up], 1); de = np.hypot(tr @ right, tr @ n_)
        if np.abs(ang).max() > 1.4: continue
    else: a, b, c_ = np.stack([tr @ right, tr @ up], 1); de = tr @ n_
    dd = (b[1] - c_[1]) * (a[0] - c_[0]) + (c_[0] - b[0]) * (a[1] - c_[1])
    if abs(dd) < 1e-12: continue
    l0 = ((b[1] - c_[1]) * (at[:, 0] - c_[0]) + (c_[0] - b[0]) * (at[:, 1] - c_[1])) / dd; l1 = ((c_[1] - a[1]) * (at[:, 0] - c_[0]) + (a[0] - c_[0]) * (at[:, 1] - c_[1])) / dd; l2 = 1 - l0 - l1
    m_ = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6); dep[m_] = np.maximum(dep[m_], (l0 * de[0] + l1 * de[1] + l2 * de[2])[m_])
hit = dep > -.5; dep[~hit] = dep[hit].min()
lv = mid0 + at[:, :1] * right + at[:, 1:] * up + (dep[:, None] + .0012) * n_
if rolled: lv = mid0 + at[:, 1:] * up + (dep[:, None] + .0012) * (np.sin(at[:, :1] / R0) * right + np.cos(at[:, :1] / R0) * n_)
seen = logo[np.clip(((.5 - vv) * lh).astype(int), 0, lh - 1), np.clip(((uu + .5) * lw).astype(int), 0, lw - 1), 3].ravel() > 128; print('tattoo off the arm:', int((seen & ~hit).sum()), 'of', int(seen.sum()))
lf = grid(M_, M_, flip=True); lf = lf[seen[lf].all(1)]; al_ = logo[..., 3:] / 255
part("tatuering", lv, lf, np.stack([uu.ravel() + .5, vv.ravel() + .5], 1), logo[..., :3] * al_ + WHITE * (1 - al_))
part("tander", teeth, body["teeth_f"], color=WHITE)
part("bryn", brows + np.array([0, -.002, 0]), body["brows_f"], color=BLACK)

e = eyes; mid = lambda s: (e[s].min(0) + e[s].max(0)) / 2
uv = np.zeros((len(e), 2))
for side in (e[:, 0] > 0, e[:, 0] < 0):
    m = mid(side); r = (e[side].max(0) - e[side].min(0))[0] / 2
    uv[side] = (e[side][:, [0, 2]] - m[[0, 2]]) / r / 2 + .5; uv[side] = np.where((e[side][:, 1] < m[1])[:, None], uv[side], .03)
g = np.hypot(*(np.mgrid[0:256, 0:256] - 127.5)) / 127.5; im = np.broadcast_to(WHITE, (256, 256, 3)).copy()
im[g < .54] = BLUE; im[g < .20] = BLACK; im[90:108, 134:152] = WHITE
part("ogon", e, body["eyes_f"], uv, im)


# ---- the torso as rings: how wide and deep the body is at each height
def ring(z, bones, dz=.012):
    s = (np.abs(torso_z - z) < dz) & np.array([b.startswith(bones) for b in bone]); return B[s]
TB = ("spine", "breast", "pelvis", "upperleg01", "neck01")
hz = np.linspace(Z(668), 1.40, 40)
fr, bk = [], []
for z in hz:
    q = ring(z, TB); q = q[np.abs(q[:, 0]) < .16]; fr.append(q[:, 1].min()); bk.append(q[:, 1].max())
fr, bk = gaussian_filter(np.array(fr), 2), gaussian_filter(np.array(bk), 2)
TH = np.linspace(0, 2 * np.pi, 181)       # 0 = the viewer's right, 90° = the back


def torso(zs, half, off, power=2.35):
    """Rings round the body: half widths from the drawing, depth from the body."""
    f = np.interp(zs, hz, fr) - off; b = np.interp(zs, hz, bk) + off; cy = (f + b) / 2; d = (b - f) / 2
    cs, sn = np.cos(TH), np.sin(TH); r = (np.abs(cs) ** power + np.abs(sn) ** power) ** (-1 / power)
    return np.stack([half[:, None] * r * cs, cy[:, None] + d[:, None] * r * sn, np.repeat(zs[:, None], len(TH), 1)], -1)


def sheet(name, G, vq, paint, size=(2048, 1536), flip=False, base=WHITE):
    R, C = G.shape[:2]; h, w = size[1], size[0]
    vv = np.interp((np.arange(h) + .5) / h, vq, np.arange(R)); uu = (np.arange(w) + .5) / w * (C - 1)
    co = np.stack(np.meshgrid(vv, uu, indexing="ij"))
    P = Paint(np.stack([map_coordinates(G[..., i], co, order=1) for i in range(3)], -1), base); P.th = (uu / (C - 1) * 2 * np.pi)[None].repeat(h, 0)
    P.front = np.sin(P.th) < 0; P.r = np.abs(P.x - X0); paint(P)
    uv = np.stack(np.meshgrid(1 - vq, np.linspace(0, 1, C), indexing="ij")[::-1], -1).reshape(-1, 2)
    part(name, G.reshape(-1, 3), grid(R, C, flip=flip), uv, P.c)


if FIG == "hjalm":
    # waistcoat: half widths read in the drawing, then over the shoulders in to the neck
    yt = np.array([628, 560, 500, 440, 400, 360, 324]); wt = np.array([104, 99, 96, 101, 110, 123, 131]) * K
    low = np.linspace(Z(628), Z(324), 110); half = np.interp(low, Z(yt), gaussian_filter(wt, .4))
    P1 = torso(low, half, .020)
    top = P1[-1]; t = np.linspace(0, 1, 60)[1:, None]
    collar = np.stack([.088 * np.cos(TH), -.016 + .080 * np.sin(TH), np.full(len(TH), 0.)], -1)
    cz = Z(293) - .080 * np.clip(-np.sin(TH), 0, 1) ** 1.5        # the neck line is lower in front
    over = []
    for a in t[:, 0]:
        q = np.empty_like(top); q[:, :2] = collar[:, :2] + (top[:, :2] - collar[:, :2]) * (1 - a ** 1.25)
        q[:, 2] = top[0, 2] + (cz - top[0, 2]) * a ** .85; over.append(q)          # a straight shoulder
    G = np.concatenate([P1, np.array(over)])
    arclen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[:, 45], axis=0), axis=1) + np.linalg.norm(np.diff(G[:, 0], axis=0), axis=1))]); vq = arclen / arclen[-1]
    X, Y, H_ = px(G[..., 0]), py(G[..., 2]), G[..., 1]
    front = np.sin(TH)[None] < .02
    Vin = np.interp(Y, [300, 312, 480], [88, 84, 0])               # the inner edge of the V, half width
    inside = smooth(3, -3, np.abs(X - X0) - Vin) * front * (Y < 482)
    nrm = np.stack([np.cos(TH), np.sin(TH), 0 * TH], -1)[None]
    G = G - nrm * (.013 * inside)[..., None]
    G = G + nrm * (.0035 * noise(G * [1, 1, .6], 26, 3))[..., None] * smooth(1.0, 1.1, G[..., 2])[..., None]
    # the breast pockets stand out a little
    poc = front * smooth(0, 3, np.minimum(np.minimum(np.abs(X - X0) - 33, 93 - np.abs(X - X0)), np.minimum(Y - 527, 618 - Y)))
    G = G - np.array([0, 1, 0]) * (.006 * poc)[..., None]


    # where each arm comes out through the waistcoat: the armhole follows that line
    def out_(p):
        """How far outside the waistcoat a point is, seen from its middle."""
        row = np.interp(p[:, 2], G[:, :, 2].mean(1), np.arange(len(G))); th = np.arctan2(p[:, 1] + .016, p[:, 0]) % (2 * np.pi); i0 = np.clip(row.astype(int), 0, len(G) - 2); f_ = row - i0
        r_ = np.empty(len(p))
        for k in range(len(p)):
            ring_ = G[i0[k]] * (1 - f_[k]) + G[i0[k] + 1] * f_[k]; ta = np.arctan2(ring_[:-1, 1] + .016, ring_[:-1, 0]) % (2 * np.pi); o = np.argsort(ta); r_[k] = np.interp(th[k], ta[o], np.hypot(ring_[:-1, 0], ring_[:-1, 1] + .016)[o], period=2 * np.pi)
        return np.hypot(p[:, 0], p[:, 1] + .016) - r_
    holes = {}
    for d in "LR":
        a, b = J["upperarm01." + d], J["lowerarm01." + d]
        fa = F[np.array([n.startswith(("upperarm", "shoulder01")) and n.endswith("." + d) for n in fb])]; ed = np.unique(np.sort(np.concatenate([fa[:, [i, (i + 1) % fa.shape[1]]] for i in range(fa.shape[1])]), 1), axis=0)
        ids = np.unique(ed); val = np.full(len(SK), 0.); val[ids] = out_(SK[ids]); e0, e1 = val[ed[:, 0]], val[ed[:, 1]]; x_ = (e0 * e1) < 0; f_ = (e0 / (e0 - e1 + 1e-12))[x_][:, None]
        cut = SK[ed[x_, 0]] * (1 - f_) + SK[ed[x_, 1]] * f_; cut = cut[np.abs(cut[:, 0]) > .15]          # not the arm's hidden end inside
        print("armhole", d, len(cut), cut.min(0).round(3), cut.max(0).round(3), "joint", a.round(3))
        m = np.median(cut, 0); an = np.arctan2(cut[:, 2] - m[2], cut[:, 1] - m[1]); g_ = np.linspace(-np.pi, np.pi, 240, endpoint=False)
        wt = np.exp(-.5 * ((g_[:, None] - an + np.pi) % (2 * np.pi) - np.pi) ** 2 / .16 ** 2); holes[d] = wt @ cut / wt.sum(1)[:, None]

    def vest(P):
        f, x, y, r = P.front, P.x, P.y, P.r
        a = np.interp(y, [300, 312, 480, 640], [88, 84, 6, 5]); b = np.interp(y, [300, 312, 400, 480, 640], [70, 66 + 0, 40, 6, 5])
        inn = np.interp(y, [300, 312, 480, 640], [88, 84, 0, 0]); blu = np.interp(y, [300, 312, 480, 640], [110, 104, 24, 11])
        blk = np.interp(y, [300, 312, 480, 640], [131, 126, 46, 25])
        P.fill(f & (r < blu) & (r >= inn) | f & (y > 478) & (r < 11), BLUE)
        dark = f & (r >= blu) & (r < blk); P.fill(dark, (44, 44, 47)); P.hatch(dark, 28, 4.5, .72)
        rn = np.hypot(P.P[..., 0], P.P[..., 1] + .016); P.fill(~f & (P.P[..., 2] > 1.44) & (rn < .124), BLUE); P.fill(~f & (P.P[..., 2] > 1.44) & (np.abs(rn - .125) < .0035), BLACK)   # GUESS: the blue goes round the neck
        for s in (-1, 1):
            q = lambda *p: [(X0 + s * u, v) for u, v in p]
            P.line(q((85, 300), (84, 312), (1, 479)), 4, f); P.line(q((108, 300), (104, 312), (24, 480), (11, 640)), 4, f)
            P.line(q((131, 300), (126, 312), (46, 480), (25, 640)), 3, f)
            P.line(q((33, 527), (93, 525)), 4, f); P.line(q((33, 527), (33, 618)), 4, f); P.line(q((92, 440), (93, 620)), 3, f)
            P.line(q((52, 436), (98, 432)), 3, f)
            P.line(q((60, 420), (62, 625)), 3, ~f)                             # GUESS: two seams down the back
        P.line([(X0, 352), (X0, 474)], 4, f); P.line([(X0 - 60, 345), (X0 - 30, 358), (X0, 362), (X0 + 30, 358), (X0 + 60, 345)], 3, f)
        P.line([(X0 - 118, 372), (X0 - 60, 380), (X0, 382), (X0 + 60, 380), (X0 + 118, 372)], 4, ~f)   # GUESS: a yoke
        # the armhole's edge, round the arm where it comes out
        for s, d in ((1, "L"), (-1, "R")):
            loop = holes[d]; on = (P.P[..., 0] * s > .08) & (P.P[..., 2] > 1.15); q = np.full(on.shape, 1.); q[on] = cKDTree(loop).query(P.P[on])[0]
            m = loop.mean(0); an = np.arctan2(P.P[..., 2] - m[2], P.P[..., 1] - m[1]); la = np.arctan2(loop[:, 2] - m[2], loop[:, 1] - m[1]); o = np.argsort(la)
            inside = on & (np.hypot(P.P[..., 1] - m[1], P.P[..., 2] - m[2]) < np.interp(an, la[o], np.hypot(loop[:, 1] - m[1], loop[:, 2] - m[2])[o], period=2 * np.pi))
            band = inside | on & (q < .021); P.fill(band, GREY); P.hatch(band, 70, 5, .45); P.c[on & ((q < .003) | ~inside & (np.abs(q - .021) < .003))] = BLACK
        hem = y > 619; P.fill(hem, BLACK)


    sheet("vast", G, vq, vest)

    # belt: blue over white
    bz = np.array([Z(y) for y in (670, 668, 664, 646, 645, 640, 624, 620, 618)]); bo = np.array([.012, .024, .028, .028, .026, .031, .031, .027, .012])
    BG = np.stack([torso(np.array([z]), np.array([106 * K + o - .02]), o)[0] for z, o in zip(bz, bo)])
    def belt(P):
        P.fill(P.y < 645.5, BLUE)
        for y in (645.5, 667, 621): P.fill(np.abs(P.y - y) < 1.6, BLACK)
    sheet("balte", BG, np.linspace(0, 1, len(bz)), belt, (2048, 256))

    # ---- trousers: one tube a leg, meeting in the seam in the middle
    yy = np.concatenate([np.linspace(655, 985, 130), [990, 995, 999, 1000, 998]])
    outer = np.interp(yy, [655, 690, 720, 800, 880, 950, 985, 1000], [104, 116, 126, 146, 152, 157, 159, 154]) * K
    inner = np.interp(yy, [655, 735, 800, 860, 900, 985, 1000], [0, 1, 13, 30, 43, 48, 52]) * K
    zz = Z(yy); fp = np.interp(yy, [655, 720, 800, 900, 1000], [-.155, -.165, -.150, -.128, -.120]); bp = np.interp(yy, [655, 700, 740, 800, 900, 1000], [.110, .128, .135, .120, .110, .112])
    fp = np.minimum(fp, np.interp(zz, hz, fr) - .012) if False else fp
    for s, name in ((1, "byxben-v"), (-1, "byxben-h")):
        m = smooth(690, 800, yy)[:, None]; cs, sn = np.cos(TH), np.sin(TH); r = (np.abs(cs) ** 2.3 + np.abs(sn) ** 2.3) ** (-1 / 2.3)
        pel = np.maximum(outer[:, None] * r * cs, -.004); mid_, hw = (outer + inner) / 2, (outer - inner) / 2
        leg = mid_[:, None] + hw[:, None] * r * cs; x = pel * (1 - m) + leg * m; y = ((fp + bp) / 2)[:, None] + ((bp - fp) / 2)[:, None] * r * sn
        L = np.stack([x, y, np.repeat(zz[:, None], len(TH), 1)], -1)
        n = np.stack([cs, sn, 0 * cs], -1)[None]; free = (smooth(668, 740, yy) * (1 - .7 * smooth(970, 998, yy)))[:, None, None]
        L = L + n * free * (.010 * noise(L * [1, 1, .8], 17, 11 + s) + .006 * noise(L * [1.6, 1.6, .5], 40, 21 + s))[..., None]
        side = np.interp(yy, [655, 750, 990], [62, 86, 108]) * K                    # the seam in front of the pocket
        q = py(L[..., 2]); pocket = smooth(0, 3, np.minimum(np.minimum(q - 716, 797 - q), np.minimum((L[..., 0] - side[:, None]) / K - 3, np.minimum(L[..., 1] + .105, .095 - L[..., 1]) / K)))
        L = L + n * (.013 * pocket)[..., None]
        L[-2:, :, :2] = L[-3, :, :2] * .97 + np.array([mid_[-1], -.004]) * .03; L[-1, :, :2] = np.array([mid_[-1], 0]) + (L[-3, :, :2] - np.array([mid_[-1], 0])) * .3
        if s < 0: L = L * [-1, 1, 1]
        def trousers(P, s=s):
            r, y = P.x * s - X0 * s, P.y; sd = np.interp(y, [655, 750, 990], [62, 86, 108]); every = np.ones_like(P.front)
            for o in (0, 11): P.c[(np.abs(r - sd - o) < 1.9 + .6 * np.sin(y * .2)) & (y > 660)] = BLACK
            out = (r > sd + 9) & (P.P[..., 1] > -.108) & (P.P[..., 1] < .098); P.c[(np.abs(P.P[..., 1] - .096) < .003) & (y > 716) & (y < 799)] = BLACK
            for q, w in ((716, 3.4), (735, 2.4), (799, 4.2)): P.c[(np.abs(y - q - (r - 110) * -.10) < w / 2 + .5 * np.sin(r * .4)) & out] = BLACK
            P.fill(y > 984, BLACK); b = ~P.front
            P.line([(X0 + s * 28, 712), (X0 + s * 78, 708), (X0 + s * 80, 770), (X0 + s * 54, 782), (X0 + s * 30, 772), (X0 + s * 28, 712)], 4, b)  # GUESS: back pockets
            for a_, b_, c_ in ((52, 905, 30), (80, 935, 26)): P.line([(X0 + s * (a_ + 24), b_), (X0 + s * (a_ + 30), b_ + c_), (X0 + s * (a_ + 28), b_ + c_ * 2)], 2.2, P.front)
        sheet(name, L, np.linspace(0, 1, len(yy)), trousers, (2048, 1536), flip=s > 0)


if FIG == "kilt":
    # tunic: 19.png shows him from his right and a little in front; 1 pixel there is about 1.22 mm
    low = np.linspace(.925, 1.475, 100); chest = torso(low, np.interp(low, [.925, 1.0, 1.12, 1.25, 1.36, 1.43, 1.475], [.174, .177, .194, .212, .220, .217, .206]), .020)
    hump = CubicSpline([.925, 1.05, 1.18, 1.30, 1.40, 1.475], [0, .010, .034, .050, .046, .030])(low); chest[..., 1] += np.where(np.sin(TH) > 0, hump[:, None] * np.sin(TH), .28 * hump[:, None] * np.sin(TH))      # the round back of the drawing, and a deeper chest
    top = chest[-1]; ring_ = np.stack([.090 * np.cos(TH), -.016 + .084 * np.sin(TH)], -1); cz = 1.542 - .072 * np.clip(-np.sin(TH), 0, 1) ** 1.5; over = []
    for a in np.linspace(0, 1, 50)[1:]:
        q = np.empty_like(top); q[:, :2] = ring_ + (top[:, :2] - ring_) * (1 - a ** 1.35); q[:, 2] = top[0, 2] + (cz - top[0, 2]) * a ** .8; over.append(q)
    G = np.concatenate([chest, np.array(over)]); G = G + np.stack([np.cos(TH), np.sin(TH), 0 * TH], -1)[None] * (.005 * noise(G * [1, 1, .6], 24, 5) * smooth(1.45, 1.35, G[..., 2]))[..., None]
    vq = np.concatenate([np.linspace(0, .7, 100), np.linspace(.7, 1, 50)[1:]])
    def tunic(P):
        rn = np.hypot(P.P[..., 0], P.P[..., 1] + .016); up_ = P.P[..., 2] > 1.44; P.fill(up_ & (rn < .118), BLUE); P.c[up_ & (np.abs(rn - .119) < .004)] = BLACK; P.fill(up_ & (rn < .0915), BLACK)
    sheet("tunika", G, vq, tunic, (2048, 1024))
    # short sleeves, a tube round each upper arm
    for d in "LR":
        a, b = J["upperarm01." + d], J["lowerarm01." + d]; ax = b - a; L_ = np.linalg.norm(ax); ax = ax / L_; e1 = np.cross(ax, [0, 0, 1.]); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1); c1 = np.linspace(0, 2 * np.pi, 91)
        own_ = SK[np.array([n.startswith(("upperarm", "shoulder01")) and n.endswith("." + d) for n in bone])] - a; al2 = own_ @ ax; rows = []; cs_ = []
        for t_ in np.linspace(-.22, .47, 60) * L_:
            q = own_[np.abs(al2 - np.clip(t_, .02, .5 * L_)) < .02]; cen = np.array([(np.percentile(q @ e, 2) + np.percentile(q @ e, 98)) / 2 for e in (e1, e2)]); rr_ = np.array([(np.percentile(q @ e, 98) - np.percentile(q @ e, 2)) / 2 for e in (e1, e2)]) + .017 + .012 * np.clip(t_ / L_, 0, 1)
            cs_.append(np.concatenate([cen, rr_]))
        cs_ = gaussian_filter(np.array(cs_), (5, 0), mode="nearest")
        for t_, (c0_, c1_, r0_, r1_) in zip(np.linspace(-.22, .47, 60) * L_, cs_):
            cen, rr_ = (c0_, c1_), (r0_, r1_); k_ = np.sqrt(np.clip(1 - np.clip(-t_ / (.22 * L_), 0, 1) ** 2, 0, 1)) + .02
            rows.append(a + ax * t_ + (cen[0] + rr_[0] * k_ * np.cos(c1))[:, None] * e1 + (cen[1] + rr_[1] * k_ * np.sin(c1))[:, None] * e2)
        G6 = np.array(rows); G6[:, -1] = G6[:, 0]
        def sleeve(P):
            t_ = np.linspace(0, 1, P.c.shape[0])[:, None] * np.ones(P.c.shape[1]); P.fill(t_ > .83, BLUE); P.fill((np.abs(t_ - .83) < .014) | (t_ > .975), BLACK)
        sheet("arm-" + d, G6, np.linspace(0, 1, 60), sleeve, (1024, 512))
    # the skirt of the tunic, in pleats, with a blue band above the hem
    zs_ = np.linspace(.955, .455, 110); t_ = np.linspace(0, 1, 110); wx = np.interp(t_, [0, .1, .5, 1], [.170, .182, .232, .272]); yf = np.interp(t_, [0, .5, 1], [-.150, -.190, -.225]); yb = np.interp(t_, [0, .15, .5, 1], [.105, .135, .165, .195])
    tw = TH + .10 * np.sin(3 * TH + 1); pl = np.cos(15 * tw); G7 = np.stack([wx[:, None] * np.cos(TH), ((yf + yb) / 2)[:, None] + ((yb - yf) / 2)[:, None] * np.sin(TH), np.repeat(zs_[:, None], len(TH), 1)], -1)
    G7 = G7 + np.stack([np.cos(TH), np.sin(TH), 0 * TH], -1)[None] * ((.001 + .011 * t_[:, None]) * pl)[..., None]; G7[..., 2] += (.006 * t_[:, None] * pl)
    def skirt(P):
        th = P.th; z = P.P[..., 2]; f = np.cos(15 * (th + .10 * np.sin(3 * th + 1))); s_ = np.sin(15 * (th + .10 * np.sin(3 * th + 1))); no_ = np.floor((15 * (th + .10 * np.sin(3 * th + 1)) / np.pi + 1) / 2) % 15
        lo_ = .50 + .28 * ((no_ * 7) % 5) / 5; hi_ = .93 - .05 * ((no_ * 3) % 4) / 4
        P.fill((f < -.5) & (np.abs(s_) < .11 + .05 * np.sin(z * 60 + no_)) & (z < hi_) & (z > np.where(no_ % 3 == 0, .44, lo_)), BLACK)
        b_ = z - .006 * f * (.955 - z) * 2; P.fill((b_ < .570) & (b_ > .518), BLUE); P.fill((np.abs(b_ - .570) < .0032) | (np.abs(b_ - .518) < .0032), BLACK); P.fill(np.linspace(0, 1, P.c.shape[0])[:, None] * np.ones(P.c.shape[1]) > .992, BLACK)
    sheet("kjol", G7, np.linspace(0, 1, 110), skirt, (4096, 1024), flip=True)
    # a twisted belt, its end hanging in front
    c1 = np.linspace(0, 2 * np.pi, 19); cen = torso(np.array([.945]), np.array([.180]), .026)[0]; out_ = np.stack([np.cos(TH), np.sin(TH), 0 * TH], -1)
    G8 = np.stack([cen + out_ * (.012 * np.cos(q)) + np.array([0, 0, 1]) * (.024 * np.sin(q)) for q in c1])
    def rope(P):
        q = np.linspace(0, 1, P.c.shape[0])[:, None] * np.ones(P.c.shape[1]); w_ = (P.th * 34 / (2 * np.pi) * 1.0 + q * 2) % 1; P.fill(q >= 0, GREY * .55); P.fill(w_ < .30, BLACK)
    sheet("balte", G8, np.linspace(0, 1, 19), rope, (4096, 256), flip=True)
    tt = np.linspace(0, 1, 30); path = np.stack([-.060 - .030 * tt, np.interp(.945 - .15 * tt, zs_[::-1], yf[::-1]) * np.sqrt(1 - .12) - .022 + 0 * tt, .950 - .150 * tt], 1); G9 = np.stack([path + np.array([.017 * np.cos(q), .009 * np.sin(q), 0]) for q in c1], 1)
    def end_(P):
        q = np.linspace(0, 1, P.c.shape[0])[:, None] * np.ones(P.c.shape[1]); P.fill(q >= 0, GREY * .55); P.fill((q * 13 + P.P[..., 0] * 22) % 1 < .35, BLACK)
    sheet("balte-ande", G9, tt, end_, (128, 512))
    # the sledgehammer
    p0, s0, gl, gr = body["shaft"]; gl = body["shaft"][2]; gr = body["shaft"][3]; e1 = np.cross(s0, [1., 0, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(s0, e1); c1 = np.linspace(0, 2 * np.pi, 33)
    bot, end3 = gl - s0 * .085, gr + s0 * .205; ts = np.linspace(0, 1, 60); G10 = np.stack([bot + (end3 - bot) * t0 + r0_ * (np.cos(c1)[:, None] * e1 + np.sin(c1)[:, None] * e2) for t0, r0_ in zip(ts, np.interp(ts, [0, .015, .05, .9, 1], [.004, .019, .0165, .0185, .0185]))])
    def shaft_(P):
        q = np.linspace(0, 1, P.c.shape[0])[:, None] * np.ones(P.c.shape[1]); u = np.linspace(0, 1, P.c.shape[1])[None] * np.ones((P.c.shape[0], 1)); P.fill(q >= 0, GREY * 1.15)
        P.fill(np.abs(np.sin(u * 19 + 1.2 * np.sin(q * 9 + u * 6))) < .10 + .06 * np.sin(q * 31), BLACK)
    sheet("skaft", G10, ts, shaft_, (512, 1024))
    hd = np.cross(e2 if abs(e2[0]) > abs(e1[0]) else e1, s0); hd = hd / np.linalg.norm(hd); hd = hd if hd[1] < 0 else -hd; o1 = np.cross(hd, s0); hc_ = gr + s0 * .175; hh = np.linspace(-1, 1, 41)
    rh = np.interp(np.abs(hh), [0, .90, .96, .985, 1], [.050, .050, .047, .040, 0]); c2 = np.linspace(0, 2 * np.pi, 73); sq = (np.abs(np.cos(c2)) ** 3.2 + np.abs(np.sin(c2)) ** 3.2) ** (-1 / 3.2)
    G11 = np.stack([hc_ + hd * (.108 * np.sign(x_) * min(abs(x_) * 1.02, 1)) + (r1_ * sq)[:, None] * (np.cos(c2)[:, None] * o1 + np.sin(c2)[:, None] * s0) for x_, r1_ in zip(hh, rh)])
    def head_(P):
        q = np.linspace(-1, 1, P.c.shape[0])[:, None] * np.ones(P.c.shape[1]); P.fill(np.abs(q) < 2, GREY); P.hatch(np.abs(q) < .8, 65, 7, .25); P.fill(np.abs(np.abs(q) - .86) < .012, BLACK)
    sheet("slagga", G11, np.linspace(0, 1, 41), head_, (1024, 1024))

# ---- shoes: a shaft round the ankle and a foot, with straps
for s, d in ((1, "L"), (-1, "R")):
    a = J["foot." + d]; ang = np.radians(14) * s; fwd = np.array([np.sin(ang), -np.cos(ang), 0]); sd = np.array([np.cos(ang), np.sin(ang), 0])
    tt = 1 - np.cos(np.linspace(0, np.pi, 60)); tt = tt / 2; e_ = np.clip(1 - (2 * tt - 1) ** 8, 0, 1) ** .5; wd = e_ * np.interp(tt, [0, .15, .4, .68, .88, 1], [.030, .037, .038, .050, .047, .036]); hg = .022 + e_ * (np.interp(tt, [0, .16, .36, .55, .8, 1], [.085, .105, .105, .080, .058, .048]) - .022)
    ph = np.linspace(0, 2 * np.pi, 49); rows = []
    for u, w_, h_, e0 in zip(tt, wd, hg, e_):
        X_ = np.sign(np.cos(ph)) * np.abs(np.cos(ph)) ** .75 * w_; Zz = np.where(np.sin(ph) > 0, .022 + np.abs(np.sin(ph)) ** .8 * (h_ - .022), .022 * (1 - np.abs(np.sin(ph)) ** .35 * e0))
        rows.append(np.array([a[0], a[1], 0]) + fwd * (u * .285 - .075) + sd * X_[:, None] + np.array([0, 0, 1]) * Zz[:, None])
    G2 = np.array(rows)
    def shoe(P):
        q = (P.P - np.array([a[0], a[1], 0])) @ fwd; z = P.P[..., 2]; P.fill(z < .010, BLACK)
        for o, w_ in ((.052, .0035), (.082, .0035), (.150, .003)): P.fill(np.abs(q - o) < w_, BLACK)
        P.hatch((q > .052) & (q < .082), 15, 5, .4)
    sheet("sko-" + d, G2, np.linspace(0, 1, 60), shoe, (512, 512), flip=False)
    zs = np.array([.075, .10, .13, .16, .180, .186, .184, .17]); rr = np.array([.052, .049, .050, .054, .058, .058, .051, .046]); c1 = np.linspace(0, 2 * np.pi, 49)
    sh = np.stack([np.stack([a[0] + (1 - z_ / .19) * 0 + r_ * np.cos(c1), a[1] + .004 + r_ * 1.12 * np.sin(c1), np.full(49, z_)], -1) for z_, r_ in zip(zs, rr)])
    def shaft(P):
        P.fill(np.abs(P.P[..., 2] - .150) < .002, BLACK); P.fill(np.abs(P.P[..., 2] - .118) < .002, BLACK); P.fill(P.P[..., 2] > .180, BLACK)
    sheet("skaft-" + d, sh, np.linspace(0, 1, 8), shaft, (512, 256))

# ---- wristbands
for d in "LR":
    w0, e0 = J["wrist." + d], J["lowerarm01." + d]; ax = (e0 - w0) / np.linalg.norm(e0 - w0); a1 = np.cross(ax, [0, 0, 1]); a1 /= np.linalg.norm(a1); a2 = np.cross(ax, a1); c1 = np.linspace(0, 2 * np.pi, 49)
    sel = np.array([b.startswith("lowerarm02." + d) or b == "wrist." + d for b in bone]); al = (B[sel] - w0) @ ax; core = B[sel][(al > .005) & (al < .05)]; cen = core.mean(0) - ax * ((core.mean(0) - w0) @ ax)
    R0 = np.percentile(np.linalg.norm((core - cen) - ((core - cen) @ ax)[:, None] * ax, axis=1), 97)
    G3 = np.stack([cen + ax * o + (R0 + q) * (np.cos(c1)[:, None] * a1 + np.sin(c1)[:, None] * a2) for o, q in ((.004, -.006), (.004, .005), (.008, .007), (.042, .008), (.046, .005), (.046, -.006))])
    part("armband-" + d, G3.reshape(-1, 3), grid(6, 49, flip=True), color=GREY * .62)

if FIG == "hjalm":
    # ---- helmet: a pointed bowl, white and blue under a gold band with rivets
    hc = np.array([0, -.052, 0]); rx, ry = 62.5 * K, 62.5 * K * 1.27
    prof = [(.93, 178), (1.0, 177), (1.015, 175), (1.015, 137), (1.0, 135), (.98, 122), (.92, 108), (.80, 94), (.62, 80), (.43, 68), (.27, 57), (.14, 47), (.05, 40), (.0, 37)]
    pr = np.array(prof, float); tt = np.linspace(0, len(pr) - 1, 120); rr = np.interp(tt, range(len(pr)), pr[:, 0]); yy = np.interp(tt, range(len(pr)), pr[:, 1]); rr[25:] = gaussian_filter(rr, 2)[25:]; rr[-1] = 0
    G4 = np.stack([np.stack([rx * r_ * np.cos(TH), hc[1] + ry * r_ * np.sin(TH), np.full(len(TH), Z(y_))], -1) for r_, y_ in zip(rr, yy)])
    def helm(P):
        y = P.y; P.fill(y < 136, GREY); P.fill((y >= 136) & (y < 155), GOLD); P.fill((y >= 158) & (y < 165), BLUE); P.fill((y >= 168) & (y < 175), BLUE)
        for q in (136, 155.5, 166.5, 176): P.fill(np.abs(y - q) < 1.5, BLACK)
        for q in (0, 90, 180, 270): P.fill((np.abs((np.degrees(P.th) - q + 180) % 360 - 180) < 1.0 + .012 * (y - 40)) & (y < 136) & False, BLACK)
    sheet("hjalm", G4, np.linspace(0, 1, 120), helm, (2048, 1024))
    u_, v_ = np.meshgrid(np.linspace(0, 2 * np.pi, 13), np.linspace(0, np.pi, 8)); ball = np.stack([np.cos(u_) * np.sin(v_), np.sin(u_) * np.sin(v_), np.cos(v_)], -1).reshape(-1, 3); bf = grid(8, 13, flip=True)
    rv, rf = [], []
    for i, a in enumerate(np.linspace(0, 2 * np.pi, 20, endpoint=False) + np.pi / 20):
        rv.append(ball * .0052 + [rx * 1.02 * np.cos(a), hc[1] + ry * 1.02 * np.sin(a), Z(146)]); rf.append(bf + i * len(ball))
    part("nitar", np.concatenate(rv), np.concatenate(rf), color=BLACK)
    for s, n in ((1, "horn-v"), (-1, "horn-h")):
        cp = np.array([[16, 86, -.050], [50, 87, -.056], [70, 78, -.058], [81, 62, -.058], [79, 40, -.056]]); ts = np.linspace(0, 1, 40); k = np.linspace(0, 1, 5)
        from scipy.interpolate import CubicSpline
        C_ = CubicSpline(k, cp)(ts); pts = np.stack([s * C_[:, 0] * K, hc[1] + C_[:, 2], Z(C_[:, 1])], -1); rad = np.interp(ts, [0, .06, .3, .7, 1], [17, 16, 13.5, 7.5, .5]) * K
        tg = np.gradient(pts, axis=0); tg /= np.linalg.norm(tg, axis=1)[:, None]; a1 = np.cross(tg, [0, 1, 0]); a1 /= np.linalg.norm(a1, axis=1)[:, None]; a2 = np.cross(tg, a1); c1 = np.linspace(0, 2 * np.pi, 33)
        G5 = pts[:, None] + rad[:, None, None] * (np.cos(c1)[None, :, None] * a1[:, None] + np.sin(c1)[None, :, None] * a2[:, None])
        def horn(P, C_=C_): 
            t_ = np.linspace(0, 1, P.c.shape[0])[:, None]
            P.hatch(np.broadcast_to(np.linspace(0, 1, P.c.shape[1]), P.x.shape) * 0 + (P.y - np.interp(t_, ts, C_[:, 1])) > 5 - 4 * t_, 80, 4, .8)
            for q in (.30, .38): P.c[np.abs(np.broadcast_to(t_, P.x.shape) - q) < .006] = BLACK
        sheet(n, G5, np.linspace(0, 1, 40), horn, (256, 512), flip=False)

# ---- beard: locks from cheeks, jaw and lip, gathered to a point
tri = B[sf]; ce = tri.mean(1); nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); ar = np.linalg.norm(nn, axis=1); nn /= ar[:, None] + 1e-12
mz, my = mouth[2], mouth[1]
ell = np.hypot(ce[:, 0] / .040, (ce[:, 2] - mz + .002) / .030)
chinz = B[(np.abs(B[:, 0]) < .02) & (B[:, 1] < my + .03) & (B[:, 2] < mz - .02) & (B[:, 2] > 1.45)][:, 2].min()
edge = np.interp(np.abs(ce[:, 0]), [0, .03, .06, .085, .10], [mz + .022, mz + .030, mz + .040, mz + .075, mz + .10])
okf = (ce[:, 2] < edge) & (ce[:, 2] > mz - .075) & (ce[:, 1] < .0) & (ce[:, 1] > -.3) & (np.abs(ce[:, 0]) < .115) & (ell > 1) & (nn[:, 1] < .45) & ~np.array([b.startswith(("upperarm", "shoulder", "clav")) for b in bone[sf[:, 0]]]) & (ce[:, 1] > my - .06)
okf &= ~((np.abs(ce[:, 0]) < .03) & (ce[:, 1] > my + .012) & (np.abs(ce[:, 2] - mz) < .03))
if FIG == "kilt": okf &= (ce[:, 1] < my + .068) & (ce[:, 2] < mz + .034)      # his beard leaves the ear free here
ix = np.flatnonzero(okf); N = 520; pick = rng.choice(ix, N, p=ar[ix] / ar[ix].sum()); r1, r2 = rng.random((2, N)); q = r1 + r2 > 1; r1[q], r2[q] = 1 - r1[q], 1 - r2[q]
root = tri[pick, 0] + r1[:, None] * (tri[pick, 1] - tri[pick, 0]) + r2[:, None] * (tri[pick, 2] - tri[pick, 0]); nr = nn[pick]
# moustache and chin have roots of their own, close round the mouth
def face_at(x, z):
    d = np.hypot(B[:, 0] - x, B[:, 2] - z) + (B[:, 1] > my + .06) * 9; return B[np.argsort(d)[:4], 1].min()
own = [(s * x, mz + .021 + .010 * rng.random() - .12 * x) for s in (-1, 1) for x in np.linspace(.002, .046, 34)] + [(rng.uniform(-.045, .045), mz - .027 - .024 * rng.random()) for _ in range(90)]
root = np.concatenate([root, [[x, face_at(x, z_) + .001, z_] for x, z_ in own]]); nr = np.concatenate([nr, np.tile([0, -1., 0], (len(own), 1))])
BV, BF, BU = [], [], []; long = FIG == "kilt"; tip = np.array([0, my - (.030 if long else .012), 1.352 if long else Z(352)]); M, Q = 12, 6; ang = np.linspace(0, 2 * np.pi, Q + 1)[:-1]
for i, (p, n) in enumerate(zip(root, nr)):
    lip = p[2] > mz + .004 and abs(p[0]) < .056                    # the moustache goes out to the sides and down
    side = abs(p[0]) / .1
    if lip:
        sx = np.sign(p[0] + 1e-6); end = np.array([sx * (abs(p[0]) * .30 + .058 + .012 * rng.random()), my + .012 + .2 * abs(p[0]), mz - .030 - .3 * abs(p[0]) - .022 * rng.random()]); rad = .0056; mid2 = np.array([sx * (.050 + .3 * abs(p[0])), my - .012, mz + .026 + .006 * rng.random()])
    else:
        end = p * (.52 if long else .30) + tip * (.48 if long else .70) + rng.normal(size=3) * [.011, .007, .012]; end[2] = (tip[2] if long else max(end[2], tip[2])) + (.13 if long else .062) * side ** 1.4 * (1 + .3 * rng.random()) + .02 * rng.random()
        end[2] = min(end[2], p[2] - .03); rad = .0078 if long else .0066; mid2 = (p + end) / 2 + n * [.022, .022, .004] + np.array([0, -.014, 0])
    tt = np.linspace(0, 1, M)[:, None]; c_ = (1 - tt) ** 2 * p + 2 * tt * (1 - tt) * mid2 + tt ** 2 * end
    wv = rng.normal(size=3) * .0022; c_ = c_ + np.sin(tt * rng.uniform(5, 9) + rng.uniform(0, 6)) * wv * tt
    tg = np.gradient(c_, axis=0); tg /= np.linalg.norm(tg, axis=1)[:, None] + 1e-9; a1 = np.cross(tg, [.13, 1, .2]); a1 /= np.linalg.norm(a1, axis=1)[:, None] + 1e-9; a2 = np.cross(tg, a1)
    R_ = rad * rng.uniform(.75, 1.25) * np.interp(tt[:, 0], [0, .2, .6, 1], [.75, 1, .85, .06])
    BV.append((c_[:, None] + R_[:, None, None] * (np.cos(ang)[None, :, None] * a1[:, None] * 1.35 + np.sin(ang)[None, :, None] * a2[:, None] * .8)).reshape(-1, 3)); BU.append(np.tile([rng.random(), 0], (M * Q, 1)) + np.stack([np.zeros(M * Q), np.repeat(tt[:, 0], Q)], 1))
    a, b = np.meshgrid(np.arange(M - 1), np.arange(Q), indexing="ij"); a, b = a.ravel(), b.ravel(); b2 = (b + 1) % Q; o = i * M * Q
    BF.append(np.concatenate([np.stack([a * Q + b, a * Q + b2, (a + 1) * Q + b2], 1), np.stack([a * Q + b, (a + 1) * Q + b2, (a + 1) * Q + b], 1)]) + o)
part("skagg", np.concatenate(BV), np.concatenate(BF), np.concatenate(BU))

np.savez(OUT / f"delar-{FIG}.npz", **{f"{n}|{k}": v for n, p in parts.items() for k, v in p.items()})
print(len(parts), "parts", sum(len(p["f"]) for p in parts.values()), "triangles; mouth", mouth.round(3), "chin", round(chinz, 3))
