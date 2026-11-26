"""Write app/rm/demo.json: one photo drawn four ways, the catalogues and a few
rounds of the Garage example, for the page to show where it has no engine (a
browser, a phone).

Usage: .venv/bin/python app/rm/build_demo.py
"""

import base64
import io
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from PIL import Image

from rmink import recipes, studio
from rmink.studio import Engine

HERE = Path(__file__).resolve().parent
PHOTO = HERE.parent.parent / "promo" / "sketch-demo" / "forrad.jpg"
RECIPES = ["lines", "pencil", "hatch", "stipple"]
EXAMPLES = HERE.parent.parent / "output" / "rmink-exempel-garage-bastu.zip"
ROUNDS = ("r00", "r01", "r05", "r09")  # of Garage; the last one is the current

engine = Engine()
hello = engine.handle({"op": "hello"})
pages = {}
lines = {}
for key in RECIPES:
    options = recipes.get(key).options
    page = engine.handle({"op": "page", "path": str(PHOTO), "options": options})
    assert page["ok"], page
    lines.setdefault(page["lines_key"], page.pop("lines"))
    pages[key] = {k: page[k] for k in ("width", "height", "image", "lines_key", "shading",
                                       "points", "strokes_count")}  # fmt: skip

im = Image.open(PHOTO).convert("RGB")
im.thumbnail((700, 700))
buf = io.BytesIO()
im.save(buf, "JPEG", quality=78, optimize=True)

library = engine.handle({"op": "library"})
assert library["ok"], library


def rounds() -> dict:
    """The Garage example laid out as on the tablet and read through the engine."""
    if not EXAMPLES.is_file():
        return {"tree": {}, "notebooks": {}}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        garage = root / "tablet" / "rmink" / "Bygg" / "Garage"
        (garage / "Tidigare").mkdir(parents=True)
        with zipfile.ZipFile(EXAMPLES) as zf:
            names = sorted(n for n in zf.namelist() if "/Garage/" in n and n.endswith(".rmdoc"))
            names = [n for n in names if any(f" {r}" in n for r in ROUNDS)]
            for n in names:
                folder = garage if n == names[-1] else garage / "Tidigare"
                with zf.open(n) as src, (folder / Path(n).name).open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        os.environ["RMINK_TRANSPORT"] = f"folder:{root / 'tablet'}"
        studio.workdir = lambda: root
        tree, notebooks = {}, {}
        todo = ["/rmink"]
        while todo:
            reply = engine.handle({"op": "tree", "path": todo.pop(0)})
            assert reply["ok"], reply
            tree[reply["path"]] = reply["entries"]
            for e in reply["entries"]:
                if e["folder"]:
                    todo.append(e["path"])
                    continue
                first = engine.handle({"op": "notebook", "path": e["path"]})
                assert first["ok"], first
                pages = [first] + [
                    engine.handle({"op": "notebook", "path": e["path"], "index": i})
                    for i in range(1, first["pages"])
                ]
                keep = ("pages", "index", "width", "height", "layers", "strokes", "points")
                notebooks[e["path"]] = [{k: p[k] for k in keep} for p in pages]
        return {"tree": tree, "notebooks": notebooks}


demo = {
    "varv": rounds(),
    "library": {"skola": library["skola"], "bygg": library["bygg"]},
    "name": "forrad.jpg",
    "photo": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(),
    "hello": {k: hello[k] for k in ("protocol", "devices", "choices", "defaults", "recipes")},
    "columns": RECIPES,
    "lines": lines,
    "pages": pages,
}
out = HERE / "demo.json"
out.write_text(json.dumps(demo, separators=(",", ":")))
print(out, f"{out.stat().st_size / 1024:.0f} kB")
