"""The real pages of the film Beredskap Kungsholmen: the map Trygghet Kungsholmen, a square
drawn on Kungsholmsgatan with "V1 !!!" beside it, and the case rmink answers with.

The map module lives on the branch `karta` (worktree ~/rmink-karta) and is only run, never
changed. Nothing is sent to a tablet and nothing is asked of the web: the shelters are the
ones fetched before, and this computer's own sheets of places are left out.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=~/rmink-karta/src .venv/bin/python promo/karta-video/pages.py

Writes promo/out/karta/: master-*.png, case-*.png and karta.json.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "promo" / "out" / "karta"
NAME = "Trygghet Kungsholmen"
MAPFILE = Path(os.environ.get(
    "KARTA_MAPFILE", "~/ClaudeProjects/trygghetspunkt/mobile/assets/kungsholmen.pmtiles")).expanduser()  # fmt: skip
SHELTERS = Path("~/.config/rmink/karta/data/Kungsholmen.skyddsrum.json").expanduser()
CENTRE, RADIUS = (18.025, 59.333), 1.9  # the ground of every example of the map module
STREET = "Kungsholmsgatan"
HALF = 11.0  # half the side of the drawn square, in points: about 8 mm across
SCALE = 3  # pixels a point in the pictures


def main(theme: str = "trygghet", out_dir: Path = OUT) -> None:
    """The map and its answer in ``theme`` (a name, or a .toml file), written to ``out_dir``."""
    from rmink.karta import own, places, read, workflow

    from rmink.devices import get_device
    from rmink.model import Page, Stroke
    from rmink.package.rmdoc import UuidFactory
    from rmink.transport import FolderTransport
    from rmink.writer.rm_v6 import write_page

    assert "rmink-karta" in workflow.__file__, "run with PYTHONPATH=~/rmink-karta/src"
    device = get_device("rm2")
    work = out_dir / "work"
    shutil.rmtree(work, ignore_errors=True)
    (work / "platta").mkdir(parents=True)
    (work / "egna").mkdir()
    workflow.config_dir = lambda: work / "config"
    workflow.WAIT = 0
    os.environ[own.ENV] = str(work / "egna")
    os.environ[places.ENV] = "http://127.0.0.1:9/skyddsrum"  # nobody is asked
    os.environ.pop("ANTHROPIC_API_KEY", None)
    state = workflow.State(NAME)
    state.shelters.parent.mkdir(parents=True)
    shutil.copy(SHELTERS, state.shelters)

    via = FolderTransport(str(work / "platta"))
    made = workflow.new(NAME, MAPFILE, work / f"{NAME}.rmdoc", centre=CENTRE, radius_km=RADIUS,
                        theme=theme, tell=print)  # fmt: skip
    workflow.send(made, NAME, via)

    # The close-up with the street's name on it, and where on the page the name stands.
    file = next(p for p in via.root.rglob("*.rmdoc") if p.stem == NAME)
    with zipfile.ZipFile(file) as zf:
        old = {n: zf.read(n) for n in zf.namelist()}
    doc = next(n for n in old if n.endswith(".content")).removesuffix(".content")
    pdf = pymupdf.open("pdf", old[f"{doc}.pdf"])
    carried = json.loads(pdf.embfile_get(read.EMBEDDED))["pages"]
    found = []
    for n, info in carried.items():
        if info["key"].count("/") != 2:
            continue
        box = pymupdf.Rect(info["box"])
        for r in pdf[int(n)].search_for(STREET):
            c = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
            # the further from the edge of the map, the better the picture
            edge = min(c[0] - box.x0, box.x1 - c[0], c[1] - box.y0, box.y1 - c[1])
            if box.contains(pymupdf.Point(c)):
                found.append((edge, int(n), info, r))
    edge, n, info, label = max(found, key=lambda f: f[0])
    # Just past the end of the name, on the street, so the name is still read.
    x, y = label.x1 + HALF + 6, (label.y0 + label.y1) / 2
    print(f"{STREET}: page {n} ({info['key']}), square at {x:.0f},{y:.0f}, {edge:.0f} pt from the edge")

    def side(a, b, k=14):
        t = np.linspace(0, 1, k)[:, None]
        return np.array(a) * (1 - t) + np.array(b) * t

    corners = [(x - HALF, y - HALF), (x + HALF, y - HALF), (x + HALF, y + HALF), (x - HALF, y + HALF)]
    strokes = [side(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    page_id = json.loads(old[f"{doc}.content"])["cPages"]["pages"][n]["id"]
    k = device.dpi / 72
    ink = Page(device.width, device.height, [Stroke(s * k) for s in strokes])
    old[f"{doc}/{page_id}.rm"] = write_page(ink, device, UuidFactory(1)())
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        for name, data in old.items():
            zf.writestr(name, data)
    file.write_bytes(out.getvalue())

    texts = {info["key"]: {"koder": {}, "märken": {"s1": {"text": "V1 !!!"}}}}
    result = workflow.look(workflow.State.load(NAME), via, texts=texts, tell=print)
    for r in result.records:
        print(json.dumps(r, ensure_ascii=False, indent=1))

    for old_png in out_dir.glob("*.png"):
        old_png.unlink()
    m = pymupdf.Matrix(SCALE, SCALE)
    pdf[0].get_pixmap(matrix=m).save(out_dir / "master-karta.png")
    pdf[n].get_pixmap(matrix=m).save(out_dir / "master-del.png")
    case = next(p for p in via.root.rglob("*.rmdoc") if p.stem != NAME)
    with zipfile.ZipFile(case) as zf:
        answer = pymupdf.open("pdf", zf.read(next(x for x in zf.namelist() if x.endswith(".pdf"))))
    pages = []
    for i, page in enumerate(answer):
        page.get_pixmap(matrix=m).save(out_dir / f"case-{i}.png")
        pages.append({"file": f"case-{i}.png", "text": page.get_text()})
    (out_dir / "karta.json").write_text(json.dumps({
        "case": case.stem, "page": info["key"], "title": info["title"], "box": info["box"],
        "size": [pdf[n].rect.width, pdf[n].rect.height], "square": [x, y, HALF],
        "label": list(label), "records": result.records, "pages": pages,
    }, ensure_ascii=False, indent=1, default=str), "utf-8")  # fmt: skip
    print(case.stem, len(answer), "pages")


if __name__ == "__main__":
    sys.exit(main())
