import io
import re
import zipfile

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from rmink.web.app import Limits, create_app  # noqa: E402


@pytest.fixture
def client():
    return TestClient(create_app(Limits(2_000_000, 3, 5, 60, 1)))


def _upload(path, name=None):
    return ("files", (name or path.name, path.read_bytes()))


def test_index_and_metadata(client):
    r = client.get("/")
    assert r.status_code == 200 and "rmink" in r.text
    devices = client.get("/api/devices").json()
    assert {d["key"] for d in devices} >= {"rm2", "pure", "pro", "move"}
    assert client.get("/api/limits").json()["max_files"] == 3


def test_tool_is_at_app_too(client):
    """The hosted site has its home page at /, so the tool needs its own URL."""
    r = client.get("/app")
    assert r.status_code == 200 and 'id="drop"' in r.text and "{{base}}" not in r.text
    assert 'id="drop"' in client.get("/").text


def test_preview_returns_page_images(client, examples):
    r = client.post(
        "/api/preview",
        files=[_upload(examples["photo"]), _upload(examples["svg"])],
        data={"device": "pro", "simplify": "0.8"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["device"] == "pro" and len(body["pages"]) == 2
    assert body["pages"][0]["label"] == "handwriting.jpg"
    assert body["pages"][0]["image"].startswith("data:image/png;base64,")
    assert all(p["strokes"] > 0 for p in body["pages"])


def test_convert_downloads_rmdoc(client, examples):
    r = client.post(
        "/api/convert",
        files=[_upload(examples["pdf"])],
        data={"name": "My notes", "pages": "1"},
    )
    assert r.status_code == 200, r.text
    assert "My%20notes.rmdoc" in r.headers["content-disposition"]
    # application/zip makes Safari unpack the notebook into a folder.
    assert r.headers["content-type"] == "application/octet-stream"
    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        assert sum(n.endswith(".rm") for n in zf.namelist()) == 1
        meta = next(n for n in zf.namelist() if n.endswith(".metadata"))
        assert b'"My notes"' in zf.read(meta)


def test_rejects_bad_input(client, examples, tmp_path):
    bad = tmp_path / "x.exe"
    bad.write_bytes(b"MZ")
    assert client.post("/api/preview", files=[_upload(bad)]).status_code == 415

    r = client.post("/api/preview", files=[_upload(examples["svg"])], data={"device": "kindle"})
    assert r.status_code == 422 and "kindle" in r.json()["detail"]

    r = client.post("/api/preview", files=[_upload(examples["svg"])] * 4)
    assert r.status_code == 413

    big = tmp_path / "big.png"
    big.write_bytes(b"0" * 2_100_000)
    assert client.post("/api/preview", files=[_upload(big)]).status_code == 413


def test_page_limit(client, examples):
    r = client.post("/api/preview", files=[_upload(examples["pdf"])] * 3)
    assert r.status_code == 413 and "gränsen" in r.json()["detail"]


def test_support_links_follow_env(client, monkeypatch):
    monkeypatch.setenv("RMINK_SUPPORT_URL", "https://buy.stripe.com/test_abc")
    monkeypatch.setenv("RMINK_SOURCE_URL", "https://github.com/example/rmink")
    limits = client.get("/api/limits").json()
    assert limits["support_url"] == "https://buy.stripe.com/test_abc"
    assert limits["source_url"] == "https://github.com/example/rmink"
    assert limits["demo_url"].endswith("rmink-promo-sv.mp4")

    monkeypatch.setenv("RMINK_SUPPORT_URL", "")
    assert client.get("/api/limits").json()["support_url"] == ""

    assert 'id="support-btn"' in client.get("/").text
    r = client.get("/thanks")
    assert r.status_code == 200 and "Tack!" in r.text


def test_the_tool_looks_like_the_rest_of_the_site(client):
    """Hegwaldr's colours and typefaces, the hand in the empty preview and the logo in the foot."""
    page = client.get("/app").text
    assert "{{" not in page
    for value in ("#0E1A2B", "#0B1F3A", "#FFD633", "#1F4E8C", "Barlow Semi Condensed", "Inter"):
        assert value in page, value
    assert 'class="hand-pic"' in page and 'aria-label="Hegwaldr"' in page and "rmink av" in page
    thanks = client.get("/thanks").text
    assert "{{" not in thanks and 'aria-label="Hegwaldr"' in thanks and "#FFD633" in thanks


def test_the_fonts_come_with_the_package(client):
    """`rmink web` has no site around it, so the tool serves its own typefaces."""
    pages = client.get("/app").text + client.get("/thanks").text
    names = set(re.findall(r'url\("/fonts/([^"]+)"\)', pages))
    assert len(names) == 5
    for name in names:
        r = client.get(f"/fonts/{name}")
        assert r.status_code == 200 and r.headers["content-type"] == "font/woff2"
        assert r.content[:4] == b"wOF2"
    # Only the fonts: not the licence texts beside them, and nothing outside the folder.
    assert client.get("/fonts/LICENSE-inter.txt").status_code == 404
    assert client.get("/fonts/saknas.woff2").status_code == 404
    assert client.get("/fonts/..%2Fog.jpg").status_code == 404


def test_repair_endpoint(client, examples, tmp_path):
    good = client.post("/api/convert", files=[_upload(examples["svg"])]).content
    broken = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(good)) as zin, zipfile.ZipFile(broken, "w") as zout:
        for n in zin.namelist():
            zout.writestr(f"logo/{n}", zin.read(n))
            zout.writestr(f"__MACOSX/logo/._{n.rsplit('/', 1)[-1]}", b"junk")
    r = client.post("/api/repair", files={"file": ("logo.rmdoc.zip", broken.getvalue())})
    assert r.status_code == 200, r.text
    assert "logo.rmdoc" in r.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(good)) as a, zipfile.ZipFile(io.BytesIO(r.content)) as b:
        assert sorted(a.namelist()) == sorted(b.namelist())

    r = client.post("/api/repair", files={"file": ("x.zip", b"not a zip")})
    assert r.status_code == 422


def test_index_has_link_preview_tags(client):
    html = client.get(
        "/", headers={"x-forwarded-proto": "https", "x-forwarded-host": "ink.example"}
    ).text
    assert '<meta property="og:image" content="https://ink.example/og.jpg">' in html
    assert "{{base}}" not in html
    r = client.get("/og.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"


def test_preview_styles_and_shading(client, tmp_path):
    from PIL import Image

    img = tmp_path / "ramp.png"
    Image.linear_gradient("L").resize((300, 400)).convert("RGB").save(img)
    r = client.post("/api/preview-styles", files=[_upload(img)], data={"width": "3"})
    assert r.status_code == 200, r.text
    styles = r.json()["styles"]
    assert [s["style"] for s in styles][:2] == ["none", "stipple"]
    assert all(s["image"].startswith("data:image/png;base64,") for s in styles)

    r = client.post(
        "/api/preview-styles", files=[_upload(img)], data={"width": "3", "styles": "pencil,hatch"}
    )
    assert [s["style"] for s in r.json()["styles"]] == ["pencil", "hatch"]
    bad = client.post("/api/preview-styles", files=[_upload(img)], data={"styles": "x"})
    assert bad.status_code == 422

    r = client.post(
        "/api/preview",
        files=[_upload(img)],
        data={"shading": "hatch", "width": "3", "pen": "pencil"},
    )
    assert r.status_code == 200, r.text
    # Hatching joins lines into a few long zig-zags, so count points.
    assert r.json()["pages"][0]["points"] > 200
    assert (
        client.post("/api/preview", files=[_upload(img)], data={"shading": "x"}).status_code == 422
    )


def test_typed_notebook_name_keeps_its_dots(client, examples):
    r = client.post("/api/convert", files=[_upload(examples["svg"])], data={"name": "Test 2.15.0"})
    assert r.status_code == 200
    assert "Test%202.15.0.rmdoc" in r.headers["content-disposition"]
