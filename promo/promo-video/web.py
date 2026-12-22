"""Screenshots of the real web tool for the promo film: the page as it is, with the note
dropped in, the preview it draws, Paper Pro chosen and the notebook downloaded.

    rmink web --port 8792 --no-open &
    python promo/promo-video/web.py [http://127.0.0.1:8792/]   # → promo/out/promo/web-*.png, web.json

The laptop screen in the film is 900 × 560, so the window has that shape. Each picture is the
whole page; the film shows the part the window would, and scrolls as the page did. The boxes
are in window pixels at the scroll position saved with them.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "out" / "promo"
URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8792/"
VIEW = {"width": 1200, "height": 747}


def box(page, sel):
    b = page.locator(sel).first.bounding_box()
    return [round(b[k], 1) for k in ("x", "y", "width", "height")] if b else None


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport=VIEW, device_scale_factor=2, color_scheme="dark", locale="sv-SE")
    page.goto(URL)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(600)
    meta = {"view": VIEW, "boxes": {}}

    def shot(name):
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / f"web-{name}.png"), full_page=True)
        meta.setdefault("scroll", {})[name] = page.evaluate("window.scrollY")
        meta["boxes"][name] = {k: box(page, s) for k, s in
                               {"drop": "#drop", "files": "#files", "devices": "#devices",
                                "download": "#download", "pro": "#devices button:has-text('Pro')", "gallery": "#gallery", "status": "#status"}.items()}

    shot("empty")
    note = OUT / "helgens-plan.jpg"
    note.write_bytes((OUT / "note-sv.jpg").read_bytes())
    page.set_input_files("#picker", str(note))
    page.wait_for_selector("#gallery img, #gallery canvas, #gallery svg", timeout=60000)
    page.wait_for_function("!document.querySelector('#status .spinner')?.offsetParent", timeout=60000)
    shot("preview")
    page.locator("#devices button", has_text="Pro").first.click()
    page.wait_for_timeout(2500)
    page.wait_for_function("!document.querySelector('#status .spinner')?.offsetParent", timeout=60000)
    shot("pro")
    with page.expect_download(timeout=60000) as d:
        page.locator("#download").click()
    meta["filename"] = d.value.suggested_filename
    page.wait_for_timeout(800)
    shot("downloaded")
    note.unlink()
    (OUT / "web.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    browser.close()
print(json.dumps(meta, ensure_ascii=False))
