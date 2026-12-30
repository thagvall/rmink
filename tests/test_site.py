"""The public pages in deploy/vercel: links that are already out in posts must
keep working, and every link on a generated page must lead somewhere."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
DEPLOY = ROOT / "deploy" / "vercel"
PUBLIC = DEPLOY / "public"
CONFIG = json.loads((DEPLOY / "vercel.json").read_text())
REWRITES = {r["source"]: r["destination"] for r in CONFIG["rewrites"]}
PAGES = ["home-sv.html", "skola.html", "bygg.html", "filmer.html"]
# Served by FastAPI rather than public/.
APP_ROUTES = {"/app", "/rounds", "/thanks"}


def _resolves(url: str) -> bool:
    path = url.split("#")[0].split("?")[0] or "/"
    if path in APP_ROUTES or path in REWRITES:
        return path not in REWRITES or (PUBLIC / REWRITES[path].lstrip("/")).is_file()
    return (PUBLIC / path.lstrip("/")).is_file()


def test_rewrites_point_at_files():
    for source, destination in REWRITES.items():
        assert (PUBLIC / destination.lstrip("/")).is_file(), source


@pytest.mark.parametrize(
    "url",
    ["/", "/sv", "/skola", "/bygg", "/filmer", "/video", "/video/sv", "/sketch", "/sketch/sv",
     "/skiss", "/sketch/video", "/sketch/video/sv", "/ritning", "/ritning/video"],
)  # fmt: skip
def test_public_urls_exist(url):
    assert url in REWRITES


def test_the_home_page_does_not_shadow_the_app():
    # Without public/index.html, / is decided by the rewrite and `rmink web` is untouched.
    assert not (PUBLIC / "index.html").exists()


def test_video_share_pages_open_the_video():
    page = (PUBLIC / "video-sv.html").read_text(encoding="utf-8")
    assert 'location.replace("/?demo=sv")' in page


@pytest.mark.parametrize("name", PAGES + ["sketch-sv.html"])
def test_page_links_resolve(name):
    text = (PUBLIC / name).read_text(encoding="utf-8")
    links = re.findall(r'(?:href|src|data-video|data-poster)="(/[^"/][^"]*|/)"', text)
    missing = sorted({link for link in links if not _resolves(link)})
    assert links and not missing


@pytest.mark.parametrize("name", PAGES)
def test_page_is_ready_to_share(name):
    text = (PUBLIC / name).read_text(encoding="utf-8")
    assert 'rel="canonical"' in text and 'property="og:title"' in text
    image = re.search(r'og:image" content="https://rmink\.hegwaldr\.eu(/[^"]+)"', text)
    assert image and (PUBLIC / image[1].lstrip("/")).is_file()
    # A video to open with ?demo, and the source link AGPL-3.0 section 13 asks for.
    assert re.search(r'<body data-video="(/promo/|https://youtu\.be/)', text)
    assert "github.com/thagvall/rmink" in text


def test_a_film_that_moved_to_youtube_leaves_no_dead_address():
    redirects = {r["source"]: r["destination"] for r in CONFIG["redirects"]}
    moved = {old: film for old, film in redirects.items() if "youtu.be" in film}
    pages = "".join((PUBLIC / name).read_text(encoding="utf-8") for name in PAGES)
    assert len(moved) == 15
    for old, film in moved.items():
        assert not (PUBLIC / old.lstrip("/")).exists() and old not in pages and film in pages
    # The only film kept as a file is the one the web app and installed versions play.
    assert [f.name for f in PUBLIC.rglob("*.mp4")] == ["rmink-promo-sv.mp4"]
    # Nothing is fetched from YouTube until someone plays a film.
    assert not re.search(r'src="https://[^"]*youtu', pages)


def test_owner_pages_are_not_linked():
    for name in PAGES:
        assert "/rounds" not in (PUBLIC / name).read_text(encoding="utf-8")


def test_the_site_is_swedish_only():
    # The English pages are gone; their addresses and media lead to the Swedish ones.
    for page in PUBLIC.glob("*.html"):
        text = page.read_text(encoding="utf-8")
        assert '<html lang="sv"' in text and "hreflang" not in text, page.name
    assert REWRITES["/"] == REWRITES["/sv"] == "/home-sv.html"
    redirects = {r["source"]: r["destination"] for r in CONFIG["redirects"]}
    assert redirects["/promo/rmink-promo-en.mp4"] == "/promo/rmink-promo-sv.mp4"


# The contexts of "rmink för": promo/site/build.py lists them and promo/site/scenes.py draws them.


@pytest.fixture(scope="module")
def build():
    path = ROOT / "promo" / "site" / "build.py"
    spec = importlib.util.spec_from_file_location("site_build", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stones() -> dict[str, str]:
    home = (PUBLIC / "home-sv.html").read_text(encoding="utf-8")
    return dict(re.findall(r'<article class="sten" id="for-([a-z]+)">(.*?)</article>', home, re.S))


def test_every_context_has_a_scene_a_page_and_its_words(build):
    stones = _stones()
    assert list(stones) == [c["key"] for c in build.CONTEXTS] and len(stones) == 8
    home = (PUBLIC / "home-sv.html").read_text(encoding="utf-8")
    for c in build.CONTEXTS:
        stone = stones[c["key"]]
        # The scene with its people, described for the one who cannot see it.
        assert f'src="/scenes/{c["key"]}.svg" alt="{c["alt"]}"' in stone and len(c["alt"]) > 20
        assert (PUBLIC / "scenes" / f"{c['key']}.svg").is_file()
        # Their table, with a real page on the tablet and the hand in the context's sleeve.
        assert f'src="/home/{c["page"]}"' in stone and (PUBLIC / "home" / c["page"]).is_file()
        assert f'src="/hander/{c["hand"]}.webp"' in stone and c["hand"] in build.scenes.HANDS
        assert (PUBLIC / "hander" / f"{c['hand']}.webp").is_file()
        assert c["name"] in stone and c["who"] in stone and c["need"] in stone
        # The chapter row under the top leads here.
        assert f'<a href="#for-{c["key"]}">{c["short"]}</a>' in home


def test_a_context_on_its_way_promises_nothing(build):
    # The site does not promise what a visitor cannot do: only a context that is there
    # today has a link.
    stones = _stones()
    for c in build.CONTEXTS:
        stone = stones[c["key"]]
        if "href" in c:
            assert "Finns nu" in stone and f'href="{c["href"]}"' in stone
        else:
            assert "På väg" in stone and "<a " not in stone and "<button" not in stone
    assert sum("href" in c for c in build.CONTEXTS) == 6


def test_the_map_names_where_its_data_comes_from():
    assert "© OpenStreetMap-bidragsgivare" in _stones()["karta"]


def test_the_drawn_pictures_are_the_generators(build):
    # Run promo/site/build.py after a change in scenes.py: the files it writes are what is served.
    scenes = build.scenes
    for key, draw in scenes.SCENES.items():
        text = (PUBLIC / "scenes" / f"{key}.svg").read_text(encoding="utf-8")
        assert text == draw(), key
        # Vector shapes only: nothing fetched, nothing embedded.
        assert "<image" not in text and "http://" not in text.replace("http://www.w3.org/", "")
    static = ROOT / "src" / "rmink" / "web" / "static"
    assert (static / "hand.svg").read_text(encoding="utf-8") == scenes.preview()
    # The films read the same hands and people.
    assert (ROOT / "promo" / "shapes.js").read_text(encoding="utf-8") == scenes.film_shapes()
    for name in build.FONT_FILES:
        assert (static / "fonts" / name).read_bytes() == (PUBLIC / "fonts" / name).read_bytes()


def test_the_rune_stone_top_is_kept_for_the_contexts():
    # The brand allows the rounded top for picture crops, sparingly: one rule carries it.
    css = (PUBLIC / "site.css").read_text(encoding="utf-8")
    rules = [r for r in css.split("}") if "border-radius" in r and "var(--r-stone)" in r]
    assert len(rules) == 2 and all(".bild" in rule or ".spela" in rule for rule in rules)
