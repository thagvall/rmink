"""The H and the face of Hegwaldr's mark (promo/brand), black and without the shield, for the tattoo: output/bild3d/hegwaldr/logga.png"""
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]; to = ROOT / "output/bild3d/hegwaldr/logga.png"
mark = (ROOT / "promo/brand/hegwaldr-mark-color.svg").read_text()
last = mark[mark.rindex('<path fill="#0F2240"'):].replace("</g></svg>", "")          # the letter itself, after its soft shadow
svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="4 11 56 58">{last}</svg>'.replace("#0F2240", "#16161a")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True); g = b.new_page(viewport={"width": 1100, "height": 1100})
    g.set_content(f"<style>body{{margin:0;background:none}}svg{{width:1000px;height:1000px;margin:50px}}</style>{svg}"); g.screenshot(path=str(to), omit_background=True); b.close()
im = Image.open(to); im.crop(im.getbbox()).save(to); print(im.crop(im.getbbox()).size)
