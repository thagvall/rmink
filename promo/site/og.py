"""Share images for the home page, /skola and /bygg: the page with its video
open, 1200 × 627. Without an address it serves deploy/vercel/public itself,
with the rewrites in vercel.json; or pass the address of a running site:

    python promo/site/og.py
    python promo/site/og.py https://rmink.hegwaldr.eu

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
# Page, seconds into its video, output file.
SHOTS = [
    ("/?demo", 40, "og.jpg"),
    ("/skola?demo", 16, "promo/skola/og.jpg"),
    ("/bygg?demo", 14, "promo/bygg/og.jpg"),
]
SEEK = """async (t) => {
  const v = document.querySelector('#video-dialog video');
  v.pause();
  if (v.readyState < 1) await new Promise((r) => v.addEventListener('loadedmetadata', r, { once: true }));
  v.currentTime = t;
  await new Promise((r) => v.addEventListener('seeked', r, { once: true }));
  v.controls = false;
  document.activeElement.blur();
  const play = document.createElement('div');
  play.innerHTML = `<svg viewBox="0 0 100 100" width="120" height="120"><circle cx="50" cy="50" r="48" fill="rgba(29,29,27,.82)"/><path d="M40 30 L72 50 L40 70 Z" fill="#fff"/></svg>`;
  const r = v.getBoundingClientRect();
  Object.assign(play.style, { position: 'fixed', left: (r.left + r.width / 2 - 60) + 'px', top: (r.top + r.height / 2 - 60) + 'px' });
  v.closest('dialog').appendChild(play);
}"""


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


def main(base: str) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 1600, "height": 836}, device_scale_factor=0.75,
                                  color_scheme="light", locale="sv-SE")  # fmt: skip
        page = ctx.new_page()
        for path, at, name in SHOTS:
            page.goto(base + path)
            page.wait_for_selector("#video-dialog[open]")
            page.evaluate(SEEK, at)
            page.wait_for_timeout(600)
            png = page.screenshot()
            Image.open(io.BytesIO(png)).convert("RGB").save(PUBLIC / name, quality=88, optimize=True)
            print(PUBLIC / name)
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else serve())
