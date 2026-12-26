"""Pictures of the page from several angles, and the front beside the drawing: titta.py OUT.png [kilt]"""
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[3] / "output/bild3d/hegwaldr"
FIG = "kilt" if "kilt" in sys.argv else "hjalm"
VIEWS = ("a=0", "a=-60", "a=-90", "a=180", "a=-60&face", "a=-60&hand", "a=20&hand", "a=-72&arm") if FIG == "kilt" else ("a=0", "a=-35", "a=-90", "a=180", "a=0&face", "a=40&face", "a=12&hand", "a=-26&arm")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=metal", "--enable-gpu"]); ims = []
    for h in VIEWS:
        g = b.new_page(viewport={"width": 700, "height": 1150}); g.on("console", lambda m: print("js:", m.text[:300]) if m.type in ("error", "warning") else None); g.on("pageerror", lambda e: print("fel", e))
        g.goto(f"file://{OUT}/hegwaldr.html#fig={FIG}&{h}"); g.wait_for_selector("body[data-ready]", timeout=30000); g.wait_for_timeout(500)
        g.add_style_tag(content="nav,h1,#val{display:none!important}"); g.screenshot(path=str(OUT / f"t-{FIG}.png")); ims.append(Image.open(OUT / f"t-{FIG}.png").convert("RGB")); g.close()
    b.close()
d = Image.open(OUT / ("19.png" if FIG == "kilt" else "18.png")).convert("RGB"); d = d.resize((round(d.width * 1150 / d.height), 1150)); W = Image.new("RGB", (d.width + 2800, 1150), "white"); W.paste(d, (0, 0))
for i, im in enumerate(ims[:4]): W.paste(im, (d.width + 700 * i, 0))
W.save(sys.argv[1]); X = Image.new("RGB", (2800, 1150)); X.paste(ims[6], (1400, 0)); X.paste(ims[7], (2100, 0)); X.paste(ims[4], (0, 0)); X.paste(ims[5], (700, 0)); X.save(sys.argv[1].replace(".png", "-ansikte.png"))
