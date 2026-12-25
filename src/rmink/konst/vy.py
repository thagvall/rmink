"""One view of a model as strokes on the layers Konturer, Skuggor and Hjälplinjer."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from rmscene.scene_items import Pen
from scipy import ndimage

from ..extract.centerline import centerline_strokes
from ..extract.shade import shade
from ..geometry.simplify import rdp
from ..model import Stroke
from ..options import Shading
from . import har as hair
from . import linjer
from .kamera import Kamera
from .modell import Modell
from .raster import depth_picture, in_front

KONTUR = "Konturer"
SKUGGA = "Skuggor"
HJALP = "Hjälplinjer"
HAR = "Hår"  # only in the views of a model that has hair
LAYERS = [SKUGGA, KONTUR, HJALP]  # bottom first

LIGHT = np.array([-0.55, 0.6, 0.58])  # towards the light, in the eye's frame: up to the left
LIGHT = LIGHT / np.linalg.norm(LIGHT)


class Stil(StrEnum):
    kontur = "kontur"
    skraffering = "skraffering"
    blyerts = "blyerts"
    formlinjer = "formlinjer"


@dataclass
class Ruta:
    """A square on the page, in device px."""

    x: float
    y: float
    size: float


def _runs(visible: np.ndarray, closed: bool) -> list[tuple[int, int]]:
    """Index ranges of the visible stretches, short gaps and specks evened out."""
    mode = "wrap" if closed else "nearest"
    v = ndimage.median_filter(visible.astype(np.uint8), size=5, mode=mode)
    v = ndimage.binary_closing(np.pad(v, 4, mode="edge"), np.ones(7))[4:-4].astype(np.uint8)
    d = np.diff(np.concatenate([[0], v, [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1), strict=True))


class Vy:
    """The model seen by ``kamera`` in a picture of ``size`` px: the depth and
    the light are worked out once, then any chain of points in space can be
    turned into its visible pieces."""

    def __init__(self, modell: Modell, kamera: Kamera, size: int):
        self.modell, self.kamera, self.size = modell, kamera, size
        mesh = modell.mesh
        self.seen = kamera.see(mesh.points)
        self.xy = kamera.project(self.seen, size)
        self.lit = kamera.turn(mesh.normals) @ LIGHT
        self.zbuf, self.light = depth_picture(
            self.xy, self.seen[:, 2], mesh.faces, (size, size), self.lit
        )
        self.slack = 0.004 * modell.radie  # of the whole model, also in a close view
        if kamera.avstand is None:
            direction = np.array([0.0, 0.0, 1.0]) @ kamera.rotation
            self.towards_eye = np.broadcast_to(direction, mesh.points.shape)
        else:
            eye = (
                np.asarray(kamera.mitt)
                + np.array([0.0, 0.0, kamera.avstand * kamera.radie]) @ kamera.rotation
            )
            self.towards_eye = eye - mesh.points

    def pieces(
        self, chains: list[np.ndarray], shortest: float = 6.0, slack: float | None = None
    ) -> list[np.ndarray]:
        """The visible pieces of chains of points in space, as ``(n, 3)``
        arrays of x, y in the picture and how lit the surface is there.
        ``slack`` is how far behind the surface a point may lie and be seen."""
        slack = self.slack if slack is None else slack
        out = []
        frame = self.size
        for points in chains:
            if len(points) < 2:
                continue
            if self.modell.snitt is not None:
                normal, level = self.modell.snitt
                points = points[points @ normal >= level - 1e-6]
                if len(points) < 2:
                    continue
            seen = self.kamera.see(points)
            xy = self.kamera.project(seen, frame)
            visible = in_front(xy, seen[:, 2], self.zbuf, slack)
            visible &= (xy >= 0).all(1) & (xy <= frame).all(1)
            closed = bool(np.allclose(points[0], points[-1]))
            for a, b in _runs(visible, closed):
                piece = xy[a:b]
                if b - a < 2 or np.linalg.norm(np.diff(piece, axis=0), axis=1).sum() < shortest:
                    continue
                _, near = self.modell.tree.query(points[a:b])
                out.append(np.column_stack([piece, self.lit[near]]))
        return out

    def edges(self, sharp: float) -> list[np.ndarray]:
        """The edges between the planes of a model built of planes: the middle
        of the bands where the surface bends sharply, traced in the picture."""
        _, bend = depth_picture(
            self.xy,
            self.seen[:, 2],
            self.modell.mesh.faces,
            (self.size, self.size),
            self.modell.bend,
        )
        bend = ndimage.gaussian_filter(np.minimum(bend, 4 * sharp), 1.0)
        # an edge stands out from what is around it; a rounded part (a nose) does not
        around = ndimage.gaussian_filter(bend, 0.012 * self.size)
        mask = ndimage.binary_opening((bend - around > 0.45 * sharp) & (bend > sharp))
        # the outline is drawn already: leave a margin inside it
        mask &= ndimage.binary_erosion(np.isfinite(self.zbuf), iterations=4)
        lines = centerline_strokes(mask, 0.8, min_length_px=0.03 * self.size)
        return [points for points, _ in lines if len(points) >= 2]

    def tone(self) -> np.ndarray:
        """0 in the light, darker in the shadow and darkest where a shadow is
        cast or the form has just turned from the light."""
        covered = np.isfinite(self.zbuf)
        k = self.size / (2.0 * self.kamera.radie)
        py, px = np.nonzero(covered)
        z = self.zbuf[py, px]
        s = 1.0
        if self.kamera.avstand is not None:
            d = self.kamera.avstand * self.kamera.radie
            s = d / (d - z)
        here = np.column_stack(
            [(px + 0.5 - self.size / 2) / (k * s), -(py + 0.5 - self.size / 2) / (k * s), z]
        )
        # the same model seen from the light: what is nearer the light casts the shadow
        up = np.cross(LIGHT, [1.0, 0.0, 0.0])
        up /= np.linalg.norm(up)
        frame = np.stack([np.cross(up, LIGHT), up, LIGHT])
        # the whole model, also when the view is of a part of it
        span = max(self.size, 900)
        whole = self.modell.radie
        middle = self.kamera.see(np.asarray(self.modell.mitt)[None, :])[0] @ frame.T
        kl = span / (2.0 * whole)

        def from_light(points):
            p = points @ frame.T - middle
            return np.column_stack([span / 2 + p[:, 0] * kl, span / 2 - p[:, 1] * kl]), p[:, 2]

        lxy, lz = from_light(self.seen)
        lbuf, _ = depth_picture(lxy, lz, self.modell.mesh.faces, (span, span))
        hxy, hz = from_light(here)
        cast = ~in_front(hxy, hz, lbuf, 0.025 * whole)
        lit = self.light[py, px]
        level = np.where(lit < 0.05, 0.22, 0.0)
        level = np.where((lit < 0.0) & (lit > -0.4), 0.4, level)  # the core, by the turn
        level = np.where(cast & (lit > 0.05), 0.4, level)
        mesh = self.modell.mesh
        if hair.GROUP in mesh.names:  # hair is darker than skin, also in the light
            of_hair = np.zeros(len(mesh.points))
            of_hair[mesh.faces[mesh.part(hair.GROUP)]] = 1.0
            _, hairy = depth_picture(self.xy, self.seen[:, 2], mesh.faces, self.zbuf.shape, of_hair)
            level = np.maximum(level, np.where(hairy[py, px] > 0.5, 0.16, 0.0))
        tone = np.zeros_like(self.zbuf)
        tone[py, px] = level
        tone = ndimage.gaussian_filter(tone, 1.5)
        return np.where(covered, tone, 0.0)


def _plane(snitt):
    return snitt[0], [snitt[1]]


def hatch(mask: np.ndarray, spacing: float, angle: float, phase: float = 0.0) -> list[np.ndarray]:
    """Straight parallel lines across ``mask``, ``spacing`` px apart, each
    stretch a line of its own; ``phase`` shifts them by a share of the spacing."""
    h, w = mask.shape
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    reach = float(np.hypot(w, h))
    u = np.arange(-reach, reach, 1.0)
    out = []
    for v in np.arange(-reach + phase * spacing, reach, spacing):
        x, y = w / 2 + u * c - v * s, h / 2 + u * s + v * c
        inside = (x >= 0) & (x < w) & (y >= 0) & (y < h)
        hit = np.zeros(len(u), dtype=bool)
        hit[inside] = mask[y[inside].astype(int), x[inside].astype(int)]
        d = np.diff(np.concatenate([[0], hit.astype(np.int8), [0]]))
        for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1) - 1, strict=True):
            if b - a >= spacing / 2:
                out.append(np.array([[x[a], y[a]], [x[b], y[b]]]))
    return out


def _stroke(piece, ruta, layer, width, weight=0.0, pen=Pen.FINELINER_2, tol=0.35):
    keep = rdp(piece[:, :2], tol)
    if len(keep) < 2:
        return None
    widths = None
    if weight:
        # heavier where the form is turned from the light
        idx = np.linalg.norm(piece[:, None, :2] - keep[None, :, :], axis=2).argmin(0)
        dark = np.clip(0.5 - piece[idx, 2], 0.0, 1.0)
        widths = width * (1.0 + weight * (dark - 0.3))
    return Stroke(keep + [ruta.x, ruta.y], width=width, widths=widths, pen=pen, layer=layer)


def draw(
    modell: Modell,
    kamera: Kamera,
    ruta: Ruta,
    stil: Stil = Stil.skraffering,
    width: float = 2.0,
    skugga: float = 0.6,
    pen: Pen = Pen.FINELINER_2,
    hjalp: bool = True,
    harstreck: int = 420,
) -> list[Stroke]:
    """The strokes of one view. ``skugga`` is how dense the shading is,
    ``harstreck`` how many hairs are drawn on a head of hair."""
    size = int(round(ruta.size))
    vy = Vy(modell, kamera, size)
    mesh = modell.mesh
    strokes: list[Stroke] = []

    def add(chains, layer, w, weight=0.0, shortest=6.0, p=pen, slack=None):
        for piece in vy.pieces(chains, shortest, slack):
            s = _stroke(piece, ruta, layer, w, weight, p)
            if s is not None:
                strokes.append(s)

    outline = linjer.contours(mesh, vy.towards_eye, modell.drawn)
    outline += linjer.open_edges(mesh, modell.drawn)
    if modell.snitt is not None:
        rims = [c for c in linjer.sections(mesh, *_plane(modell.snitt)) if len(c) > 3]
        outline += [max(rims, key=len)] if rims else []
    add(outline, KONTUR, width, weight=0.5)
    if modell.plan:
        for points in vy.edges(modell.plan):
            strokes.append(Stroke(points + [ruta.x, ruta.y], width=width * 0.65, layer=KONTUR))
    if modell.antydda:
        inner = linjer.suggestive(
            mesh, vy.towards_eye, modell.shape, strength=modell.antydda, faces=modell.skin
        )
        add(inner, KONTUR, width * 0.65, shortest=0.03 * size)

    if modell.har is not None:
        har = modell.har
        add(list(har.of(*hair.MARKED)), KONTUR, width * 0.65, slack=0.006)
        zoom = min(1.0, 0.35 * modell.radie / kamera.radie + 0.15)  # fewer in a small picture
        fine = har.of(*hair.FINE)
        add(hair.some(fine, int(len(fine) * 0.1 * zoom)), HAR, width * 0.5, shortest=3.0,
            slack=0.004)  # fmt: skip
        outer = har.outer
        if len(outer):
            reach = 4.0 * hair.cell_of(outer)
            add(hair.some(outer, int(harstreck * zoom)), HAR, width * 0.5,
                shortest=0.02 * size, slack=reach)  # fmt: skip

    if stil in (Stil.skraffering, Stil.blyerts) and skugga > 0:
        tone = vy.tone()
        if stil == Stil.skraffering:
            spacing = 7.0 * width / skugga
            for threshold, phase in ((0.12, 0.0), (0.3, 0.5)):
                for line in hatch(tone > threshold, spacing, 50.0, phase):
                    strokes.append(
                        Stroke(line + [ruta.x, ruta.y], width=width * 0.55, layer=SKUGGA)
                    )
        result = shade(tone, Shading.pencil, 1.0, width * 0.6, skugga, 40_000)
        for path in result.paths if stil == Stil.blyerts else []:
            strokes.append(
                Stroke(
                    path.points + [ruta.x, ruta.y],
                    width=path.width,
                    widths=path.widths,
                    pressures=path.pressures,
                    pen=result.pen or Pen.FINELINER_2,
                    layer=SKUGGA,
                )
            )
    elif stil == Stil.formlinjer and skugga > 0:
        tone = vy.tone()
        step = modell.radie / (16.0 * skugga)
        low, high = mesh.points[:, 1].min(), mesh.points[:, 1].max()
        cuts = linjer.sections(mesh, [0, 1, 0], np.arange(low + step / 2, high, step))
        for piece in vy.pieces(cuts, 0.03 * size):
            px = np.clip(piece[:, :2].astype(int), 0, size - 1)
            dark = tone[px[:, 1], px[:, 0]] > 0.12
            for a, b in _runs(dark, False):
                s = _stroke(piece[a:b], ruta, SKUGGA, width * 0.6) if b - a > 2 else None
                if s is not None:
                    strokes.append(s)

    if hjalp:
        for name, level in modell.hjalplinjer.items():
            normal = [1, 0, 0] if name == "mitt" else [0, 1, 0]
            add(linjer.sections(mesh, normal, [level]), HJALP, width * 0.6, shortest=0.05 * size)
    return strokes
