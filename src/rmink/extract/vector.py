"""Vector shapes (from SVG or PDF) to strokes."""

from __future__ import annotations

import numpy as np

from rmink.color.palette import is_background, nearest
from rmink.devices import DeviceProfile, PaletteEntry
from rmink.geometry.hatch import hatch_polygons
from rmink.geometry.simplify import rdp
from rmink.geometry.transform import Placement
from rmink.ingest import VectorSource
from rmink.model import Stroke
from rmink.options import ConvertOptions, FillMode

_MIN_WIDTH = 1.0
_MAX_WIDTH = 40.0


def _signed_area(ring: np.ndarray) -> float:
    x, y = ring[:, 0], ring[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _perimeter(ring: np.ndarray) -> float:
    return float(np.sum(np.hypot(*np.diff(ring, axis=0).T)))


def _inside(points: np.ndarray, rings: list[np.ndarray]) -> np.ndarray:
    """Which of ``points`` lie inside ``rings``, by the even-odd rule."""
    x, y = points[:, 0][:, None], points[:, 1][:, None]
    crossings = np.zeros(len(points), dtype=int)
    for ring in rings:
        x0, y0, x1, y1 = ring[:-1, 0], ring[:-1, 1], ring[1:, 0], ring[1:, 1]
        spans = (y0 <= y) != (y1 <= y)
        with np.errstate(divide="ignore", invalid="ignore"):
            at = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
        crossings += np.sum(spans & (at > x), axis=1)
    return crossings % 2 == 1


def _closed(rings: list[np.ndarray]) -> list[np.ndarray]:
    closed = [np.vstack([r, r[:1]]) if not np.allclose(r[0], r[-1]) else r for r in rings]
    return [r for r in closed if len(r) >= 3]


def extract_vector(
    src: VectorSource,
    placement: Placement,
    device: DeviceProfile,
    palette: tuple[PaletteEntry, ...],
    opts: ConvertOptions,
) -> list[Stroke]:
    strokes: list[Stroke] = []
    pen = opts.pen.pen

    def make(points: np.ndarray, width: float, entry: PaletteEntry) -> None:
        pts = rdp(points, opts.simplify)
        if len(pts) >= 2 or (len(pts) == 1 and width >= 2):
            strokes.append(Stroke(pts, width=width, pen=pen, color=entry.color))

    placed = [[placement.apply(p) for p in shape.subpaths] for shape in src.shapes]
    # A shape in the paper's colour is not drawn, but what it covers must not be filled:
    # a logo's white field lies on top of its coloured shield.
    covers = [
        (i, _closed(rings))
        for i, (shape, rings) in enumerate(zip(src.shapes, placed, strict=True))
        if shape.fill is not None and is_background(shape.fill)
    ]

    for index, (shape, rings) in enumerate(zip(src.shapes, placed, strict=True)):
        if shape.fill is not None and opts.fill != FillMode.none and not is_background(shape.fill):
            entry = nearest(shape.fill, palette)
            closed = _closed(rings)
            for r in closed:
                make(r, opts.width, entry)
            if opts.fill == FillMode.hatch and closed:
                area = abs(sum(_signed_area(r) for r in closed))
                perimeter = sum(_perimeter(r) for r in closed)
                # area / (perimeter / 2) approximates the shape's thickness.
                thickness = 2 * area / perimeter if perimeter else 0.0
                if thickness > 1.2 * opts.width:
                    spacing = opts.width * 0.9
                    # Later paper-coloured shapes that lie wholly inside this one are holes in it
                    holes = [
                        r
                        for i, cover in covers
                        if i > index
                        for r in cover
                        if _inside(r, closed).all()
                    ]
                    for seg in hatch_polygons(closed + holes, spacing):
                        make(seg, opts.width, entry)

        if shape.stroke is not None and not is_background(shape.stroke):
            entry = nearest(shape.stroke, palette)
            width = float(np.clip(shape.stroke_width * placement.scale, _MIN_WIDTH, _MAX_WIDTH))
            for r in rings:
                make(r, width, entry)

    return strokes
