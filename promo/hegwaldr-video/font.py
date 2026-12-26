"""The baptismal font of the film, after Tommy's drawing of the one in Stånga church: the block it is cut
from, its smooth form and its figures, as one net of points for font.js.

    .venv/bin/python promo/hegwaldr-video/font.py            # out/hegwaldr/funt.bin, funt.json, funt-relief.png

Every figure is modelled here, as heights over the surface. Photographs were looked at, none is used.
Metres. The net runs round the font (a) and along its outline (s), from the bottom of the basin to the floor.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates

OUT = Path(__file__).resolve().parents[1] / "out" / "hegwaldr"
PX = 2000                                                # points a metre while modelling
NA, SEED = 1536, np.random.default_rng(4)
TAU = 2 * np.pi


class Field:
    """Heights on a strip that closes on itself in x."""
    def __init__(self, w, h): self.w, self.h = w, h; self.nx, self.ny = round(w * PX), round(h * PX); self.z = np.zeros((self.ny, self.nx)); self.tone = np.zeros((self.ny, self.nx))

    def box(self, x0, y0, x1, y1):
        i0, i1 = int(np.floor(x0 * PX)), int(np.ceil(x1 * PX)); j0, j1 = max(0, int(y0 * PX)), min(self.ny, int(np.ceil(y1 * PX)))
        i = np.arange(i0, i1); j = np.arange(j0, max(j0, j1)); X, Y = np.meshgrid(i / PX, j / PX); return np.ix_(j, i % self.nx), X, Y

    def add(self, ix, z, k=.0022, tone=0):               # a soft union
        a = self.z[ix]; d = np.clip(.5 + .5 * (z - a) / k, 0, 1); self.z[ix] = np.where(z > 0, a + (z - a) * d + k * d * (1 - d), a)
        if tone: self.tone[ix] = np.where((z > a) & (z > 0), tone, self.tone[ix])

    def blob(self, x, y, rx, ry, h, rot=0, base=0, tone=0):
        m = max(rx, ry); ix, X, Y = self.box(x - m, y - m, x + m, y + m); c, s = np.cos(rot), np.sin(rot); u, v = ((X - x) * c + (Y - y) * s) / rx, (-(X - x) * s + (Y - y) * c) / ry
        q = 1 - u * u - v * v; self.add(ix, np.where(q > 0, base + h * np.sqrt(np.maximum(q, 0)), 0), tone=tone)

    def limb(self, pts, r, h, base=0, tone=0):           # r and h: a number, or first and last
        r, h = np.broadcast_to(r, 2), np.broadcast_to(h, 2); n = len(pts) - 1
        for i in range(n):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]; m = r.max(); ix, X, Y = self.box(min(x0, x1) - m, min(y0, y1) - m, max(x0, x1) + m, max(y0, y1) + m)
            dx, dy = x1 - x0, y1 - y0; t = np.clip(((X - x0) * dx + (Y - y0) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1); u = (i + t) / n; R = r[0] + (r[1] - r[0]) * u; H = h[0] + (h[1] - h[0]) * u
            q = 1 - ((X - x0 - t * dx) ** 2 + (Y - y0 - t * dy) ** 2) / R ** 2; self.add(ix, np.where(q > 0, base + H * np.sqrt(np.maximum(q, 0)), 0), tone=tone)

    def cloth(self, pts, h, soft=.014, base=0, tone=0):  # a filled outline with a rounded edge
        p = np.array(pts); ix, X, Y = self.box(*(p.min(0) - .004), *(p.max(0) + .004)); inside = np.zeros(X.shape, bool); q = np.roll(p, -1, 0)
        for (x0, y0), (x1, y1) in zip(p, q): inside ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0 + 1e-12) + x0)
        d = np.minimum(distance_transform_edt(inside) / PX / soft, 1); self.add(ix, np.where(inside, base + h * np.sqrt(1 - (1 - d) ** 2), 0), tone=tone)

    def cut(self, pts, w=.0016, depth=.0024):            # a groove
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            m = 3 * w; ix, X, Y = self.box(min(x0, x1) - m, min(y0, y1) - m, max(x0, x1) + m, max(y0, y1) + m); dx, dy = x1 - x0, y1 - y0; t = np.clip(((X - x0) * dx + (Y - y0) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            g = depth * np.exp(-(((X - x0 - t * dx) ** 2 + (Y - y0 - t * dy) ** 2) / w ** 2)); cutz = self.g[ix]; self.g[ix] = np.maximum(cutz, g)

    def start_cuts(self): self.g = np.zeros_like(self.z)
    def end_cuts(self): self.z = np.maximum(self.z - self.g, 0)


def curve(a, b, bend, n=9):
    a, b = np.array(a), np.array(b); t = np.linspace(0, 1, n)[:, None]; k = np.array([-(b - a)[1], (b - a)[0]]); return a + (b - a) * t + k * bend * 4 * t * (1 - t)


def head(f, x, y, r=.026, turn=0., tilt=0., crown=False, halo=False, beard=False, veil=False, base=.016):
    """A big Romanesque head: almond eyes, straight nose, hair in strands. turn -1 to 1: where it looks."""
    c, s = np.cos(tilt), np.sin(tilt); at = lambda u, v: (x + (u * c - v * s) * r, y + (u * s + v * c) * r)
    if halo: f.blob(*at(0, .1), r * 1.72, r * 1.72, .007, base=.008, tone=2)
    f.blob(*at(-turn * .12, .16), r * 1.10, r * 1.18, .017, tilt, base, 3); f.blob(*at(turn * .16, -.05), r * .84, r * 1.12, .024, tilt, base, 1)
    if beard: f.blob(*at(turn * .2, -.88), r * .56, r * .72, .020, tilt, base, 3)
    if veil: f.limb([at(-.95, .5), at(-1.05, -.4), at(-1.0, -1.5)], r * .34, .016, base, 4); f.limb([at(.95, .5), at(1.05, -.4), at(1.0, -1.5)], r * .34, .016, base, 4)
    f.limb([at(turn * .34, .30), at(turn * .44, -.22)], (r * .11, r * .19), (.026, .031), base)
    for e in (-1, 1): f.blob(*at(turn * .30 + e * .36, .13), r * .24, r * .145, .0265, tilt, base)
    if crown:
        f.limb([at(-.88, .74), at(.88, .74)], r * .24, .026, base, 2)
        for u in (-.78, -.26, .26, .78): f.blob(*at(u, 1.14), r * .22, r * .30, .024, tilt, base, 2)
    def cuts():
        for e in (-1, 1):
            k = turn * .30 + e * .36; f.cut([at(k - .27, .13), at(k, .31), at(k + .27, .13), at(k, -.04), at(k - .27, .13)], .0010, .0026)
        f.cut([at(turn * .3 - .26, -.52), at(turn * .3 + .26, -.52)], .0012, .0032)
        if not crown:
            for u in np.linspace(-.8, .8, 7): f.cut([at(u * .55, 1.20), at(u * 1.05, .62)], .0011, .0022)
        if beard:
            for u in (-.3, 0, .3): f.cut([at(turn * .2 + u, -.72), at(turn * .2 + u * .7, -1.5)], .0011, .0024)
    return cuts


def hand(f, x, y, a, r=.0095, base=.026):
    u = np.array([np.cos(a), np.sin(a)]); n = np.array([-u[1], u[0]]); p = np.array([x, y]); f.blob(x, y, r * 1.1, r, .010, a, base, 1)
    for k in (-1.05, -.35, .35, 1.05): f.limb([p + n * k * r * .62, p + n * k * r * .75 + u * r * 2.3], r * .27, .009, base, 1)
    f.limb([p + n * r * .6, p + n * r * 1.5 + u * r * .9], r * .27, .009, base, 1)


def person(f, x, y0, h, turn=0., lean=0., arms=(), tone=4, wide=.050, r=None, tilt=None, kneel=False, **kw):
    """Standing on y0, h tall. arms: (shoulder side, elbow, hand, way of the fingers), as shares of h from his foot."""
    r = r or h * .115; top = y0 + h - r * 1.15; hx = x + lean * h; at = lambda u, v: (x + u * h + lean * h * v, y0 + v * h)
    w = wide / h * 1.0; hem = [(at(-w * 1.06, .035)), at(-w * .92, .30), at(-w * .72, .50), at(-w * .98, .70), at(-w * .52, .79), at(w * .52, .79), at(w * .98, .70), at(w * .72, .50), at(w * .92, .30), at(w * 1.06, .035)]
    f.cloth(hem, .023, tone=tone)
    for k in (-.5, .5): f.blob(*at(k * w + .03 * turn, .02), h * .062, h * .024, .017, tone=1)
    cuts = [head(f, hx, top, r, turn, turn * -.10 if tilt is None else tilt, **kw)]; lines = []
    for side, elbow, wrist, way in arms:
        sh = at(side * w * .82, .705); e, q = at(*elbow), at(*wrist); f.limb([sh, e, q], (h * .052, h * .032), .017, .015, tone); f.limb([e, (np.array(e) + 2 * np.array(q)) / 3], (h * .046, h * .042), .017, .016, tone); hand(f, *q, way, h * .029)
        for k in (.35, .6, .85): m = np.array(e) + (np.array(q) - e) * k; d = np.array(q) - e; d = np.array([-d[1], d[0]]) / (np.hypot(*d) + 1e-9) * h * .042; lines.append([m - d, m + d])
    def more():
        for c in cuts: c()
        for k in np.linspace(-.82, .82, 7): f.cut([at(k * w * .45, .47), at(k * w * .80, .28), at(k * w * 1.02, .05)], .0017, .0040)
        f.cut([at(-w * .74, .50), at(0, .475), at(w * .74, .50)], .0018, .0042); f.cut([at(-w * .74, .525), at(0, .50), at(w * .74, .525)], .0014, .003)
        for k in (.18, .34, .50): f.cut([at(-w * .62, .77 - k * .15), at(0, .72 - k * .44), at(w * .62, .77 - k * .15)], .0014, .0028)
        for l in lines: f.cut(l, .0012, .0026)
    return more


def angel(f, x, y, s=1., flip=1):                        # between two arches: wings out, hands together
    out = []
    for e in (-1, 1):
        for k in range(5): a = (.18 + k * .17) if e == 1 else np.pi - (.18 + k * .17); p = np.array([x + e * .012 * s, y - .006 * s]); q = p + np.array([np.cos(a), np.sin(a) * .62]) * (.098 - k * .008) * s; f.limb(curve(p, q, e * -.10), (.0085 * s, .0066 * s), .0125, .004, 2); out.append(curve(p, q, e * -.10))
    f.cloth([(x - .016 * s, y + .004), (x + .016 * s, y + .004), (x + .020 * s, y - .066 * s), (x, y - .082 * s), (x - .020 * s, y - .066 * s)], .021, .010, tone=2); c = head(f, x, y + .024 * s, .0185 * s, .3 * flip, -.2 * flip, base=.010)
    f.limb([(x - .013 * s, y - .006), (x - .017 * s, y - .030 * s), (x + .001, y - .020 * s)], .0062 * s, .013, .014, 1); f.limb([(x + .013 * s, y - .006), (x + .017 * s, y - .030 * s), (x + .001, y - .020 * s)], .0062 * s, .013, .014, 1)
    def more():
        c()
        for l in out: f.cut(l, .0010, .0030)
        for k in (-.008, 0, .008): f.cut([(x + k * s, y - .036 * s), (x + k * 1.5 * s, y - .072 * s)], .0012, .003)
    return more


def beast(f, x, y, s=1., d=1):                           # the walking lion over the column
    p = lambda u, v: (x + d * u * s, y + v * s)
    f.blob(*p(.004, 0), .044 * s, .021 * s, .024, d * .10, tone=1); f.blob(*p(-.040, .010), .021 * s, .019 * s, .027, tone=1); f.blob(*p(-.060, .001), .014 * s, .010 * s, .024, tone=1); f.blob(*p(-.036, .029), .007 * s, .009 * s, .022, tone=1)
    for u, w in ((-.022, -.034), (-.006, -.046), (.026, -.030), (.042, -.040)): f.limb([p(u, -.008), p(u + .006, -.024), p(w + .016 if u < 0 else w + .075, -.044)], (.010 * s, .0066 * s), .019, tone=1)
    f.limb([p(.044, .004), p(.066, .012), p(.068, .032), p(.050, .036)], .0055 * s, .017, tone=1)
    def more():
        f.cut([p(-.049, .014), p(-.043, .017)], .0014, .004); f.cut([p(-.072, -.002), p(-.056, -.004)], .0012, .004)
        for k in range(5): f.cut([p(-.030 + k * .006, .022 - k * .003), p(-.024 + k * .006, .004 - k * .003)], .0012, .003)
    return more


# ---- the wall of the bowl: seven arches, and what stands in them
ARCHES, WALL_R, WALL_H = 7, .395, .392; W = TAU * WALL_R; A = W / ARCHES


def wall():
    f = Field(W, WALL_H); late = []; floor, spring, crown = .034, .235, .342
    for i in range(ARCHES):
        c = (i + .5) * A; l = i * A; half = A / 2 - .012
        arch = [(c + half * np.cos(a), spring + (crown - spring) * np.sin(a)) for a in np.linspace(np.pi, 0, 25)]
        f.limb(arch, .0165, .023, .004); late.append(lambda arch=arch: [f.cut([(p[0], p[1]) for p in arch], .0016, .0035)])
        f.blob(c, crown + .004, .021, .021, .020, base=.012); late.append(lambda c=c: [f.cut([(c + .013 * np.cos(a), crown + .004 + .013 * np.sin(a)) for a in np.linspace(0, TAU, 17)], .0013, .0036), f.cut([(c - .009, crown + .004), (c + .009, crown + .004)], .0014, .004), f.cut([(c, crown - .005), (c, crown + .013)], .0014, .004)])
        f.limb([(l, floor + .012), (l, spring - .010)], .0165, .025, .004); f.limb([(l - .021, spring), (l + .021, spring)], .0145, .024, .010); f.limb([(l - .023, floor + .006), (l + .023, floor + .006)], .014, .024, .006)
        late.append(lambda l=l: [f.cut([(l - .016, y), (l + .016, y + .022)], .0018, .0045) for y in np.arange(floor + .025, spring - .04, .024)])
        late.append(angel(f, l, .322, 1.0, (-1) ** i) if i % 3 != 1 else beast(f, l, .318, 1.15, (-1) ** i))
    f.limb([(x, .020) for x in np.linspace(0, W, 90)], .0135, .017, .004)
    up, dn = np.pi / 2, -np.pi / 2; at = lambda i: (i + .5) * A; y = .032
    P = lambda *a, **k: late.append(person(f, *a, **k))
    # 0 the angel's word to Mary
    P(at(0) - .070, y, .262, .7, .03, [(-1, (-.14, .52), (-.05, .60), .6), (1, (.20, .60), (.27, .80), up)], halo=True, tone=5); P(at(0) + .070, y, .262, -.6, -.02, [(-1, (-.19, .52), (-.16, .70), up), (1, (.18, .50), (.05, .60), 2.6)], halo=True, veil=True)
    for e in range(4): q = curve((at(0) - .100, .200 - e * .006), (at(0) - .146 + e * .008, .080 + e * .012), .10); f.limb(q, .009, .014, .004, 2); late.append(lambda q=q: f.cut(q, .0012, .003))
    # 1 two women meet, as in the drawing
    P(at(1) - .052, y, .262, .8, .06, [(-1, (-.12, .50), (.10, .56), .2), (1, (.16, .62), (.27, .68), .1)], halo=True, veil=True, tone=5); P(at(1) + .058, y, .262, -.8, -.06, [(1, (.12, .50), (-.10, .48), 3.0)], halo=True, veil=True)
    P(at(1) - .128, y, .205, .5, 0, [(1, (.16, .55), (.12, .74), up)], wide=.034); P(at(1) + .130, y, .205, -.5, 0, [(-1, (-.16, .55), (-.10, .72), up)], wide=.034)
    # 2 the birth: she lies on the bed, the child in the crib above, two stand by
    c = at(2); f.cloth([(c - .118, .058), (c + .122, .044), (c + .128, .092), (c + .060, .128), (c - .110, .138)], .024, .024, tone=4); f.limb([(c - .125, .046), (c + .13, .036)], .010, .022, .006); late.append(head(f, c + .082, .142, .028, -.2, -.5, halo=True, veil=True, base=.018))
    f.limb([(c + .058, .118), (c + .015, .100), (c - .040, .108)], (.013, .009), .016, .022, 4); hand(f, c - .050, .110, 3.0, .009, .030)
    f.cloth([(c - .062, .166), (c + .040, .186), (c + .034, .240), (c - .052, .226)], .024, .016, tone=5); late.append(head(f, c - .030, .254, .0225, .2, .35, halo=True))
    late.append(lambda c=c: [f.cut(curve((c - .108 + k * .024, .134 - k * .002), (c - .104 + k * .026, .056), .06), .0018, .0042) for k in range(9)] + [f.cut([(c - .052 + k * .013, .222 + k * .002), (c - .056 + k * .013, .170 + k * .002)], .0015, .0036) for k in range(8)])
    P(c - .112, .128, .150, .6, .05, [(1, (.20, .52), (.32, .50), .1)], wide=.030, r=.0235, halo=True); P(c + .116, .118, .165, -.6, -.03, [(-1, (-.20, .50), (-.36, .52), 3.0)], wide=.034, r=.0245, beard=True, tone=5)
    # 3 two kings on their way
    P(at(3) - .062, y, .258, .8, .10, [(1, (.15, .50), (.25, .44), -.3), (-1, (-.15, .50), (.02, .50), .1)], crown=True, beard=True, tone=5, wide=.055); P(at(3) + .062, y, .264, .7, -.02, [(1, (.18, .54), (.24, .74), up), (-1, (-.15, .50), (.03, .46), .1)], crown=True, wide=.055)
    for x0 in (at(3) - .012, at(3) + .118): f.limb([(x0 - .030, .070), (x0 + .010, .172)], .0052, .012, .022, 2); f.blob(x0 + .012, .180, .011, .011, .016, base=.020, tone=2)
    # 4 Mary on the throne with the child, and the third king before her
    c = at(4); f.cloth([(c + .000, .036), (c + .125, .036), (c + .118, .200), (c + .012, .200)], .010, .010); P(c + .062, y, .270, -.3, 0, [(1, (.17, .50), (-.06, .46), 3.0)], crown=True, veil=True, wide=.060); P(c + .040, .108, .118, -.5, 0, [(-1, (-.22, .60), (-.36, .74), 2.6)], wide=.025, r=.0185, halo=True, tone=5)
    P(c - .082, y, .246, .9, .14, [(1, (.20, .54), (.34, .66), .5), (-1, (-.10, .50), (.20, .56), .4)], crown=True, beard=True, tone=5, wide=.050); f.blob(c + .012, .206, .013, .011, .016, base=.026, tone=2)
    # 5 a dream: one with a scroll, one who listens
    c = at(5); P(c - .078, y, .256, .2, 0, [(-1, (-.20, .50), (-.24, .74), up), (1, (.20, .54), (.10, .64), 2.4)], halo=True, beard=True, wide=.054); P(c + .080, y, .262, -.8, -.06, [(-1, (-.18, .62), (-.27, .86), 2.0), (1, (.14, .48), (-.10, .56), 3.0)], halo=True, tone=5, wide=.052)
    q = [(c + .026, .196), (c + .004, .204), (c - .006, .180), (c + .002, .120), (c + .002, .060)]; f.limb(q, .0125, .014, .014, 2); late.append(lambda q=q: [f.cut([(a - .010, b), (a + .010, b)], .001, .002) for a, b in q[2:]])
    # 6 on the road to another land: a beast carries them
    c = at(6); f.blob(c + .008, .098, .074, .032, .026, .05, tone=1); f.limb([(c - .052, .110), (c - .098, .150)], (.021, .015), .024, .004, 1); f.blob(c - .116, .150, .027, .014, .024, .35, .006, 1)
    for u in (-.050, -.030, .046, .066): f.limb([(c + u, .092), (c + u * 1.12, .038)], (.012, .0085), .020, tone=1)
    for u in (-.098, -.088): f.limb([(c + u, .162), (c + u + .006, .186)], (.006, .003), .018, .006, 1)
    P(c + .006, .110, .205, -.5, 0, [(-1, (-.18, .52), (-.06, .46), .2)], halo=True, veil=True, wide=.040, r=.0255); P(c - .012, .142, .098, -.4, 0, [], wide=.020, r=.0165, halo=True, tone=5); P(c + .122, y, .225, -.8, -.06, [(-1, (-.20, .56), (-.30, .66), 2.8)], beard=True, wide=.036, tone=5)
    f.start_cuts()
    for l in late: l()
    f.end_cuts(); return f


def under():                                             # below the bowl: a vine that turns, with leaves
    r = .285; f = Field(TAU * r, .150); n = 10; L = f.w / n; f.start_cuts()
    for i in range(n):
        s = (-1) ** i; wave = [(i * L + u * L, .078 + s * .036 * np.sin(np.pi * u)) for u in np.linspace(0, 1, 14)]; f.limb(wave, .0095, .015, tone=2); c = (i + .5) * L
        curl = [(c + .030 * (1 - k * .75) * np.cos(s * (-1.5 + k * 6)), .078 - s * .004 + .030 * (1 - k * .75) * np.sin(s * (-1.5 + k * 6))) for k in np.linspace(0, 1, 18)]; f.limb(curl, (.008, .006), .014)
        for a in (-.5, .5): f.blob(c + a * .05, .078 + s * .045, .019, .009, .012, s * a * 1.4)
        f.cut(wave, .0014, .0034); f.cut(curl, .0012, .003)
    f.end_cuts(); return f


def shaft():                                             # four beasts lean out from the shaft, with their paws below
    r = .19; f = Field(TAU * r, .30); L = f.w / 4; cuts = []; f.start_cuts()
    for i in range(4):
        c = (i + .5) * L; f.blob(c, .206, .058, .060, .060); f.blob(c, .222, .050, .046, .082); f.blob(c, .182, .038, .034, .100)
        for e in (-1, 1):
            f.blob(c + e * .047, .246, .017, .020, .060); f.blob(c + e * .022, .216, .0115, .0085, .094); f.limb([(c + e * .043, .150), (c + e * .036, .095), (c + e * .026, .062)], (.020, .014), (.048, .036)); f.blob(c + e * .024, .054, .017, .013, .042)
            f.cut([(c + e * .012, .216), (c + e * .022, .223), (c + e * .032, .216), (c + e * .022, .209), (c + e * .012, .216)], .0014, .005)
            for k in range(3): f.cut([(c + e * (.014 + k * .009), .060), (c + e * (.014 + k * .009), .044)], .0014, .006)
            for k in range(5): f.cut([(c + e * (.018 + k * .009), .262 - k * .007), (c + e * (.030 + k * .008), .238 - k * .016)], .0018, .006)
        f.cut([(c - .026, .170), (c, .163), (c + .026, .170)], .0024, .013); f.cut([(c, .187), (c, .172)], .0016, .006); f.blob(c, .195, .011, .008, .108)
    f.end_cuts(); return f


def braid():                                             # the braid under the shaft, drawn by Tommy below the font too
    r = .215; f = Field(TAU * r, .072); n = 20; per = f.w / n * 2; X = np.arange(f.nx) / PX; Y = np.arange(f.ny)[:, None] / PX; z = np.zeros_like(f.z)
    for k in range(3):
        ph = TAU * (X / per + k / 3); y = .036 + .0215 * np.sin(ph); lift = .0135 + .0045 * np.cos(2 * ph + .4); slope = np.hypot(1, .0215 * TAU / per * np.cos(ph)); d = np.abs(Y - y) / slope; q = 1 - (d / .0092) ** 2; s = np.where(q > 0, lift * np.sqrt(np.maximum(q, 0)) + .003, 0); s = np.where(d < .0016, s - .003, s); z = np.maximum(z, s)
    for e in (.004, .068): z = np.maximum(z, np.where(np.abs(Y - e) < .004, .009 * np.sqrt(np.maximum(1 - ((Y - e) / .004) ** 2, 0)), 0))
    f.z = z; f.tone[z > .004] = 2; return f


# ---- the outline, from the bottom of the basin over the rim and down to the floor
LINE = np.array([(.0005, .84), (.12, .845), (.22, .875), (.29, .95), (.322, 1.06), (.330, 1.150), (.338, 1.163), (.352, 1.166), (.388, 1.166), (.401, 1.160), (.405, 1.148), (.404, 1.12), (.400, 1.00), (.390, .88), (.372, .775), (.350, .735), (.31, .685), (.25, .635), (.205, .605), (.196, .594), (.200, .580), (.203, .55), (.198, .505), (.176, .46), (.163, .41), (.163, .365), (.175, .315), (.190, .285), (.205, .262), (.228, .218), (.246, .190), (.262, .178), (.268, .160), (.270, .10), (.268, .02), (.262, 0.)])


def main():
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(LINE, axis=0).T))]; fine = np.linspace(0, d[-1], 4000); R, Y = (gaussian_filter1d(np.interp(fine, d, LINE[:, k]), 9, mode="nearest") for k in (0, 1)); outer = fine > d[8]
    dens = np.where(~outer, .25, np.where(Y > .74, 1, .62)); cum = np.r_[0, np.cumsum((dens[1:] + dens[:-1]) / 2 * np.diff(fine))]; NS = 520; s = np.interp(np.linspace(0, cum[-1], NS), cum, fine); r, y = np.interp(s, fine, R), np.interp(s, fine, Y); o = s > d[8]
    dr, dy = np.gradient(r, s), np.gradient(y, s); ln = np.hypot(dr, dy); nr, ny = -dy / ln, dr / ln                                # outwards
    a = np.arange(NA + 1) / NA * TAU; H, tone = np.zeros((NS, NA + 1)), np.zeros((NS, NA + 1))
    for f, y1, y0 in ((wall(), 1.142, .750), (under(), .742, .600), (shaft(), .592, .292), (braid(), .286, .214)):
        row = o & (y <= y1) & (y >= y0); z = gaussian_filter(f.z, .9, mode=("nearest", "wrap")); v = (y[row] - y0) / (y1 - y0) * (f.ny - 1); V, U = np.meshgrid(v, a / TAU * f.nx, indexing="ij"); H[row] = map_coordinates(z, [V, U], order=1, mode="grid-wrap"); tone[row] = map_coordinates(f.tone, [V, U], order=0, mode="grid-wrap")
    H[:, -1], tone[:, -1] = H[:, 0], tone[:, 0]; edge = np.minimum(1, np.minimum((y - .750) / .006, (1.142 - y) / .006)); H = np.where((o & (y > .742))[:, None], H * np.clip(edge, 0, 1)[:, None], H)
    # The figures are cut INTO the wall: its smooth face lies as high as the highest figure
    lift = np.where(o & (y > .745), .030 * np.clip(np.minimum((y - .745) / .02, (1.166 - y) / .02), 0, 1), 0)[:, None]
    ca, sa = np.cos(a), np.sin(a); ring = lambda rr, yy: np.stack([rr * sa, np.broadcast_to(yy, rr.shape), rr * ca], -1)
    form = ring((r[:, None] + nr[:, None] * lift) * np.ones(NA + 1), (y[:, None] + ny[:, None] * lift) * np.ones(NA + 1)); done = ring(r[:, None] + nr[:, None] * H, y[:, None] + ny[:, None] * H)
    side = .455 / (np.abs(ca) ** 9 + np.abs(sa) ** 9) ** (1 / 9); top = 1.235; bs = np.where(o[:, None], side, np.minimum(r[:, None] * 1.0 / .388, 1) * side * .985); by = np.where(o, y * top / 1.166, top)[:, None] * np.ones(NA + 1)
    n3 = lambda k, p: gaussian_filter(np.random.default_rng(k).standard_normal((NS, NA + 1)), p, mode=("nearest", "wrap")); lump = n3(1, (16, 40)); lump /= lump.std(); fineb = n3(2, (5, 8)); fineb /= fineb.std(); chip = lump * .008 + fineb * .003
    lump[:, -1] = lump[:, 0]; chip[:, -1] = chip[:, 0]; block = ring(bs + np.where(o[:, None], chip, 0), by + np.where(o[:, None], 0, chip * .7) + .006 * lump * (1 - o[:, None]))
    out = np.concatenate([x.reshape(-1, 3).astype("<f4").ravel() for x in (block, form, done)] + [x.astype("<f4").ravel() for x in (lump, tone, np.repeat(s[:, None], NA + 1, 1))])
    out.tofile(OUT / "funt.bin"); (OUT / "funt.json").write_text(json.dumps({"rows": NS, "cols": NA + 1, "rim": 1.166}))
    f = wall(); gy, gx = np.gradient(gaussian_filter(f.z, 1) * PX); sh = np.clip(.62 + (gx * .55 - gy * .55) / np.sqrt(1 + gx ** 2 + gy ** 2), 0, 1); Image.fromarray((sh[::-1] * 255).astype(np.uint8)).save(OUT / "funt-relief.png"); print(out.nbytes / 1e6, "MB", H.max())


if __name__ == "__main__": main()
