"""Render the 3D film to MP4, or still frames to look at.

Usage (from the repo root, with the project venv):
  python promo/3d-video/render.py --stills 5,30,60          # out/3d-stills.png
  python promo/3d-video/render.py --stills 70 --full        # out/3d-still-70.png, 1920 x 1080
  python promo/3d-video/render.py                           # out/rmink-3d-sv-16x9.mp4
  FILM=sigurd python promo/3d-video/render.py               # out/rmink-3d-sigurd-sv-16x9.mp4

Three.js (npm install three) lies in promo/out/assets/three, and the pages come from
pages.py. Chrome renders on the graphics card, in WORKERS browsers at a time, each its
own part of the film; every frame is a pure function of its time.
"""

import argparse
import functools
import http.server
import io
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

PROMO = Path(__file__).resolve().parent.parent
OUT = PROMO / "out"
FPS, W, H, WORKERS = 30, 1920, 1080, 3
FILM = os.environ.get("FILM", "")     # FILM=sigurd: the short film of that folder
NAME = f"3d-{FILM}" if FILM else "3d"
SCENES = json.loads((Path(__file__).parent / FILM / "timeline.json").read_text())
SECONDS = sum((s["to"] - s["from"]) / s["rate"] for s in SCENES)


def serve() -> int:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(PROMO))
    class Server(http.server.ThreadingHTTPServer):
        request_queue_size = 64   # the page asks for all its pictures at once

    server = Server(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def open_page(p):
    browser = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "404" not in m.text else None)
    page.goto(f"http://127.0.0.1:{serve()}/3d-video/video.html" + (f"?film={FILM}" if FILM else ""))
    for _ in range(240):
        if errors:
            raise SystemExit("page errors:\n" + "\n".join(errors)[:3000])
        if page.evaluate("window.ready === true"):
            return browser, page, errors
        time.sleep(0.5)
    raise SystemExit("the page was never ready")


def frame(page, t: float) -> bytes:
    page.evaluate("t => window.seek(t)", t)
    return page.screenshot(type="jpeg", quality=95)


def stills(times: list[float], full: bool) -> None:
    with sync_playwright() as p:
        browser, page, errors = open_page(p)
        print(page.evaluate("window.gpu"))
        t0 = time.time()
        ims = [Image.open(io.BytesIO(frame(page, t))) for t in times]
        print(f"{(time.time() - t0) / len(times):.2f} s a frame")
        browser.close()
    if errors:
        print("\n".join(errors)[:3000])
    if full:
        for t, im in zip(times, ims, strict=True):
            im.save(OUT / f"3d-still-{t:g}.png")
        return
    cols = 3
    sheet = Image.new("RGB", (cols * 650, (len(ims) + cols - 1) // cols * 370), "#777")
    for i, im in enumerate(ims):
        sheet.paste(im.resize((640, 360), Image.LANCZOS), ((i % cols) * 650, i // cols * 370))
    sheet.save(OUT / "3d-stills.png")


def part(args: tuple[int, int, int]) -> str:
    k, a, b = args
    path = OUT / f"{NAME}-part-{k:02d}.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
           "-vf", "scale=out_range=tv,format=yuv420p", "-color_range", "tv", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-profile:v", "high", str(path)]  # fmt: skip
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with sync_playwright() as p:
        browser, page, errors = open_page(p)
        for i in range(a, b):
            ff.stdin.write(frame(page, i / FPS))
        browser.close()
    ff.stdin.close()
    if ff.wait() or errors:
        raise RuntimeError("; ".join(errors)[:2000] or "ffmpeg failed")
    print(f"part {k}: {a / FPS:.0f}-{b / FPS:.0f} s", flush=True)
    return str(path)


def video(only: str | None) -> None:
    n, size = round(SECONDS * FPS), 10 * FPS
    jobs = [(k, a, min(n, a + size)) for k, a in enumerate(range(0, n, size))]
    if only:
        want = {int(x) for x in only.split(",")}
        todo = [j for j in jobs if j[0] in want]
    else:
        todo = jobs
    with ProcessPoolExecutor(WORKERS) as pool:
        list(pool.map(part, todo))
    listing = OUT / f"{NAME}-parts.txt"
    listing.write_text("".join(f"file '{NAME}-part-{k:02d}.mp4'\n" for k, _, _ in jobs))
    path = OUT / f"rmink-{NAME}-sv-16x9.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
                    "-movflags", "+faststart", str(path)], check=True)  # fmt: skip
    print(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", help="comma-separated times in seconds")
    ap.add_argument("--full", action="store_true", help="each still in full size")
    ap.add_argument("--parts", help="render only these parts of 10 s, from 0, and join all")
    a = ap.parse_args()
    if a.stills:
        stills([float(x) for x in a.stills.split(",")], a.full)
    else:
        video(a.parts)
