"""Try the reading without a tablet: draw known values as ink and read them back.

:func:`ink_for` makes the strokes a careful hand would draw for a set of
values, :func:`notebook` packs them as the tablet syncs them, and :func:`run`
does it for every method in the catalogue.
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf

from rmink.devices import DeviceProfile, get_device
from rmink.forms import catalog
from rmink.forms.build import build_pdf
from rmink.forms.model import GOAL, NOW, Block, Form, Zone
from rmink.forms.read import read_form
from rmink.model import Page, Stroke
from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
from rmink.writer.rm_v6 import write_page


def cross(at, k: float, r: float = 4.0) -> list[Stroke]:
    x, y = at[0] * k, at[1] * k
    r *= k
    return [
        Stroke(np.linspace((x - r, y - r), (x + r, y + r), 10)),
        Stroke(np.linspace((x + r, y - r), (x - r, y + r), 10)),
    ]


def ring(at, k: float, r: float = 5.0) -> list[Stroke]:
    turn = np.linspace(0, 2 * math.pi, 40)
    return [Stroke(np.column_stack([at[0] + r * np.cos(turn), at[1] + r * np.sin(turn)]) * k)]


def line(a, b, k: float, bend: float = 0.0) -> list[Stroke]:
    t = np.linspace(0, 1, 30)
    pts = np.outer(1 - t, a) + np.outer(t, b)
    pts[:, 1] += bend * np.sin(t * math.pi)
    return [Stroke(pts * k)]


def _middle(rect) -> tuple[float, float]:
    return (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2


def _on_axis(zone: Zone, value: float) -> tuple[float, float]:
    t = zone.scale.position(value)
    return (zone.a[0] + t * (zone.b[0] - zone.a[0]), zone.a[1] + t * (zone.b[1] - zone.a[1]))


def _strokes(block: Block, zone: Zone, key: str, value: Any, k: float) -> list[Stroke]:
    if zone.kind == "choice":
        if block.kind == "alloc":
            boxes = zone.boxes[: round(value / block.geometry["each"])]
        else:
            wanted = value if isinstance(value, list) else [value]
            boxes = [b for b in zone.boxes if b.text in wanted]
        return [s for b in boxes for s in cross(_middle(b.rect), k)]
    if zone.kind == "steps":
        return (ring if key == GOAL else cross)(_middle(zone.boxes[int(value) - 1].rect), k)
    if zone.kind == "axis":
        return (ring if key == GOAL else cross)(_on_axis(zone, value), k)
    if zone.kind == "anchor":
        x0, y0, x1, y1 = block.geometry["area"]
        top = block.geometry["max"]
        end = (x0 + value[0] / top * (x1 - x0), y1 - value[1] / top * (y1 - y0))
        return line(zone.a, end, k, bend=6.0)
    if zone.kind == "lane":
        return line(_on_axis(zone, value[0]), _on_axis(zone, value[1]), k)
    return []


def ink_for(form: Form, values: dict[str, Any], device: DeviceProfile) -> dict[int, list[Stroke]]:
    """Strokes by PDF page that mark ``values`` on a form that is laid out."""
    k = device.dpi / 72
    zones = {z.id: (b, z) for b in form.blocks() for z in b.zones}
    pages: dict[int, list[Stroke]] = {}
    for value_id, value in values.items():
        key = ""
        if value_id not in zones:
            value_id, _, key = value_id.rpartition(":")
        if value_id not in zones or key not in ("", NOW, GOAL):
            raise KeyError(f"Det finns ingen plats att markera {value_id!r}")
        block, zone = zones[value_id]
        pages.setdefault(block.page, []).extend(_strokes(block, zone, key, value, k))
    return pages


def notebook(pdf: bytes, strokes: dict[int, list[Stroke]], device: DeviceProfile) -> bytes:
    """The form with ink on it, as the tablet hands it back."""
    count = pymupdf.open(stream=pdf, filetype="pdf").page_count
    uuids = UuidFactory(1)
    author = uuids()
    pages = []
    for n in range(count):
        ink = strokes.get(n, [])
        page = Page(device.width, device.height, ink, ["Layer 1"])
        pages.append(RmdocPage(write_page(page, device, author) if ink else b"", None, page.layers))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "form.rmdoc"
        ids = [str(uuids()) for _ in pages]
        write_rmdoc(path, "Form", pages, ids, author, device, str(uuids()), now_ms=0, pdf=pdf)
        return path.read_bytes()


def same(wanted: Any, got: Any) -> bool:
    if isinstance(wanted, int | float) and isinstance(got, int | float):
        return abs(wanted - got) <= max(0.051, 0.02 * abs(wanted))
    if isinstance(wanted, list) and isinstance(got, list) and len(wanted) == len(got):
        return all(same(w, g) for w, g in zip(wanted, got, strict=True))
    return wanted == got


def run(device: str = "rm2") -> list[tuple[str, Any, Any, bool]]:
    """(id, drawn, read, same) for the catalogue's example values, drawn on
    its empty copies."""
    profile = get_device(device)
    form = catalog.catalogue()
    pdf = build_pdf(form, profile)
    write = {z.id for z in form.zones() if z.kind == "write"}
    wanted = {
        k.replace("-ex:", ":", 1): v
        for k, v in form.values.items()
        if k.replace("-ex:", ":", 1) not in write
    }
    reading = read_form(notebook(pdf, ink_for(form, wanted, profile), profile))
    return [
        (k, v, reading.values.get(k), same(v, reading.values.get(k))) for k, v in wanted.items()
    ]
