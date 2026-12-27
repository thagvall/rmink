"""Render the film "Bastun i 3D" (the hand drawing, r01, the model and the questions), 16:9.

  python promo/bastu-3d-video/render.py --stills 5,30,60     # promo/out/bastu-3d-stills.png
  python promo/bastu-3d-video/render.py                      # promo/out/rmink-bastu-3d-sv-16x9.mp4

`pages.py` first writes what it shows; the voice is read by promo/voice_klon.py.
RMINK_PARTS=2 films in that many browsers at once.
"""

import argparse
import functools
import http.server
import io
import os
import subprocess
import threading
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

PROMO = Path(__file__).resolve().parent.parent
OUT = PROMO / "out"
FPS, W, H = 30, 1920, 1080


def serve() -> int:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(PROMO)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


def open_page(p):
    browser = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
    page.on("pageerror", lambda e: print("page error:", e, flush=True))
    page.on("console", lambda m: print("console:", m.text, flush=True) if m.type == "error" else None)
    page.goto(f"http://127.0.0.1:{serve()}/bastu-3d-video/video.html?w={W}&h={H}")
    page.wait_for_function("window.ready === true", timeout=60000)
    return browser, page


def frame(page, t: float) -> bytes:
    page.evaluate("t => window.seek(t)", t)
    return page.screenshot(type="jpeg", quality=92)


def stills(times: list[float]) -> Path:
    with sync_playwright() as p:
        browser, page = open_page(p)
        imgs = [Image.open(io.BytesIO(frame(page, t))) for t in times]
        browser.close()
    if len(imgs) == 1:
        imgs[0].save(OUT / "bastu-3d-stills.png")
        return OUT / "bastu-3d-stills.png"
    cols = min(3, len(imgs))
    sheet = Image.new("RGB", (cols * 970, (len(imgs) + cols - 1) // cols * 550), "#777")
    for i, im in enumerate(imgs):
        sheet.paste(im.resize((960, 540)), (i % cols * 970, i // cols * 550))
    sheet.save(OUT / "bastu-3d-stills.png")
    return OUT / "bastu-3d-stills.png"


def part(job: tuple[int, int, int]) -> Path:
    k, first, last = job
    path, tmp = OUT / f"bastu-3d/part{k}.mp4", OUT / f"bastu-3d/part{k}.tmp.mp4"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
         "-vf", "scale=out_range=tv,format=yuv420p", "-color_range", "tv", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-pix_fmt", "yuv420p", "-profile:v", "high", str(tmp)], stdin=subprocess.PIPE)  # fmt: skip
    with sync_playwright() as p:
        browser, page = open_page(p)
        for i in range(first, last):
            ff.stdin.write(frame(page, i / FPS))
            if i % 150 == 0:
                print(f"{i / FPS:5.1f}s", flush=True)
        browser.close()
    ff.stdin.close()
    if ff.wait():
        raise RuntimeError("ffmpeg failed")
    tmp.rename(path)
    return path


def video() -> Path:
    with sync_playwright() as p:
        browser, page = open_page(p)
        total = round(page.evaluate("window.DURATION") * FPS)
        browser.close()
    n = int(os.environ.get("RMINK_PARTS", "2"))
    cuts = [round(total * k / n) for k in range(n + 1)]
    with ProcessPoolExecutor(n) as pool:
        parts = list(pool.map(part, [(k, cuts[k], cuts[k + 1]) for k in range(n)]))
    names = OUT / "bastu-3d/parts.txt"
    names.write_text("".join(f"file '{p.name}'\n" for p in parts))
    out = OUT / "rmink-bastu-3d-sv-16x9.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(names), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-shortest", "-c:v", "copy", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)], check=True)  # fmt: skip
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", help="comma-separated times in seconds")
    a = ap.parse_args()
    print(stills([float(x) for x in a.stills.split(",")]) if a.stills else video())
