"""What the film shows: the strokes of a hand drawing, and its r01 with the questions, made by rmink.

Usage: python promo/bastu-3d-video/pages.py HANDRITNING.rmdoc tolkning.json [OUT_DIR]
"""

import json
import sys
from pathlib import Path

import numpy as np

from rmink.devices import get_device
from rmink.drawing import workflow
from rmink.drawing.model import Drawing
from rmink.drawing.store import MemoryStore
from rmink.ingest.rm import read_rmdoc
from rmink.render.preview import render_lines
from rmink.writer.rm_v6 import page_lines

dev = get_device("rm2")
out = (
    Path(sys.argv[3])
    if len(sys.argv) > 3
    else Path(__file__).resolve().parent.parent / "out/bastu-3d"
)
out.mkdir(parents=True, exist_ok=True)
page = read_rmdoc(Path(sys.argv[1]), dev).pages[0]
rows = []
for s in page.strokes:
    p = np.asarray(s.points)[:, :2]
    keep = [0]
    for i in range(1, len(p)):
        if np.hypot(*(p[i] - p[keep[-1]])) > 2.2 or i == len(p) - 1:
            keep.append(i)
    rows.append([[round(float(a), 1), round(float(b), 1)] for a, b in p[keep]])
(out / "r00.json").write_text(json.dumps(rows))
d = Drawing.model_validate_json(Path(sys.argv[2]).read_text())
rev = workflow.build_revision(d, out / "r01.rmdoc", store=MemoryStore())
doc = read_rmdoc(out / "r01.rmdoc", dev)
for i, pg in enumerate(doc.pages, 1):
    img = render_lines(page_lines(pg, dev), dev, pg.height)
    img.convert("RGB").save(out / f"r01-p{i}.png")
    print(i, img.size)
