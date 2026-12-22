"""A depth picture of a mesh, in numpy."""

from __future__ import annotations

import numpy as np

_CHUNK = 3_000_000  # samples tested at a time


def _edge(p, q, x, y):
    """Which side of the line p-q each sample is on, times the line's length."""
    return (q[:, 0, None, None] - p[:, 0, None, None]) * (y - p[:, 1, None, None]) - (
        q[:, 1, None, None] - p[:, 1, None, None]
    ) * (x - p[:, 0, None, None])


def depth_picture(
    xy: np.ndarray,
    depth: np.ndarray,
    faces: np.ndarray,
    size: tuple[int, int],
    value: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray | None]:
    """The largest ``depth`` (nearest the eye) of the triangles over each
    pixel of a ``(width, height)`` picture, -inf where there is none, and
    ``value`` (one per point) carried along from the nearest triangle."""
    w, h = size
    zbuf = np.full(w * h, -np.inf)
    tri = xy[faces]
    lo = np.ceil(tri.min(1) - 0.5).astype(np.int64)
    hi = np.floor(tri.max(1) - 0.5).astype(np.int64)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [w - 1, h - 1])
    span = (hi - lo + 1).max(1)
    kept: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    k = 1
    while (span >= k).any():
        chosen = np.flatnonzero((span >= k) & (span < 2 * k) if k > 1 else span == 1)
        cell = 2 * k - 1 if k > 1 else 1
        step = max(1, _CHUNK // (cell * cell))
        for start in range(0, len(chosen), step):
            part = chosen[start : start + step]
            f = faces[part]
            a, b, c = xy[f[:, 0]], xy[f[:, 1]], xy[f[:, 2]]
            area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (
                c[:, 0] - a[:, 0]
            )
            ok = np.abs(area) > 1e-12
            off = np.arange(cell)
            px = lo[part, 0][:, None, None] + off[None, None, :]
            py = lo[part, 1][:, None, None] + off[None, :, None]
            x, y = px + 0.5, py + 0.5

            inv = np.where(ok, 1.0 / np.where(ok, area, 1.0), 0.0)[:, None, None]
            w0, w1, w2 = _edge(b, c, x, y) * inv, _edge(c, a, x, y) * inv, _edge(a, b, x, y) * inv
            inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9) & ok[:, None, None]
            inside &= (px <= hi[part, 0][:, None, None]) & (py <= hi[part, 1][:, None, None])
            if not inside.any():
                continue
            za, zb, zc = (depth[f[:, i]][:, None, None] for i in range(3))
            z = (w0 * za + w1 * zb + w2 * zc)[inside]
            idx = (py * w + px)[inside]
            np.maximum.at(zbuf, idx, z)
            if value is not None:
                va, vb, vc = (value[f[:, i]][:, None, None] for i in range(3))
                kept.append((idx, z, (w0 * va + w1 * vb + w2 * vc)[inside]))
        k *= 2
    carried = None
    if value is not None:
        carried = np.zeros(w * h)
        for idx, z, val in kept:
            win = z >= zbuf[idx] - 1e-12
            carried[idx[win]] = val[win]
        carried = carried.reshape(h, w)
    return zbuf.reshape(h, w), carried


def in_front(xy: np.ndarray, depth: np.ndarray, zbuf: np.ndarray, slack: float) -> np.ndarray:
    """True for the points that nothing covers: the surface around the point's
    pixel is not nearer the eye than the point by more than ``slack``."""
    h, w = zbuf.shape
    px = np.floor(xy[:, 0]).astype(np.int64)
    py = np.floor(xy[:, 1]).astype(np.int64)
    far = np.full(len(xy), np.inf)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            x, y = px + dx, py + dy
            inside = (x >= 0) & (x < w) & (y >= 0) & (y < h)
            z = np.full(len(xy), -np.inf)
            z[inside] = zbuf[y[inside], x[inside]]
            far = np.minimum(far, z)
    return far <= depth + slack
