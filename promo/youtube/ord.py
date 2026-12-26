"""Say UTKAST, handritning and LAVA on the pages of three films, before they go to YouTube
(the notebooks and screenshots say SKISS and LAVE, words the Swedish material does not use).

    .venv/bin/python promo/youtube/ord.py

Writes <page>-u.png beside each page in promo/out; the originals are left as they were.
Only these words are drawn again: the drawings, the measures and the ink are the real ones.
"""

import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from rmink.drawing.font import text_paths, text_width

OUT = Path(__file__).resolve().parents[1] / "out"
ARIAL = "/System/Library/Fonts/Supplemental/Arial.ttf"
Box = tuple[int, int, int, int]


def runs(on: np.ndarray, gap: int = 1) -> list[tuple[int, int]]:
    """Where the marks of a row or column begin and end; gaps under `gap` are bridged."""
    out: list[list[int]] = []
    for i in np.nonzero(on)[0]:
        if out and i - out[-1][1] <= gap:
            out[-1][1] = int(i)
        else:
            out.append([int(i), int(i)])
    return [(a, b + 1) for a, b in out]


def dark(img: Image.Image, box: Box) -> np.ndarray:
    return np.asarray(img.convert("L").crop(box)) < 150


def ink_box(img: Image.Image, box: Box) -> Box:
    d = dark(img, box)
    ys, xs = np.nonzero(d)
    assert len(xs), box
    return box[0] + int(xs.min()), box[1] + int(ys.min()), box[0] + int(xs.max()) + 1, box[1] + int(ys.max()) + 1


def typed(img: Image.Image, box: Box, old: str, new: str) -> None:
    """The line `old` in the box, set again as `new` at the same size and place."""
    x0, y0, x1, y1 = ink_box(img, box)
    size = 100 * (x1 - x0) / ImageFont.truetype(ARIAL, 100).getlength(old)
    k = 4
    font = ImageFont.truetype(ARIAL, size * k)
    top = font.getbbox(old)[1]
    w, h = int(font.getlength(new)) + 8 * k, (y1 - y0 + 12) * k
    layer = Image.new("L", (w, h), 0)
    ImageDraw.Draw(layer).text((2 * k - font.getbbox(new)[0], 4 * k - top), new, font=font, fill=255)
    layer = layer.resize((w // k, h // k), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill="white")
    img.paste(Image.new("RGB", layer.size, "black"), (x0 - 2, y0 - 4), layer)


def pen(img: Image.Image, text: str, x: float, y: float, size: float) -> None:
    d = ImageDraw.Draw(img)
    for p in text_paths(text, (x, y), size):
        d.line([tuple(map(float, q)) for q in np.asarray(p)], fill=(0, 0, 0), width=2, joint="curve")


def rev(img: Image.Image, box: Box, text: str) -> None:
    """The REV line of a page, in rmink's own drawing font, against the same right edge."""
    x0, y0, x1, y1 = ink_box(img, box)
    ImageDraw.Draw(img).rectangle((x0 - 60, y0 - 2, x1 + 2, y1 + 1), fill="white")
    pen(img, text, x1 - 1 - text_width(text, 20), y1 - 1, 20)


def lava(img: Image.Image, box: Box) -> None:
    """The last letter of LAVE, in rmink's drawing font, becomes an A."""
    d = dark(img, box)
    a, b = runs(d.any(axis=0))[-1]
    ys = np.nonzero(d[:, a:b].any(axis=1))[0]
    x, y, h = box[0] + a, box[1] + int(ys.min()), int(ys.max() - ys.min())
    q = np.concatenate([np.asarray(p) for p in text_paths("A", (0, 0), 100)])
    size = 100 * h / (q[:, 1].max() - q[:, 1].min())
    ImageDraw.Draw(img).rectangle((x - 1, y - 1, box[0] + b + 1, y + h + 2), fill="white")
    pen(img, "A", x - q[:, 0].min() * size / 100, y + h, size)


def block(img: Image.Image, box: Box, old: str, new: str) -> None:
    """The second and third line of a sheet's title block."""
    bands = [r for r in runs(dark(img, box).any(axis=1), 2) if r[1] - r[0] > 4]
    line = lambda i: (box[0], box[1] + bands[i][0] - 1, box[2], box[1] + bands[i][1] + 1)  # noqa: E731
    if old != new:
        typed(img, line(1), old, new)
    typed(img, line(2), "Skiss renritad av rmink. Skalan är härledd ur skrivna mått.",
          "Handritning digitalt ritad av rmink. Skalan är härledd ur skrivna mått.")  # fmt: skip


def page(name: str):
    return Image.open(OUT / f"{name}.png").convert("RGB")


def main() -> None:
    done = {}
    p = done["bygg/r08-p01-s"] = page("bygg/r08-p01-s")
    rev(p, (960, 1185, 1404, 1216), "REV 8  UTKAST  2026-10-31")

    for name, line, text, lavar in [
        ("r01-p01", (930, 1055, 1404, 1090), "REV 1  UTKAST  2026-10-31", [(1083, 94, 1404, 140), (1083, 195, 1404, 242)]),
        ("r06-p01-blank", (930, 1280, 1404, 1318), "REV 6  UTKAST  2026-10-31", [(1060, 172, 1404, 222), (1060, 285, 1404, 332)]),
        ("r10-p01", (930, 1303, 1404, 1341), "REV 10  UTKAST  2026-11-07", [(1085, 185, 1404, 224), (1085, 304, 1404, 342)]),
    ]:  # fmt: skip
        p = done[f"bastu-real/{name}"] = page(f"bastu-real/{name}")
        rev(p, line, text)
        for box in lavar:
            lava(p, box)

    # Open PDF Studio with the sauna: the labels are on the layer Text, off in ops-2 and ops-3
    for name in ("ops-all", "ops-1", "ops-2", "ops-3"):
        p = done[f"bastu-ops/{name}"] = page(f"bastu-ops/{name}")
        if name in ("ops-all", "ops-1"):
            typed(p, (1748, 520, 1950, 572), "ÖVRE LAVE", "ÖVRE LAVA")
            typed(p, (1748, 618, 1950, 662), "UNDRE LAVE", "UNDRE LAVA")
        block(p, (1755, 1435, 2285, 1540), "", "")
    p = done["bastu-ops/ops-measure"] = page("bastu-ops/ops-measure")
    typed(p, (1975, 363, 2300, 402), "UNDRE LAVE", "UNDRE LAVA")

    old = "Rev 3  ·  Skiss  ·  2026-10-31  ·  Skala 1:25  ·  A3  ·  Mått i mm"
    for name, box in {"sheet": (1660, 1500, 2410, 1680), "sheet-ink": (1660, 1500, 2410, 1680), "tab-p01": (1255, 1135, 1820, 1270),
                      "tab-p03": (1065, 1190, 1850, 1330), "ops-layers": (1755, 1440, 2290, 1560),
                      "ops-layers-off": (1755, 1440, 2290, 1560), "ops-measure": (1755, 1440, 2290, 1560)}.items():  # fmt: skip
        p = done[f"ops/{name}"] = page(f"ops/{name}")
        block(p, box, old, old.replace("Skiss", "Utkast"))

    for name, img in done.items():
        img.save(OUT / f"{name}-u.png")

    # The sauna's sheet is drawn again by rmink: its texts are the new ones already
    import importlib.util

    spec = importlib.util.spec_from_file_location("bastu_pages", OUT.parent / "bastu-ops-video" / "pages.py")
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    with tempfile.TemporaryDirectory() as tmp:
        pages.main(Path(tmp))
        (OUT / "bastu-ops" / "sheet-u.png").write_bytes((Path(tmp) / "sheet.png").read_bytes())


if __name__ == "__main__":
    main()
