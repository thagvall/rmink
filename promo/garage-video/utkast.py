"""Say UTKAST and handritning on the Garage pages in the film (the notebooks say
SKISS, a word the Swedish material no longer uses).

Usage: python promo/garage-video/utkast.py promo/out/bygg

Writes r01-p01-blank-u.png and r02-p01-u.png beside the pages, with two lines
drawn again in rmink's own drawing font. The originals are left as they were.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from rmink.drawing.font import text_paths, text_width

REV = "REV {}  UTKAST  2026-10-28"
# "(A-D)" is left out so that the longer word still fits on one line.
LOG = ("R1: Garage 6000 × 4500 mm ritat från handritningen; "
       "fyra alternativ för bottenplattan på sida 2.")  # fmt: skip
# page: revision, baseline of the REV line, baseline of the R1 line
PAGES = {"r01-p01-blank": (1, 1266, 1874), "r02-p01": (2, 1104, 1686)}


def write(img: Image.Image, text: str, x: float, y: float, size: float) -> None:
    d = ImageDraw.Draw(img)
    for p in text_paths(text, (x, y), size):
        d.line([tuple(map(float, q)) for q in np.asarray(p)], fill=(0, 0, 0), width=2, joint="curve")


def main(out: Path) -> None:
    for name, (rev, y_rev, y_log) in PAGES.items():
        img = Image.open(out / f"{name}.png").convert("RGB")
        d = ImageDraw.Draw(img)
        d.rectangle((900, y_rev - 28, 1403, y_rev + 3), fill="white")
        text = REV.format(rev)
        write(img, text, 1345 - text_width(text, 20), y_rev, 20)
        d.rectangle((50, y_log - 21, 1403, y_log + 6), fill="white")
        assert text_width(LOG, 16) <= 1285, "the R1 line no longer fits"
        write(img, LOG, 60, y_log, 16)
        img.save(out / f"{name}-u.png")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
