"""The real ink for the main promo video, as rmink converts it.

Usage (from the repo root, with the project venv):
  python promo/promo-video/pages.py     # → promo/out/promo/data.json and pictures

Everything shown on the tablet is the converter's own output for a Paper Pro:
  note      the handwritten note photo (make_note.py), strokes tagged by what they are
  face      the portrait (out/face.jpg from make_face.py), tagged face / shirt
  hello     "Hej!" in handwriting, for the speech bubble
  wordmark  "rmink" in handwriting
  logo      Hegwaldr's lockup, from its SVG
shade-<style>.png are the converter's shading previews of the portrait (make_shade.py).
"""

import json
import shutil
import sys
from pathlib import Path

from PIL import Image

PROMO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROMO))
import build_data  # noqa: E402
import make_note  # noqa: E402

OUT = PROMO / "out" / "promo"


def vector(path: Path) -> dict:
    """An SVG through the converter: its strokes as they land on the page."""
    import numpy as np
    from rmink.api import render
    from rmink.options import ConvertOptions

    rendered = render([path], ConvertOptions(device="pro", seed=1))
    page = rendered.document.pages[0]
    strokes = []
    for s in page.strokes:
        pts = s.points
        strokes.append({
            "d": "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts),
            "w": round(float(np.median(s.widths) if s.widths is not None else s.width), 2),
            "c": build_data.RGB.get(s.color, "#000000"), "tag": "logo",
            "bbox": [round(float(v), 1) for v in (*pts.min(axis=0), *pts.max(axis=0))],
        })  # fmt: skip
    return {"width": rendered.device.width, "height": page.height, "strokes": strokes, "marks": []}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    make_note.make("sv", OUT / "note-sv.jpg")
    Image.open(OUT / "note-sv.jpg").resize((480, 600)).save(OUT / "note-thumb.jpg", quality=88)
    data = {"note": build_data.strokes_json(OUT / "note-sv.jpg", "pro")}
    face = PROMO / "out" / "face.jpg"
    data["face"] = build_data.strokes_json(
        face, "pro", lambda cx, cy, c: "shirt" if cy > build_data.FACE_SHIRT_Y else "face",
        marks=build_data.FACE_MARKS,
    )  # fmt: skip
    Image.open(face).resize((368, 460)).save(OUT / "face-thumb.jpg", quality=88)
    for key, text in (("wordmark", "rmink"), ("hello", "Hej!")):
        img = OUT / f"{key}.png"
        build_data.handwriting(text, img)
        data[key] = build_data.strokes_json(img, "pro", lambda cx, cy, c: "ink")
    data["logo"] = vector(PROMO / "brand" / "hegwaldr-lockup-color.svg")
    for style in ("none", "hatch", "crosshatch", "stipple", "halftone", "pencil"):
        src = PROMO / "out" / f"shade-{style}.png"
        if src.exists():
            shutil.copy(src, OUT / src.name)
    (OUT / "data.json").write_text(json.dumps(data))
    for k, v in data.items():
        tags: dict = {}
        for s in v["strokes"]:
            tags[s["tag"]] = tags.get(s["tag"], 0) + 1
        print(k, len(v["strokes"]), "strokes", dict(sorted(tags.items())), "colours", sorted({s["c"] for s in v["strokes"]}))


if __name__ == "__main__":
    main()
