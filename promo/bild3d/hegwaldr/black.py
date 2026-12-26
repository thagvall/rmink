"""Angles of a figure as ink for the tablet: black.py kilt|hjalm OUT.rmdoc

The page gives the lines, the plain colours, the shade and the distance of every dot; each line becomes one long
stroke, each coloured field long strokes side by side, and the shade is soft pencil on a layer of its own.
"""
import io
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from rmscene.scene_items import Pen, PenColor
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline
from skimage.measure import find_contours

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from black import kedjor, rak  # noqa: E402

from rmink.devices import get_device  # noqa: E402
from rmink.drawing.font import text_paths, text_width  # noqa: E402
from rmink.extract.shade import shade  # noqa: E402
from rmink.model import Page, Stroke  # noqa: E402
from rmink.options import Shading  # noqa: E402
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc  # noqa: E402
from rmink.writer.rm_v6 import write_page  # noqa: E402

E = get_device("rm2")
OUT = Path(__file__).resolve().parents[3] / "output/bild3d/hegwaldr"
FIG, FILE = sys.argv[1], Path(sys.argv[2])
VIEWS = {
    "kilt": (("Snett från höger", -60, ""), ("Framifrån", 0, ""), ("Snett från vänster", 45, ""), ("Från sidan", -90, ""), ("Snett bakifrån", -140, ""), ("Bakifrån", 180, ""), ("Ansiktet", -45, "face"), ("Tatueringen", -72, "arm")),
    "hjalm": (("Framifrån", 0, ""), ("Snett", -35, ""), ("Från sidan", -90, ""), ("Bakifrån", 180, ""), ("Ansiktet", 18, "face"), ("Tatueringen", -26, "arm")),
}[FIG]
X, TOP, LOW = 60, 170, 60          # free paper round the figure


def pictures():
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=metal", "--enable-gpu"])
        g = b.new_page(viewport={"width": E.width, "height": E.height}, device_scale_factor=2)
        g.on("pageerror", lambda e: print("error", e))
        g.goto(f"file://{OUT}/hegwaldr.html#fig={FIG}"); g.wait_for_selector("body[data-ready]", timeout=30000)
        g.add_style_tag(content="nav,h1,#val,body>p{visibility:hidden!important}")
        for title, a, close in VIEWS:
            m = np.array([g.evaluate(f"Object.values(view({a},{str(close == 'face').lower()},{str(close == 'arm').lower()}))")]).reshape(4, 4).T; im = []
            for n in (1, 2, 3, 4, 5):
                g.evaluate(f"raw({n})"); g.wait_for_timeout(250); im.append(np.asarray(Image.open(io.BytesIO(g.screenshot())).convert("RGB")).astype(np.float32) / 255)
            yield title, close, m, im
        b.close()


def chains(mask, shortest, spur=0, soft=1.6, gap=24):
    """The lines of a mask, each as long as it goes: twigs are dropped and pieces that go on in each other joined."""
    m = nd.gaussian_filter(nd.binary_closing(mask, iterations=2).astype(np.float32), soft) > .5
    holes, n = nd.label(~m); size = np.bincount(holes.ravel()); m |= (size[holes] < 160) & ~m
    q = [c for c in kedjor(m, 6) if len(c) > 1]; long = lambda c: np.hypot(*np.diff(c, axis=0).T).sum()
    ends = lambda c: (c[0], c[-1])
    while True:
        e = np.array([[c[0], c[-1]] for c in q]).reshape(-1, 2)
        if not len(e): return []
        out = np.array([[(lambda d: d / (np.hypot(*d) + 1e-9))(c[0] - c[min(5, len(c) - 1)]), (lambda d: d / (np.hypot(*d) + 1e-9))(c[-1] - c[-min(6, len(c))])] for c in q]).reshape(-1, 2)
        D = np.hypot(e[:, None, 0] - e[None, :, 0], e[:, None, 1] - e[None, :, 1]); A = out @ out.T; same = np.arange(len(e)) // 2
        D[(same[:, None] == same[None]) | (A > -.55) | (D > gap)] = 1e9
        # the gap itself has to lie along the line
        G = e[None] - e[:, None]; L = np.linalg.norm(G, axis=2) + 1e-9; D[((G * out[:, None]).sum(2) / L < (.6 if gap < 30 else .97)) & (L > 7)] = 1e9
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] > 1e8: break
        a, b = q[i // 2], q[j // 2]; a = a if i % 2 else a[::-1]; b = b[::-1] if j % 2 else b
        q = [c for k_, c in enumerate(q) if k_ not in (i // 2, j // 2)] + [np.vstack([a, b])]
    def meets(i):                       # how many of its ends stand on another line
        return sum(any(np.hypot(*(c - e).T).min() < 11 for j, c in enumerate(q) if j != i) for e in ends(q[i]))
    keep = []
    for i, c in enumerate(q):
        n = meets(i) if long(c) < max(shortest, spur) else 2
        if n == 2 or (n == 1 and long(c) >= spur) or (n == 0 and long(c) >= shortest): keep.append(c)
    return keep


def runs(on):
    e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0])); return zip(e[::2], e[1::2])


def field(mask, gap, width, small=60, clean=2, **k):
    """Long strokes side by side along each part of a coloured field."""
    lb, n = nd.label(nd.binary_opening(mask, iterations=clean) if clean else mask); out = []
    for i, box in enumerate(nd.find_objects(lb), 1):
        m = lb[box] == i
        if m.sum() < small: continue
        m = np.pad(m, 1); deep = nd.distance_transform_edt(m); inside = deep > width * .5; y, x = np.nonzero(m); c = np.array([x.mean(), y.mean()])
        d = np.linalg.eigh(np.cov(np.stack([x, y])) + np.diag([1e-3, 0]))[1][:, 1]; nn = np.array([-d[1], d[0]]); R = np.hypot(*m.shape); t = np.arange(-R, R, 1.0)
        o = np.array([box[1].start - 1, box[0].start - 1])
        for q in find_contours(nd.gaussian_filter(deep, .8), width * .45):          # round the edge first, so that it is even
            if len(q) > 6: out.append(Stroke((rak(q[:, ::-1], .4) + o) / 2, width=width / 2, **k))
        for v in np.arange(-R, R, gap):
            p = c + t[:, None] * d + v * nn; xi, yi = np.round(p).astype(int).T; ok = (xi >= 0) & (yi >= 0) & (xi < m.shape[1]) & (yi < m.shape[0]); on = np.zeros(len(t), bool); on[ok] = inside[yi[ok], xi[ok]]
            out += [Stroke((p[[a, e - 1]] + o) / 2, width=width / 2, **k) for a, e in runs(on) if e - a > (3 if clean else 0)]
    return out


def hairs(v, paper, where):
    """The beard close up: long soft hairs along the locks, thin at both ends and evenly spread."""
    v = v.reshape(-1, 12, 6, 3); rng = np.random.default_rng(4); taken = np.zeros(where.shape, np.uint8); out = []; t = np.linspace(0, 11, 70)
    for i, j in rng.permutation([(i, j) for i in range(len(v)) for j in range(-1, 6)]):
        lock = v[i].mean(1) if j < 0 else v[i].mean(1) * .25 + v[i, :, j] * .75
        q, on = paper(CubicSpline(np.arange(12), lock)(t)); xi, yi = q.astype(int).T; ok = (xi >= 0) & (yi >= 0) & (xi < where.shape[1]) & (yi < where.shape[0]); on &= ok; on[ok] &= where[yi[ok], xi[ok]]; on = nd.binary_closing(on, iterations=3)
        for a, b in runs(on):
            e = q[a:b]
            if b - a < 14 or np.hypot(*np.diff(e, axis=0).T).sum() < 60: continue
            x, y = np.clip(e[:, 0].astype(int), 0, where.shape[1] - 1), np.clip(e[:, 1].astype(int), 0, where.shape[0] - 1)
            if (taken[y, x] > 0).mean() > .30: continue
            im = Image.new("L", (int(np.ptp(x)) + 21, int(np.ptp(y)) + 21)); ImageDraw.Draw(im).line([(int(p) - x.min() + 10, int(r) - y.min() + 10) for p, r in e], fill=1, width=13)
            y0, x0 = y.min() - 10, x.min() - 10; m = np.asarray(im); yy, xx = np.nonzero(m); yy, xx = yy + y0, xx + x0; k = (yy >= 0) & (xx >= 0) & (yy < where.shape[0]) & (xx < where.shape[1]); taken[yy[k], xx[k]] = 1
            e = nd.gaussian_filter1d(e, 2, axis=0, mode="nearest")[::3]; f = np.linspace(0, 1, len(e)); w = rng.uniform(1.5, 2.5) * np.clip(np.sin(np.pi * f ** .8), .3, 1); out.append(Stroke(e / 2, width=float(w.mean()), widths=w, layer="Konturer"))
    return out


def dot(at, r, **k):
    """A filled dot: one round of the pen, as wide as half of it."""
    a = np.linspace(0, 2 * np.pi, 13); return Stroke((at + r * .5 * np.stack([np.cos(a), np.sin(a)], 1)) / 2, width=(r * 1.08) / 2, **k)


def page(args):
    title, close, m, (line, col, tone, far, hair) = args
    body = far[..., 2] < .5; dist = (np.round(far[..., 0] * 255) + far[..., 1]) / 25
    pad = np.zeros_like(body); pad[2 * TOP:-2 * LOW, 2 * X:-2 * X] = True; k, o = 1., np.zeros(2)
    ys, xs = np.nonzero(body); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    if not close:
        k = min((E.width - 2 * X) * 2 / (x1 - x0), (E.height - TOP - LOW) * 2 / (y1 - y0)); o = np.array([E.width - (x0 + x1) * k / 2, 2 * TOP + ((E.height - TOP - LOW) * 2 - (y1 - y0) * k) / 2 - y0 * k])
    elif close == "face":
        k = (2 * (E.height - TOP - LOW) - 20) / (body.shape[0] - y0); o = np.array([E.width * (1 - k), 2 * TOP + 20 - y0 * k])
    d = np.load(OUT / f"delar-{FIG}.npz"); H, W = dist.shape
    def paper(p):
        """Where points in space land on the page (at twice its size), and whether they are seen."""
        h = np.c_[p[:, 0], p[:, 2], -p[:, 1], np.ones(len(p))] @ m.T; x, y = (h[:, 0] / h[:, 3] + 1) / 2 * W, (1 - h[:, 1] / h[:, 3]) / 2 * H
        near = dist[np.clip(y, 0, H - 1).astype(int), np.clip(x, 0, W - 1).astype(int)]; return np.stack([x, y], 1) * k + o, (np.abs(near - h[:, 3]) < .013) & (x > 0) & (x < W) & (y > 0) & (y < H)
    def put(a, order=1):
        q = nd.affine_transform(a.astype(np.float32), [1 / k, 1 / k], offset=[-o[1] / k, -o[0] / k], output_shape=(2 * E.height, 2 * E.width), order=order); return q
    ink = put(line[..., 0]) > .4; body = put(body) > .5; body &= pad | (not close); c = np.stack([put(col[..., i], 0) for i in range(3)], -1); dark = put(tone[..., 0]) * body
    beard = put(hair[..., 0]) > .5
    if close: ink &= body & ~nd.binary_dilation(beard, iterations=14)          # no hard edges there: the hairs alone make the beard
    c = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-5) ** (1 / 2.4) - .055); lum = c @ [.3, .59, .11]; blue = body & (c[..., 2] > .5) & (c[..., 0] < .45); black = body & (lum < .13); grey = body & ~blue & ~black & (lum < .78) & (c.max(-1) - c.min(-1) < .12); mauve = body & ~blue & ~black & ~grey & (lum < .78); gold = body & (c[..., 0] > .8) & (c[..., 2] < .5)
    grey = nd.binary_closing(nd.binary_opening(grey, iterations=3), iterations=7) & body & ~blue & ~mauve          # the grain of the wood lies on top of the grey
    yy, xx = np.mgrid[:ink.shape[0], :ink.shape[1]]; tv = d["tatuering|v"]; tc, seen = paper(tv[np.linalg.norm(tv - tv.mean(0), axis=1).argsort()[:1]]); edge = paper(tv)[0]; tr = np.hypot(*(edge - tc[0]).T).max()
    tattoo = black & (np.hypot(xx - tc[0, 0], yy - tc[0, 1]) < tr) & bool(seen[0])
    ev = d["ogon|v"]; pupils = [q[q[:, 1].argmin()][None] for q in (ev[ev[:, 0] > 0], ev[ev[:, 0] < 0])]; pp = [paper(q + [0, -.002, 0]) for q in pupils]; mm = np.hypot(*(paper(pupils[0] + [0, 0, .01])[0] - paper(pupils[0])[0])[0]) / 10
    eyes = np.zeros_like(body)
    for q, on in pp:
        if on[0]: eyes |= (np.abs(xx - q[0, 0]) < 27 * mm) & (np.abs(yy - q[0, 1] + 6 * mm) < 21 * mm)
    eyes &= nd.binary_erosion(body, iterations=16)
    s = []
    # colours, at the bottom
    s += field(blue, 8, 10, color=PenColor.BLUE, layer="Färg"); s += field(grey | mauve, 8, 10, color=PenColor.GRAY, layer="Färg"); s += field(gold, 8, 10, color=PenColor.YELLOW, layer="Färg")
    if close != "face":                 # the eyes are small here: a blue ring and a black dot
        for q, on in pp:
            if on[0]: a = np.linspace(0, 2 * np.pi, 13); s += [Stroke((q[0] + 3.6 * mm * np.stack([np.cos(a), np.sin(a)], 1)) / 2, width=3.6 * mm / 2, color=PenColor.BLUE, layer="Konturer"), dot(q[0], max(2., 2.4 * mm), layer="Konturer")]
    s += field(tattoo, 3, 4, small=12, clean=0, layer="Konturer")
    # soft pencil where the form turns from the light
    t = nd.zoom(dark, .5, order=1); t = nd.gaussian_filter(np.clip((t - .20) / .8, 0, 1) * .85, 2.5); t[nd.zoom((blue | black).astype(np.float32), .5, order=1) > .4] = 0
    r = shade(t, Shading.pencil, 1.0, 1.5, .8, 60_000)
    s += [Stroke(p.points, width=p.width, widths=p.widths, pressures=p.pressures, pen=r.pen or Pen.FINELINER_2, layer="Skugga") for p in r.paths]
    # contours: heavier round the outside
    rim = nd.distance_transform_edt(nd.binary_erosion(body, iterations=1))
    if close: rim[~nd.binary_erosion(pad, iterations=30)] = 99
    for q in chains(ink & ~eyes, 30, 26) + chains(ink & eyes, 11 * mm, 0, 1.0):
        z = q[:, ::-1].astype(int); outer = np.median(rim[np.clip(z[:, 0], 0, ink.shape[0] - 1), np.clip(z[:, 1], 0, ink.shape[1] - 1)]) < 9
        s.append(Stroke(rak(q, .8) / 2, width=4.0 if outer else 2.8, layer="Konturer"))
    # what is drawn in black on the clothes and skin: as wide as it is there
    thick = nd.distance_transform_edt(black); left = black & ~tattoo; lb, n = nd.label(left)
    for i, box in enumerate(nd.find_objects(lb), 1):         # rivets and pupils: one dot each
        h, w = (b.stop - b.start for b in box); me = lb[box] == i
        if 5 <= h <= 60 and 3 <= w <= 60 and .45 < w / h < 2.2 and me.mean() > .6:
            at = np.array([(box[1].start + box[1].stop - 1) / 2, (box[0].start + box[0].stop - 1) / 2]); s.append(dot(at, np.sqrt(me.sum() / np.pi), color=PenColor.BLACK, layer="Konturer")); left[box] &= ~me
    core = thick > 7; wide = left & (nd.distance_transform_edt(~core) < 7.5) if core.any() else np.zeros_like(left)
    if not close:                       # small, so what is hatched densely becomes one black field
        full = nd.binary_closing(left, iterations=5) & ~blue; core = nd.distance_transform_edt(full) > 9; wide = full & (nd.distance_transform_edt(~core) < 10) if core.any() else np.zeros_like(left)
        lb, n = nd.label(wide); wide = (np.bincount(lb.ravel()) > 3000)[lb] & wide
    s += field(wide, 5, 6, clean=0, layer="Konturer"); left &= ~nd.binary_dilation(wide, iterations=2)
    for q in chains(left & ~nd.binary_dilation(ink & ~eyes, iterations=2), 9, 14, .5, 70):
        q = rak(q, .7); z = q[:, ::-1].astype(int); w = np.clip(nd.maximum_filter(thick[np.clip(z[:, 0], 0, ink.shape[0] - 1), np.clip(z[:, 1], 0, ink.shape[1] - 1)], 3), .8, 14); s.append(Stroke(q / 2, width=float(w.mean()), widths=w, layer="Konturer"))
    # the beard: some of its locks, each one stroke, where they can be seen
    if close: s += hairs(d["skagg|v"], paper, beard & body)
    v = d["skagg|v"].reshape(-1, 12, 6, 3).mean(2); rng = np.random.default_rng(4); tz = d["tander|v"][:, 2]; over = (v[:, 0, 2] > (tz.min() + tz.max()) / 2 + .004) & (np.abs(v[:, 0, 0]) < .056); lip = rng.permutation(np.flatnonzero(over)); rest = np.flatnonzero(~over)       # the moustache lies close: only a few of its hairs
    for lock in v[:0] if close else v[np.r_[rng.permutation(rest)[:110], lip[:7]]]:
        t_ = np.linspace(0, 11, 45); q, on = paper(np.stack([np.interp(t_, np.arange(12), lock[:, i]) for i in range(3)], 1))
        for a, b in runs(nd.binary_closing(on, iterations=2)):
            if b - a > 12:
                e = q[a:b]
                if close: e = e[(e[:, 0] > 2 * X) & (e[:, 0] < 2 * (E.width - X)) & (e[:, 1] > 2 * TOP) & (e[:, 1] < 2 * (E.height - LOW))]
                if len(e) > 6: s.append(Stroke(rak(e, .5) / 2, width=1.7, layer="Konturer"))
    s += [Stroke(p, width=3.0, layer="Text") for p in text_paths(title, ((E.width - text_width(title, 26)) / 2, 105), 26)]
    return Page(E.width, E.height, s, ["Färg", "Skugga", "Konturer", "Text"])


def picture(p):
    im = Image.new("RGB", (p.width * 2, p.height * 2), "white"); d = ImageDraw.Draw(im); tone = {PenColor.BLUE: (43, 78, 214), PenColor.GRAY: (150, 150, 152), PenColor.YELLOW: (247, 205, 70)}
    for s in p.strokes:
        q = s.points * 2; w = s.widths if s.widths is not None else np.full(len(q), s.width); pr = s.pressures
        for i in range(len(q) - 1):
            f = tone.get(s.color, (20, 20, 24))
            if s.pen in (Pen.PENCIL_2, Pen.PENCIL_1): g = int(235 - 150 * (pr[i] / 255 if pr is not None else .5)); f = (g, g, g)
            d.line([tuple(q[i]), tuple(q[i + 1])], fill=f, width=max(1, round(float(w[i]) * 2)))
    return im.resize((p.width, p.height), Image.LANCZOS)


if __name__ == "__main__":
    got = list(pictures())
    with ThreadPoolExecutor(4) as pool: pages = list(pool.map(page, got))
    u = UuidFactory(None); au = u()
    write_rmdoc(FILE, FILE.stem, [RmdocPage(write_page(p, E, au), None, p.layers) for p in pages], [str(u()) for _ in pages], au, E, str(u()))
    W = Image.new("RGB", (702 * 4, 936 * ((len(pages) + 3) // 4)), "white")
    for i, p in enumerate(pages):
        im = picture(p); im.save(OUT / f"black-{FIG}-{i + 1}.png"); W.paste(im.resize((702, 936), Image.LANCZOS), (702 * (i % 4), 936 * (i // 4)))
        n = {l: sum(s.layer == l for s in p.strokes) for l in p.layers}; print(got[i][0], n, p.point_count, "points")
    W.save(OUT / f"black-{FIG}.png"); print(FILE, FILE.stat().st_size // 1000, "kB")
