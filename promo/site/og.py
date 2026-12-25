"""Share images for the home page, /skola and /bygg: the top of the page as it
looks, 1200 × 627. Without an address it serves deploy/vercel/public itself,
with the rewrites in vercel.json; or pass the address of a running site:

    python promo/site/og.py                      # all three
    python promo/site/og.py /                    # only the home page
    python promo/site/og.py / https://rmink.hegwaldr.eu

/video and /ritning keep their own hashed images (promo/make_share.py), so the
cards on posts already out do not change.
"""

from __future__ import annotations

import functools
import http.server
import io
import json
import re
import sys
import threading
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

PUBLIC = Path(__file__).resolve().parents[2] / "deploy" / "vercel" / "public"
# Page, output file.
SHOTS = {"/": "og.jpg", "/skola": "promo/skola/og.jpg", "/bygg": "promo/bygg/og.jpg"}


def serve() -> str:
    """deploy/vercel/public on a local port: the rewrites of vercel.json, and byte
    ranges so the browser can seek in the videos."""
    rewrites = {r["source"]: r["destination"] for r in json.loads((PUBLIC.parent / "vercel.json").read_text())["rewrites"]}

    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_head(self):
            path, _, query = self.path.partition("?")
            self.path = rewrites.get(path, path) + ("?" + query if query else "")
            m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            file = Path(self.translate_path(self.path))
            if not m or not file.is_file():
                return super().send_head()
            size = file.stat().st_size
            start, end = int(m[1]), int(m[2]) if m[2] else size - 1
            end = min(end, size - 1)
            f = file.open("rb")
            f.seek(start)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(str(file)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(end - start + 1))
            self.end_headers()
            self.range_left = end - start + 1
            return f

        def copyfile(self, source, outputfile):
            left = getattr(self, "range_left", None)
            if left is None:
                return super().copyfile(source, outputfile)
            while left > 0:
                chunk = source.read(min(65536, left))
                if not chunk:
                    break
                try:
                    outputfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):  # the browser has what it wanted
                    break
                left -= len(chunk)
            self.range_left = None

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(PUBLIC)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}"


def main(base: str, pages: list[str]) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        # A little wider than the image, so the whole top of the page is in it.
        ctx = browser.new_context(viewport={"width": 1440, "height": 752}, device_scale_factor=2,
                                  color_scheme="light", locale="sv-SE")  # fmt: skip
        page = ctx.new_page()
        for path in pages:
            page.goto(base + path, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(600)
            im = Image.open(io.BytesIO(page.screenshot())).convert("RGB").resize((1200, 627), Image.LANCZOS)
            im.save(PUBLIC / SHOTS[path], quality=88, optimize=True)
            print(PUBLIC / SHOTS[path])
        browser.close()


if __name__ == "__main__":
    asked = [a for a in sys.argv[1:] if a in SHOTS]
    site = [a for a in sys.argv[1:] if a.startswith("http")]
    main(site[0].rstrip("/") if site else serve(), asked or list(SHOTS))
