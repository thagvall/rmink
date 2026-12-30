"""The sketch-to-drawing entry on the hosted site, next to the image-to-ink app.

Pages (static files in deploy/vercel/public, routed in vercel.json):
  /ritning                            the interactive demo, with "Se videon"
  /ritning?demo                       the same with the video open in a dialog
  /ritning/video                      share link: link-preview tags for LinkedIn
The older addresses /sketch, /sketch/sv, /skiss, /sketch/video and
/sketch/video/sv serve the same pages (vercel.json).
                                      and other sites, then on to the page with
                                      the video open

The site is in Swedish only; the older Swedish addresses serve the same pages.

The app's own start page is not touched.

Usage (from the repo root, after building promo/sketch-demo and rendering the
videos with render.py):
  python promo/sketch-video/make_site.py           # pages, poster
  python promo/sketch-video/make_site.py --shots   # the share image, then the pages
                                                   # again
"""

import hashlib
import html
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMO = HERE.parent
DEMO = PROMO / "sketch-demo"
OUT = PROMO / "out"
PUBLIC = PROMO.parent / "deploy" / "vercel" / "public"
MEDIA = PUBLIC / "promo" / "sketch"
SITE = "https://rmink.hegwaldr.eu"

PAGE = {
    "file": "sketch-sv.html", "path": "/ritning", "template": "template.html",
    "title": "rmink: från handritning till digital ritning",
    "desc": "Rita en 2D-ritning på din reMarkable, få tillbaka en digital ritning och markera den i omgångar. "
            "En interaktiv demo och en video på 2,5 minuter. Gratis och öppen källkod.",
    "share_file": "sketch-video-sv.html", "share_path": "/ritning/video",
    "share_title": "rmink: från handritning till digital ritning (video)",
    "share_desc": "En video på 2,5 minuter: en handritning på en reMarkable blir en digital ritning, markeras i "
                  "omgångar, delas upp i varianter och detaljer och exporteras. Gratis och öppen källkod.",
    "app": "Bild till bläck", "watch": "Se videon",
    "videos": "Videon", "youtube": "Se på YouTube",
    "close": "Stäng",
}  # fmt: skip
# The video is on YouTube; the poster comes from the same film in promo/out, the share
# image from its thumbnail there (promo/youtube/bygg.py), with a play button.
YOUTUBE = "b9jVbzC_mJU"
VIDEO = "rmink-sketch-sv-16x9-tommy2.mp4"
THUMB = PROMO.parent / "output" / "youtube" / "9 Från handritning till digital ritning" / "miniatyr.jpg"
PLAY_AT = (0.735, 0.86)
POSTER_AT = 6  # seconds into the video

HEAD = """<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{site}{path}">
<meta property="og:type" content="website">
<meta property="og:locale" content="sv_SE">
<meta property="og:site_name" content="rmink">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{site}{path}">
<meta property="og:image" content="{site}/promo/sketch/{image}">
<meta property="og:image:secure_url" content="{site}/promo/sketch/{image}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="627">
<meta property="og:image:alt" content="{title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{site}/promo/sketch/{image}">
{fonts}
"""

SITE_CSS = """
<style>
[hidden] { display: none !important; }
img { max-width: 100%; }
.sitebar { display: flex; flex-wrap: wrap; gap: 10px 18px; align-items: center; justify-content: space-between; }
.sitebar .home { font-weight: 800; color: var(--ink); text-decoration: none; font-family: var(--display); font-size: 1.6rem; line-height: 1; }
.sitebar .home span { color: var(--muted); font-weight: 500; font-size: .92rem; margin-left: 8px; }
.sitebar nav { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.sitebar nav a { color: var(--accent); font-size: .92rem; }
.videos { display: grid; gap: 10px; }
.videos .links { display: flex; flex-wrap: wrap; gap: 8px 22px; }
.videos a { color: var(--accent); }
#demo { border: 0; padding: 12px; background: #0E1A2B; color: #E8EEF6; border-radius: 16px; width: min(94vw, 1280px, calc((92vh - 52px) * 16 / 9)); }
#demo::backdrop { background: rgb(8 16 28 / .86); }
#demo .vbar2 { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; }
#demo .close { background: #FFD633; color: #0F2240; border: 0; border-radius: 999px; width: 40px; height: 40px; font-size: 22px; cursor: pointer; }
#demo iframe { display: block; border: 0; width: 100%; aspect-ratio: 16 / 9; background: #0B1F3A; border-radius: 12px; }
</style>
"""

NAV = """
    <div class="sitebar">
      <a class="home" href="{home}">rmink</a>
      <nav>
        <a href="/app">{app}</a>
        <a href="/skola">rmink skola</a>
        <a href="/bygg">rmink bygg</a>
        <button class="btn primary" type="button" id="watch">▶ {watch}</button>
      </nav>
    </div>
"""

VIDEOS = """
  <section class="videos" id="videor">
    <h3>{videos}</h3>
    <div class="links">
      <a href="https://youtu.be/{id}">{youtube}</a>
    </div>
  </section>
"""

DIALOG = """
<dialog id="demo" aria-label="{watch}">
  <div class="vbar2">
    <span></span>
    <button type="button" class="close" aria-label="{close}" autofocus>×</button>
  </div>
  <iframe title="{watch}" allow="autoplay; encrypted-media; fullscreen; picture-in-picture"
    referrerpolicy="strict-origin-when-cross-origin"></iframe>
</dialog>
<script>
(() => {{
  // The video plays from YouTube in a dialog, as on the home page: nothing is fetched
  // from there before someone asks for it. ?demo opens it on load, so a link can go
  // straight to the video.
  const dlg = document.getElementById("demo"), frame = dlg.querySelector("iframe");
  const params = new URLSearchParams(location.search);
  const open = () => {{
    if (!dlg.open) dlg.showModal();
    frame.src = "https://www.youtube-nocookie.com/embed/{id}?autoplay=1&playsinline=1&rel=0&hl=sv";
  }};
  document.getElementById("watch").addEventListener("click", open);
  dlg.querySelector(".close").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => {{ if (e.target === dlg) dlg.close(); }});
  dlg.addEventListener("close", () => {{
    frame.removeAttribute("src");
    if (params.has("demo")) history.replaceState(null, "", location.pathname + location.hash);
  }});
  if (params.has("demo")) open();
}})();
</script>
"""

SHARE = """<!doctype html>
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
<meta property="og:image" content="{site}/promo/sketch/{image}">
<meta property="og:image:secure_url" content="{site}/promo/sketch/{image}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="627">
<meta property="og:image:alt" content="{title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{site}/promo/sketch/{image}">
<script>location.replace("{target}");</script>
<style>body {{ margin: 0; background: #0E1A2B; color: #E8EEF6; font: 17px/1.5 system-ui, sans-serif; padding: 32px 16px; }} a {{ color: #FFD633; }}</style>
</head>
<body>
<!-- Link previews read the tags above; people go on to the page with the video open. -->
<p><a href="{target}">{title}</a></p>
</body>
</html>
"""


def share_image() -> str:
    """The newest share image; its name carries a content hash so LinkedIn
    fetches it instead of a cached one."""
    shots = sorted(MEDIA.glob("og-sv-*.jpg"), key=lambda f: f.stat().st_mtime)
    return shots[-1].name if shots else "poster-sv.jpg"


def data_filled(template: str) -> str:
    s = (DEMO / template).read_text()
    for n, name in ((5, "data5.json"), (4, "data4.json"), (3, "data3.json"), (2, "data2.json")):
        s = s.replace(f"__DATA{n}__", (DEMO / name).read_text())
    return s.replace("__DATA__", (DEMO / "data.json").read_text())


def page() -> Path:
    c = PAGE
    e = {k: html.escape(v) for k, v in c.items()}
    s = data_filled(c["template"])
    head_part, rest = s[: s.index("<style>")], s[s.index("<style>") :]
    # The template's own <title> and artifact meta give way to the site head.
    fonts = "\n".join(ln for ln in head_part.splitlines() if ln.startswith(("<link", '<meta name="theme-color"')))
    out = HEAD.format(site=SITE, path=c["path"], title=e["title"], desc=e["desc"],
                      image=share_image(), fonts=fonts)  # fmt: skip
    style_end = rest.index("</style>") + len("</style>")
    out += rest[:style_end] + SITE_CSS + "</head>\n<body>\n"
    body = rest[style_end:]
    nav = NAV.format(home="/", app=e["app"], watch=e["watch"])
    marker = "<header>\n"
    assert marker in body
    body = body.replace(marker, marker + nav, 1)
    footer = "  <footer>"
    assert footer in body
    body = body.replace(
        footer, VIDEOS.format(videos=e["videos"], youtube=e["youtube"], id=YOUTUBE) + "\n" + footer, 1
    )
    out += body + DIALOG.format(watch=e["watch"], close=e["close"], id=YOUTUBE) + "</body>\n</html>\n"
    path = PUBLIC / c["file"]
    path.write_text(out)
    return path


def share_page() -> Path:
    c = PAGE
    out = SHARE.format(site=SITE, path=c["share_path"], title=html.escape(c["share_title"]),
                       desc=html.escape(c["share_desc"]), image=share_image(), target=f"{c['path']}?demo")  # fmt: skip
    path = PUBLIC / c["share_file"]
    path.write_text(out)
    return path


def media() -> None:
    MEDIA.mkdir(parents=True, exist_ok=True)
    # A frame of the video.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(POSTER_AT), "-i", str(OUT / VIDEO),
                    "-frames:v", "1", "-q:v", "3", str(MEDIA / "poster-sv.jpg")], check=True)  # fmt: skip


def shots() -> None:
    """The share image (1200 × 627): the film's thumbnail on YouTube with a play button,
    made as the one for /video (promo/make_share.py)."""
    sys.path.insert(0, str(PROMO))
    from make_share import share_shot

    for old in MEDIA.glob("og-sv*.jpg"):
        old.unlink()
    tmp = share_shot(MEDIA / "og-sv.jpg", THUMB, PLAY_AT)
    named = MEDIA / f"og-sv-{hashlib.sha1(tmp.read_bytes()).hexdigest()[:8]}.jpg"
    tmp.rename(named)
    print(named)


if __name__ == "__main__":
    if "--shots" in sys.argv:
        shots()
    else:
        media()
    print(page(), share_page())
