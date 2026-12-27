"""r02 of the film: the three questions of r01 answered (examples), drawn in by rmink.

Usage: python promo/bastu-3d-video/svar.py tolkning.json
"""

import sys
from pathlib import Path

from rmink.devices import get_device
from rmink.drawing import workflow
from rmink.drawing.model import Drawing
from rmink.drawing.store import MemoryStore
from rmink.ingest.rm import read_rmdoc
from rmink.render.preview import render_lines
from rmink.writer.rm_v6 import page_lines

dev = get_device("rm2")
out = Path(__file__).resolve().parent.parent / "out/bastu-3d"
d = Drawing.model_validate_json(Path(sys.argv[1]).read_text())
v = d.find("v1").points
sx = 3000 / (v[1][0] - v[0][0])
sy = 2000 / (v[1][1] - v[0][1])
d.find("f1").size = 1200 / sy
door = d.find("d1")
hinge = door.at[0] + door.size / 2
door.size = 800 / sx
door.at = (hinge - door.size / 2, v[1][1] + door.size / 2)
d.build.measured = "inside"
# As the list says: "Trähus", "Trälavar", "Glasdörr"
d.build.materials = {"v1": "Trä", "ovre": "Trä", "undre": "Trä", "d1": "Glas"}
d.revision = 2
for a in d.annotations:
    a.status = "accepted"
d.log = [
    "R1: BASTU 3 x 2 m RITAD FRÅN HANDRITNINGEN.",
    "R2: SVAR 1: FÖNSTRET ÄR 1200 mm BRETT.",
    "R2: SVAR 2: GLASDÖRREN ÄR 800 mm BRED.",
    "R2: SVAR 3: 3 x 2 m ÄR INVÄNDIGA MÅTT.",
]
rev = workflow.build_revision(d, out / "r02.rmdoc", store=MemoryStore())
doc = read_rmdoc(out / "r02.rmdoc", dev)
pg = doc.pages[0]
render_lines(page_lines(pg, dev), dev, pg.height).convert("RGB").save(out / "r02-p1.png")
(out / "r02.json").write_text(rev.drawing.model_dump_json())
