"""Put the Hegwaldr mark on the Garage pages where rmink 2.30 prints it.

Usage: python promo/bygg-video/sign.py promo/out/bygg

The notebooks in the video were made before 2.30, when pages carried no mark.
This draws it with rmink's own strokes (rmink.brand.mark_paths and the drawing
font), at the places rmink.drawing.render puts it today:
  page 1      "RMINK AV", the shield and "HEGWALDR" closing the title block,
              where that still lies on the first screen
  later pages the small shield in the bottom left corner, the page made taller
              when its content runs to the foot
Writes <page>-s.png beside each page and signed.json: which pages have a signed
copy, and how much taller a page became. The originals are left as they were.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from rmink import brand
from rmink.devices import get_device
from rmink.drawing.font import text_paths, text_width
from rmink.drawing.render import _MARGIN, _MINI, _SIGN, clear_left

DEVICE = get_device("rm2")
INK = (0, 0, 0)


def draw(img: Image.Image, paths, width: float) -> None:
    d = ImageDraw.Draw(img)
    for p in paths:
        pts = [tuple(map(float, q)) for q in np.asarray(p)]
        if len(pts) >= 2:
            d.line(pts, fill=INK, width=max(1, round(width)), joint="curve")


def content(img: Image.Image) -> tuple[int, int]:
    """The left edge and the bottom of what is drawn."""
    dark = np.asarray(img.convert("L")) < 200
    rows, cols = np.nonzero(dark.any(axis=1))[0], np.nonzero(dark.any(axis=0))[0]
    return int(cols[0]), int(rows[-1])


def main(out: Path) -> None:
    made = {}
    for path in sorted(out.glob("r0[1-9]-p0?*.png")):
        if path.stem.endswith("-s"):
            continue
        img = Image.open(path).convert("RGB")
        blank = out / f"{path.stem.removesuffix('-blank')}-blank.png"
        # The user's handwriting is not rmink's content: measure the page without it.
        x0, bottom = content(Image.open(blank) if blank.exists() else img)
        first = "-p01" in path.stem
        grown = 1.0
        if first:
            y = bottom + 36
            if y + _SIGN + 14 > DEVICE.height:
                continue  # the signature lies below the first screen
            lead = brand.LEAD.upper()
            draw(img, text_paths(lead, (x0, y + 36), 16, 0.0), 1.5)
            x = x0 + text_width(lead, 16) + 14
            draw(img, brand.mark_paths((x, y), _SIGN, 1.5), 1.5)
            draw(img, text_paths("HEGWALDR", (x + brand.width("mark", _SIGN) + 12, y + 36), 22, 0.0), 1.5)
        else:
            height = max(img.height, int(bottom + _MARGIN + _MINI + 24))
            if height > img.height:
                grown = height / img.height
                taller = Image.new("RGB", (img.width, height), "white")
                taller.paste(img, (0, 0))
                img = taller
            draw(img, brand.mark_paths((clear_left(DEVICE), height - 24 - _MINI), _MINI, 1.5), 1.5)
        img.save(out / f"{path.stem}-s.png")
        made[path.name] = {"src": f"{path.stem}-s.png", "grown": round(grown, 4)}
        print(path.name, "→", made[path.name])
    (out / "signed.json").write_text(json.dumps(made, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
