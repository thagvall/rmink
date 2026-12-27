"""r02 and r03 of the film: the three questions of r01 answered (examples) and the wall's
build-up asked (r02), then alternative B chosen (r03), all drawn by rmink.

Usage: python promo/bastu-3d-video/svar.py tolkning.json
"""

import sys
from pathlib import Path

from rmink.devices import get_device
from rmink.drawing import workflow
from rmink.drawing.model import Annotation, Drawing, Element
from rmink.drawing.solid import layers_of, wall_question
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
ask = wall_question(d)
d.alternatives = [ask]
d.annotations.append(
    Annotation(
        id="a4",
        kind="note",
        targets=["v1"],
        text="VÄLJ YTTERVÄGG A/B/C/D (SIDAN ALTERNATIV).",
        revision=2,
    )
)


def pages(d: Drawing) -> Drawing:
    name = f"r{d.revision:02d}"
    rev = workflow.build_revision(d, out / f"{name}.rmdoc", store=MemoryStore())
    for i, pg in enumerate(read_rmdoc(out / f"{name}.rmdoc", dev).pages, 1):
        image = render_lines(page_lines(pg, dev), dev, pg.height)
        image.convert("RGB").save(out / f"{name}-p{i}.png")
        print(name, i, image.size)
    (out / f"{name}.json").write_text(rev.drawing.model_dump_json())
    return rev.drawing


d = pages(d)
# The answer: B, with its layers written on the drawing
d.revision = 3
d.alternatives = [ask.model_copy(update={"chosen": "B"})]
d.annotations[-1].status = "accepted"
d.log.append("R3: YTTERVÄGG B VALD, 180 mm.")
rows = ["YTTERVÄGG B, 180 mm, UTIFRÅN:"]
for k, x in enumerate(layers_of(ask.options[1]), 1):
    rows.append(f"{k}. {x.name}")
for i, row in enumerate(rows):
    at = [(130.0, 868.0 + 30 * i)]
    d.elements.append(
        Element(id=f"skikt{i}", kind="text", category="text", points=at, text=row, size=16)
    )
pages(d)
