"""The shareable video link on the hosted site: /video (and the older /video/sv).

The page carries the link-preview tags and sends visitors on to the home page
with the long film open (/?demo=sv).

Usage:
  python promo/make_share.py           # copy the MP4 + poster, write the page (deploy/vercel/public)
  python promo/make_share.py --shots   # the share image (1200 × 627): the film's thumbnail on
                                       # YouTube with a play button
"""

import hashlib
import html
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).parent
OUT = HERE / "out"
PUBLIC = HERE.parent / "deploy" / "vercel" / "public"
DEST = PUBLIC / "promo"
SITE = "https://rmink.hegwaldr.eu"
PAGE = {
    "path": "/video", "file": "video-sv.html",
    "title": "rmink: foton och handstil som riktigt reMarkable-bläck",
    "desc": "En film på knappt sex minuter: foton, konst, skola, bygg och kalender blir riktiga pennstreck på din "
            "reMarkable, och det du skriver för hand lever vidare. Gratis och öppen källkod.",
    "h1": "Dina handskrivna anteckningar, som riktigt reMarkable-bläck",
}  # fmt: skip
# The video the web app and installed versions play: the main promo, 4:5, with the voice.
# The poster is a frame of it.
VIDEO = OUT / "rmink-promo-sv-4x5-tommy2.mp4"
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


# The film /video opens, by its thumbnail (promo/youtube/bygg.py), and where the play
# button sits on it, as fractions of the image: clear of the words and the face.
THUMB = HERE.parent / "output" / "youtube" / "1 En penna. Nio världar" / "miniatyr.jpg"
PLAY_AT = (0.915, 0.8)
PLAY_SIZE = 112


def share_shot(dest: Path, thumb: Path = THUMB, play_at: tuple[float, float] = PLAY_AT) -> Path:
    im = Image.open(thumb).convert("RGB")
    im = im.resize((2400, round(im.height * 2400 / im.width)), Image.LANCZOS)
    top = (im.height - 1254) // 2
    im = im.crop((0, top, 2400, top + 1254))
    d = ImageDraw.Draw(im)
    x, y, r = play_at[0] * 2400, play_at[1] * 1254, PLAY_SIZE
    d.ellipse((x - r, y - r, x + r, y + r), fill="#FFD633")
    d.polygon([(x - r * 0.3, y - r * 0.46), (x + r * 0.5, y), (x - r * 0.3, y + r * 0.46)], fill="#0F2240")
    im.resize((1200, 627), Image.LANCZOS).save(dest, quality=90, optimize=True)
    return dest


if __name__ == "__main__":
    import sys

    if "--shots" not in sys.argv:
        DEST.mkdir(parents=True, exist_ok=True)
        shutil.copy(VIDEO, DEST / "rmink-promo-sv.mp4")
        print(poster(), page())
    else:
        for old in DEST.glob("og-sv*.jpg"):
            old.unlink()
        tmp = share_shot(DEST / "og-sv.jpg")
        named = DEST / f"og-sv-{hashlib.sha1(tmp.read_bytes()).hexdigest()[:8]}.jpg"
        tmp.rename(named)
        print(named, page())
