"""Every hand of the films: poses them (grepp.py), renders them in Blender (bild.py) and cleans the pictures.

    .venv/bin/python promo/hander/gor.py                # promo/out/hander/<who>-<grip>-<sleeve>.png, those that are missing
    .venv/bin/python promo/hander/gor.py nils           # one person's again

promo/hander.js puts them into the films, and must know the same names and sizes. The bodies are MakeHuman's (CC0).
"""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out/hander"
BLENDER = HERE.parents[1] / "output/verktyg/bpyenv/bin/python"
HANDS = [("nils", "penna", "d8533f"), ("nils", "platta", "d8533f"),
         ("erik", "penna", "1f4e8c"), ("erik", "peka", "1f4e8c"), ("erik", "platta", "1f4e8c"), ("erik", "telefon", "1f4e8c"),
         ("lars", "penna", "4f7a5a"), ("lars", "platta", "4f7a5a"), ("lars", "peka", "3f5f7a"), ("erik", "penna", "e8792b"),
         ("anna", "penna", "2f7f86"), ("anna", "platta", "2f7f86"), ("anna", "peka", "2f7f86"),
         ("erik", "penna", "2b4a78"), ("erik", "platta", "2b4a78"),
         # only on the site, and in the pictures of the areas that the 3D film takes from it
         ("anna", "penna", "59647a"), ("erik", "penna", "3f5f45"), ("anna", "penna", "2b2f3a"), ("lars", "penna", "24456e"),
         ("erik", "penna", "5c6b4a")]  # fmt: skip
# How wide the picture is (mm and px), and where in it the point that touches lies
SIZE = {
    "penna": (560, 2800, 0.12, 0.25),
    "peka": (560, 2800, 0.12, 0.25),
    "telefon": (360, 2600, 0.5, 0.3),
    "platta": (450, 2400, 0.62, 0.25),
}


def clean(path: Path, kind: str) -> None:
    a = np.array(Image.open(path).convert("RGBA")).astype(np.float32)
    n, wide = a.shape[0], SIZE[kind][0]
    if kind == "platta":  # fingertips that came through the tablet
        a[:, int((SIZE[kind][2] * wide + 30) / wide * n) :, 3] = 0
    if kind in ("penna", "peka"):  # the shadow, a little lighter, ends before the picture does
        y, x = np.mgrid[:n, :n]
        edge = np.minimum.reduce([x, y, n - 1 - x, n - 1 - y]) * wide / n
        a[..., 3] = np.where(
            a[..., :3].max(2) < 6, a[..., 3] * 0.8 * np.clip(edge / 25, 0, 1), a[..., 3]
        )
    Image.fromarray(a.round().astype(np.uint8)).save(path)


if __name__ == "__main__":
    # the hand under a tablet comes in two: as it is seen, and whole ("-bak") to lie behind the tablet
    todo = [
        (*h, b)
        for h in HANDS
        for b in (("", "-bak") if h[1] == "platta" else ("",))
        if (
            h[0] in sys.argv[1:]
            if sys.argv[1:]
            else not (OUT / "{}-{}-{}{}.png".format(*h, b)).exists()
        )
    ]
    grips = sorted(
        {h[:2] for h in todo if sys.argv[1:] or not (OUT / f"grepp/{h[0]}-{h[1]}.npz").exists()}
    )
    with ThreadPoolExecutor(4) as pool:
        for r in pool.map(
            lambda g: subprocess.run(
                [sys.executable, HERE / "grepp.py", *g], capture_output=True, text=True, check=True
            ),
            grips,
        ):
            print(r.stdout.strip()[:110], flush=True)
    for who, kind, sleeve, behind in todo:
        out, (wide, px, _, _) = OUT / f"{who}-{kind}-{sleeve}{behind}.png", SIZE[kind]
        subprocess.run(
            [
                BLENDER,
                "-I",
                HERE / "bild.py",
                OUT / f"grepp/{who}-{kind}.npz",
                out,
                who,
                "#" + sleeve,
                str(wide),
                str(px),
                "28",
                *filter(None, [behind]),
            ],
            check=True,
            capture_output=True,
        )
        if not behind:
            clean(out, kind)
        print(out.name, flush=True)
