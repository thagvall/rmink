"""The Hegwaldr mark on what rmink makes.

rmink is a product of Hegwaldr, and its pages carry the single-colour logo: the
shield alone in a page's footer, the shield with the wordmark on a cover and in
a drawing's title block. A page that is the user's own content carries none.

The two SVG files are copies from github.com/thagvall/hegwaldr, ``brand/logos``
at commit 24836af. Their text is outlined, so they need no font.
"""

from __future__ import annotations

from functools import cache
from importlib import resources

import numpy as np
import pymupdf

from rmink.geometry.hatch import hatch_polygons

LEAD = "rmink av"  # the words before the logo: rmink is a product of Hegwaldr
_BASELINE = 58 / 96  # of the lockup's height, where its wordmark stands
BLACK = (0.0, 0.0, 0.0)
LEFT = 42.0  # pt from the left edge to the mini shield: clear of the tablet's toolbar
MINI = 16.0  # pt, the shield in the bottom left corner of a page after the first
SEA = (0x1F / 255, 0x4E / 255, 0x8C / 255)  # havsblå, on light paper off the tablet

_FILES = {"mark": "hegwaldr-mark.svg", "lockup": "hegwaldr-lockup.svg"}
ASPECT = {"mark": 60 / 86, "lockup": 360 / 96}  # width over height


def svg(kind: str = "mark", color: str = "currentColor") -> str:
    """The logo's SVG source, in ``color`` (any CSS colour)."""
    text = resources.files("rmink.brand").joinpath(_FILES[kind]).read_text("utf-8")
    return text.replace("currentColor", color)


@cache
def _pdf(kind: str, color: tuple[float, float, float]) -> bytes:
    rgb = "#" + "".join(f"{round(c * 255):02x}" for c in color)
    with pymupdf.open(stream=svg(kind, rgb).encode(), filetype="svg") as doc:
        return doc.convert_to_pdf()


def width(kind: str, height: float) -> float:
    return height * ASPECT[kind]


def stamp(
    page: pymupdf.Page,
    x: float,
    y: float,
    height: float,
    kind: str = "mark",
    color: tuple[float, float, float] = BLACK,
    oc: int = 0,
    align: str = "left",
) -> pymupdf.Rect:
    """Draw the logo as vector art, ``height`` tall with its top at ``y`` and
    its left (or, with ``align="right"``, its right) edge at ``x``."""
    w = width(kind, height)
    x0 = x - w if align == "right" else x
    rect = pymupdf.Rect(x0, y, x0 + w, y + height)
    with pymupdf.open(stream=_pdf(kind, color), filetype="pdf") as src:
        page.show_pdf_page(rect, src, 0, oc=oc)
    return rect


def signed(
    page: pymupdf.Page,
    x: float,
    y: float,
    height: float,
    color: tuple[float, float, float] = BLACK,
    oc: int = 0,
    align: str = "left",
) -> pymupdf.Rect:
    """The signature on one line: "rmink av" and then the whole logo, ``height``
    tall with its top at ``y``. The words stand on the wordmark's baseline."""
    size = 0.5 * height
    gap = 0.3 * height
    words = _font().text_length(LEAD, size)
    total = words + gap + width("lockup", height)
    x0 = x - total if align == "right" else x
    page.insert_text((x0, y + _BASELINE * height), LEAD, fontsize=size, color=color, oc=oc)
    logo = stamp(page, x0 + words + gap, y, height, "lockup", color, oc)
    return pymupdf.Rect(x0, y, logo.x1, logo.y1)


@cache
def _font() -> pymupdf.Font:
    return pymupdf.Font("helv")


# --- the shield in pen strokes ----------------------------------------------

_FRAME = [
    [(32, 2), (60, 16), (60, 46), (55, 66), (32, 84), (9, 66), (4, 46), (4, 16)],
    [(32, 7.03), (8.5, 18.78), (8.5, 45.45), (12.99, 63.41), (32, 78.29), (51.01, 63.41),
     (55.5, 45.45), (55.5, 18.78)],
]  # fmt: skip
_HW = [
    (15, 19), (18, 13), (6, 13), (9, 19), (9, 61), (6, 67), (18, 67), (15, 61), (15, 49.37),
    (32, 37.37), (49, 49.37), (49, 61), (46, 67), (58, 67), (55, 61), (55, 19), (58, 13),
    (46, 13), (49, 19), (49, 42.63), (32, 30.63), (15, 42.63),
]  # fmt: skip
_EYES = [(25, 26), (39, 26)]
_SMILE = [(26, 53), (32, 58), (39, 51)]
_INNER = (np.array([10.24, 12.8]), 0.68)  # the monogram's place inside the shield


def _closed(points) -> np.ndarray:
    p = np.asarray(points, dtype=float)
    return np.vstack([p, p[:1]])


def mark_paths(at: tuple[float, float], height: float, pen: float = 1.5) -> list[np.ndarray]:
    """The shield as polylines for a pen ``pen`` wide, ``height`` tall with its
    top left corner at ``at``. Strokes have no fill, so the filled parts are
    outlined and hatched close enough to read as solid."""
    k = height / 86.0
    origin = np.asarray(at, dtype=float) - np.array([2.0, 0.0]) * k
    shift, scale = _INNER

    def inner(points) -> np.ndarray:
        return (np.asarray(points, dtype=float) * scale + shift) * k + origin

    frame = [_closed(r) * k + origin for r in _FRAME]
    letters = _closed(inner(_HW))
    turn = np.linspace(0, 2 * np.pi, 13)
    r = 3.2 * scale * k
    eyes = [inner([c]) + r * np.column_stack([np.cos(turn), np.sin(turn)]) for c in _EYES]
    smile = inner(_SMILE)
    half = np.array([0.0, 1.75 * scale * k - pen / 2])
    smiles = [smile] if half[1] <= 0 else [smile - half, smile, smile + half]
    step = pen * 0.8
    fill = hatch_polygons(frame, step) + hatch_polygons([letters], step)
    for eye in eyes:
        fill += hatch_polygons([eye], step)
    return frame + [letters] + eyes + smiles + fill
