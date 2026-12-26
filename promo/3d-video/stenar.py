"""The stones of the home page ("Samma penna, olika jobb") as pictures for the film.

    .venv/bin/python promo/3d-video/stenar.py     # promo/out/3d/sten-<key>.png, 540 wide

They are photographed from the built site in deploy/vercel/public, so the film and the site
show the same pictures. The ninth, for "bild till bläck", is not on the site: it is put
together here from the same drawn parts.
"""

import functools
import http.server
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "promo" / "out" / "3d"
sys.path.insert(0, str(ROOT / "promo" / "site"))
import scenes as s  # noqa: E402


def foto() -> str:
    """A portrait on the wall, and someone who has just taken a picture of it."""
    note = s.rect(338, 82, 304, 376, "#f4efe2", rx=4) + '<image href="/home/face-photo.jpg" x="352" y="96" width="276" height="345"/>'
    window = s.rect(1050, 90, 270, 340, "#2A3A52", rx=4) + s.rect(1064, 104, 242, 312, "url(#dusk)") + s.rect(1180, 104, 10, 312, "#2A3A52")
    phone = s.rect(1000, 640, 78, 128, "#1b1c1f", rx=12) + s.rect(1007, 650, 64, 108, "#f4efe2", rx=5) + '<image href="/home/face-photo.jpg" x="1009" y="664" width="60" height="75"/>'
    body = (s.wall() + note + window + s.person(830, shirt="#4f7a5a", skin="#f0c3a0", hair="#a8672f", style="bun", look=8)
            + s.table() + s.slab(702) + phone + s.mug(520))  # fmt: skip
    return s._svg(body, "Ett porträtt blir ett foto")


class Site(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> None:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=str(ROOT / "deploy" / "vercel" / "public")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 1400}, device_scale_factor=2, reduced_motion="reduce")
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/home-sv.html")
        page.add_style_tag(content="html, body, main, section { background: none !important; } header, .top { display: none !important; }")
        extra = foto().replace("<svg ", '<svg class="scen" style="display:block;height:auto;aspect-ratio:1100/825" ', 1) + s.bord("face-ink.png", aspect=16 / 9, zoom=.66, focus=(.48, .42), at=(.44, .5), tip=(.848, .398), hand="green", size=.62, lazy=False)
        page.evaluate("""inner => { const a = document.querySelector('article.sten').cloneNode(true); a.id = 'for-ink';
            a.querySelector('.bild').innerHTML = inner; document.querySelector('article.sten').parentNode.append(a); }""", extra)
        for sten in page.locator("article.sten").all():
            bild = sten.locator(".bild")
            bild.scroll_into_view_if_needed()
            page.wait_for_function("e => [...e.querySelectorAll('img')].every(i => i.complete && i.naturalWidth)", arg=bild.element_handle())
            key = sten.get_attribute("id").removeprefix("for-")
            bild.screenshot(path=str(OUT / f"sten-{key}.png"), omit_background=True)
            print(key, bild.bounding_box())
        browser.close()


if __name__ == "__main__":
    main()
