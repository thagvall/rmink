"""The shareable video link on the hosted site: /video (and the older /video/sv).

The page carries the link-preview tags and sends visitors on to the home page
with the demo video open (/?demo=sv).

Usage:
  python promo/make_share.py           # copy the MP4 + poster, write the page (deploy/vercel/public)
  python promo/make_share.py --shots   # share images (1200 × 627) of the built pages with the
                                       # video open, served locally (promo/site/og.py)
"""

import hashlib
import html
import io
import shutil
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
OUT = HERE / "out"
PUBLIC = HERE.parent / "deploy" / "vercel" / "public"
DEST = PUBLIC / "promo"
SITE = "https://rmink.hegwaldr.eu"
PAGE = {
    "path": "/video", "file": "video-sv.html",
    "title": "rmink: foton och handstil som riktigt reMarkable-bläck",
    "desc": "En demo på en och en halv minut: släpp in ett foto, ladda ner anteckningsboken, lägg över den till "
            "din reMarkable och sudda, flytta och rita som med din egen penna. Gratis och öppen källkod.",
    "h1": "Dina handskrivna anteckningar, som riktigt reMarkable-bläck",
}  # fmt: skip
# The video on the home page: the main promo, 4:5, with the voice. The poster is a frame of it.
VIDEO = OUT / "rmink-promo-sv-4x5-tommy.mp4"
POSTER_AT = 33.5
TARGET = "/?demo=sv"

TEMPLATE = """<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{site}{path}">
<meta property="og:type" content="website">
<meta property="og:locale" content="sv_SE">
<meta property="og:site_name" content="rmink">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{site}{path}">
<meta property="og:image" content="{site}/promo/{image}">
<meta property="og:image:secure_url" content="{site}/promo/{image}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="627">
<meta property="og:image:alt" content="{h1}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{site}/promo/{image}">
<meta name="theme-color" content="#0B1F3A">
<script>location.replace("{target}");</script>
<style>body {{ margin: 0; background: #0E1A2B; color: #E8EEF6; font: 17px/1.5 system-ui, sans-serif; padding: 32px 16px; }} a {{ color: #FFD633; }}</style>
</head>
<body>
<!-- Link previews read the tags above; people go on to the home page with the video open. -->
<p><a href="{target}">{h1}</a></p>
</body>
</html>
"""


def page() -> Path:
    t = {k: html.escape(v) for k, v in PAGE.items()}
    # The newest share image; its name carries a content hash so that LinkedIn
    # fetches it instead of a cached one.
    shots = sorted(DEST.glob("og-sv-*.jpg"), key=lambda f: f.stat().st_mtime)
    image = shots[-1].name if shots else "og-sv.jpg"
    out = TEMPLATE.format(target=TARGET, site=SITE, path=t["path"], title=t["title"], desc=t["desc"],
                          h1=t["h1"], image=image)  # fmt: skip
    path = PUBLIC / t["file"]
    path.write_text(out)
    return path


def poster() -> Path:
    """A frame of the video as the picture shown before it plays."""
    import subprocess

    dest = DEST / "poster-sv.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(POSTER_AT), "-i", str(VIDEO), "-frames:v", "1",
                    "-q:v", "3", str(dest)], check=True)  # fmt: skip
    return dest


# Frame of the video shown in the share image (the note recoloured on the tablet).
SHOT_AT = 40
# Where the play button sits, as fractions of the video frame.
PLAY_AT = (0.5, 0.56)
PLAY_SIZE = 96
PLAY_OVERLAY = """
  const v = document.querySelector('#video-dialog video');
  v.pause(); v.muted = true; v.removeAttribute('controls'); v.preload = 'auto';
  await new Promise(r => { if (v.readyState >= 1) r(); else v.addEventListener('loadedmetadata', r, {once: true}); });
  v.currentTime = %s;
  await new Promise(r => v.addEventListener('seeked', r, {once: true}));
  v.pause();
  document.activeElement.blur();
  const play = document.createElement('div');
  const [fx, fy, size] = %s;
  play.innerHTML = `<svg viewBox="0 0 100 100" width="${size}" height="${size}"><circle cx="50" cy="50" r="48" fill="rgba(29,29,27,.82)"/><path d="M40 30 L72 50 L40 70 Z" fill="#fff"/></svg>`;
  const r = v.getBoundingClientRect();
  Object.assign(play.style, { position: 'fixed', left: (r.left + r.width * fx - size / 2) + 'px', top: (r.top + r.height * fy - size / 2) + 'px', zIndex: 99 });
  v.closest('dialog').appendChild(play);
"""


def site_shot(dest: Path, base: str = SITE) -> Path:
    """The site with the video dialog open, as a 1200 × 627 share image."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 836}, device_scale_factor=0.75)
        page.goto(f"{base}{TARGET}")
        page.wait_for_selector("#video-dialog[open]")
        page.evaluate("async () => {" + PLAY_OVERLAY % (SHOT_AT, [*PLAY_AT, PLAY_SIZE]) + "}")
        page.wait_for_timeout(800)
        png = page.screenshot()
        browser.close()
    Image.open(io.BytesIO(png)).convert("RGB").save(dest, quality=90)
    return dest


if __name__ == "__main__":
    import sys

    if "--shots" not in sys.argv:
        DEST.mkdir(parents=True, exist_ok=True)
        shutil.copy(VIDEO, DEST / "rmink-promo-sv.mp4")
        print(poster(), page())
    else:
        # Share images: the built home page with the video open. public/og.jpg
        # overrides the app's own /og.jpg.
        sys.path.insert(0, str(HERE / "site"))
        from og import serve

        base = serve()
        print(site_shot(PUBLIC / "og.jpg", base))
        for old in DEST.glob("og-sv*.jpg"):
            old.unlink()
        tmp = site_shot(DEST / "og-sv.jpg", base)
        named = DEST / f"og-sv-{hashlib.sha1(tmp.read_bytes()).hexdigest()[:8]}.jpg"
        tmp.rename(named)
        print(named, page())
