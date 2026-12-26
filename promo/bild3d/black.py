"""Rendering till bläck: konturer ur modellens kanter, skuggstreck ur tonen.

python black.py UT.rmdoc NAMN foto.jpg|bas ...   där bas.png är renderingen och bas.json linjerna (tempel_bygg.py ... linjer).
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

from rmink.devices import get_device
from rmink.drawing.font import text_paths, text_width
from rmink.model import Page, Stroke
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.writer.rm_v6 import write_page

E = get_device("rm2")
MARG, TOPP = 70, 170


def rutan(alfa):
    y, x = np.nonzero(alfa > 0.5)
    return max(x.min() - 6, 0), max(y.min() - 6, 0), min(x.max() + 7, alfa.shape[1]), min(y.max() + 7, alfa.shape[0])


def oppna(p, storlek, box, resample=Image.LANCZOS):
    im = Image.open(p).convert("RGBA").crop(box)
    return np.asarray(im.resize(storlek, resample)).astype(float) / 255


def kedjor(mask, kortast=7):
    """Tunna linjer i en mask till kedjor av pixlar."""
    from skimage.morphology import skeletonize

    sk = skeletonize(mask)
    pix = {(int(y), int(x)) for y, x in zip(*np.nonzero(sk), strict=True)}
    gr = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    nb = lambda q: [(q[0] + a, q[1] + b) for a, b in gr if (q[0] + a, q[1] + b) in pix]  # noqa: E731
    start = sorted(pix, key=lambda q: len(nb(q)) != 1)
    ut = []
    for q in start:
        if q not in pix:
            continue
        ked = [q]
        pix.discard(q)
        while True:
            n = nb(ked[-1])
            if not n:
                break
            if len(ked) > 3:  # fortsätt så rakt som möjligt
                d = np.subtract(ked[-1], ked[-4])
                n.sort(key=lambda v: -np.dot(np.subtract(v, ked[-1]), d))
            ked.append(n[0])
            pix.discard(n[0])
        if len(ked) >= kortast:
            p = np.array(ked, float)[:, ::-1]
            if len(p) > 6:
                p = np.column_stack([nd.gaussian_filter1d(p[:, i], 1.1, mode="nearest") for i in (0, 1)])
            ut.append(p[:: 3] if len(p) > 9 else p[[0, len(p) // 2, -1]])
            if len(p) > 9:
                ut[-1] = np.vstack([ut[-1], p[-1]])
    return ut


def streck(ton, vinkel, avst, grans, dar, fas=0, kortast=9):
    """Parallella streck där tonen är mörkare än `grans`."""
    h, w = ton.shape
    r = np.radians(vinkel)
    d, n = np.array([np.cos(r), np.sin(r)]), np.array([-np.sin(r), np.cos(r)])
    q, ut = int(np.hypot(w, h) / 2), []
    t = np.arange(-q, q, 2.0)
    for k in np.arange(-q + fas, q, avst):
        p = np.array([w / 2, h / 2]) + t[:, None] * d + k * n
        ok = (p[:, 0] >= 0) & (p[:, 0] < w - 1) & (p[:, 1] >= 0) & (p[:, 1] < h - 1)
        p = p[ok]
        if len(p) < 4:
            continue
        x, y = p[:, 0].astype(int), p[:, 1].astype(int)
        on = nd.binary_closing((ton[y, x] < grans) & dar[y, x], iterations=1)
        e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
        ut += [p[[i, j - 1]] for i, j in zip(e[::2], e[1::2], strict=True) if j - i > kortast]
    return ut


def rak(p, tol=0.35):
    """Färre punkter längs en linje (Douglas-Peucker)."""
    if len(p) < 3:
        return p
    a, b = p[0], p[-1]
    d = b - a
    l = np.hypot(*d)
    av = np.hypot(*(p - a).T) if l < 1e-6 else np.abs(d[0] * (p[:, 1] - a[1]) - d[1] * (p[:, 0] - a[0])) / l
    k = int(av.argmax())
    return p[[0, -1]] if av[k] < tol else np.vstack([rak(p[: k + 1], tol)[:-1], rak(p[k:], tol)])


def sida(bas: Path, rubrik: str) -> Page:
    a = np.asarray(Image.open(f"{bas}.png").convert("RGBA"))[..., 3] / 255
    box = rutan(a)
    k = min((E.width - 2 * MARG) / (box[2] - box[0]), (E.height - TOPP - 90) / (box[3] - box[1]))
    st = (round((box[2] - box[0]) * k), round((box[3] - box[1]) * k))
    im = oppna(f"{bas}.png", st, box)
    alfa = im[..., 3] > 0.5
    o = np.array([(E.width - st[0]) / 2, TOPP + (E.height - TOPP - 90 - st[1]) / 2])
    s = []
    for w, p in json.loads(Path(f"{bas}.json").read_text()):
        q = rak((np.array(p) - box[:2]) * k + o)
        if np.hypot(*np.diff(q, axis=0).T).sum() > 5:
            s.append(Stroke(q, width=w, layer="Konturer"))
    yttre = alfa ^ nd.binary_erosion(alfa, iterations=2)
    s += [Stroke(rak(p + o, 0.6), width=3.2, layer="Konturer") for p in kedjor(yttre, 40)]
    ton = nd.gaussian_filter(im[..., :3] @ [0.35, 0.5, 0.15], 4)
    inne = nd.binary_erosion(alfa, iterations=3)
    for vinkel, avst, grans in ((-52, 8.0, 0.23), (-52.01, 8.0, 0.13)):
        fas = 0 if grans > 0.2 else 4
        s += [Stroke(p + o, width=1.4, layer="Skuggor") for p in streck(ton, vinkel, avst, grans, inne, fas)]
    return med_rubrik(s, rubrik)


def foto(fil: Path, rubrik: str) -> Page:
    im = Image.open(fil).convert("RGB")
    k = (E.width - 2 * MARG) / im.width
    st = (round(im.width * k), round(im.height * k))
    g = np.asarray(im.convert("L").resize(st, Image.LANCZOS)).astype(float) / 255
    g = nd.gaussian_filter(g, 1.0)
    alla = np.ones(g.shape, bool)
    o = np.array([MARG, TOPP + 60.0])
    s = []
    for vinkel, avst, grans in ((-52, 6.5, 0.52), (38, 6.5, 0.33), (-8, 5.5, 0.18)):
        s += [Stroke(p + o, width=1.4, layer="Skuggor") for p in streck(g, vinkel, avst, grans, alla, kortast=3)]
    return med_rubrik(s, rubrik)


def med_rubrik(s, rubrik):
    x = (E.width - text_width(rubrik, 26)) / 2
    s += [Stroke(p, width=3.0, layer="Text") for p in text_paths(rubrik, (x, 110), 26)]
    return Page(E.width, E.height, s, ["Skuggor", "Konturer", "Text"])


def bild(p: Page) -> Image.Image:
    im = Image.new("L", (p.width * 2, p.height * 2), 255)
    d = ImageDraw.Draw(im)
    for s in p.strokes:
        d.line([tuple(q) for q in (s.points[:, :2] * 2).tolist()], fill=0, width=max(1, round(float(np.mean(s.width)) * 2)))
    return im.resize((p.width, p.height), Image.LANCZOS)


if __name__ == "__main__":
    ut, namn = Path(sys.argv[1]), sys.argv[2]
    sidor = []
    for a in sys.argv[3:]:
        f, rubrik = a.split("=")
        sidor.append((foto if f.endswith(".jpg") else sida)(Path(f), rubrik))
    u = UuidFactory(None)
    au = u()
    write_rmdoc(ut, namn, [RmdocPage(write_page(p, E, au), None, p.layers) for p in sidor], [str(u()) for _ in sidor], au, E, str(u()))
    for i, p in enumerate(sidor):
        bild(p).save(ut.with_name(f"{ut.stem}-{i + 1}.png"))
        print(i + 1, len(p.strokes), "streck", sum(len(s.points) for s in p.strokes), "punkter")
