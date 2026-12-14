"""Samordnarens pärm: the example, what it works out, and its pages and zones."""

from __future__ import annotations

import datetime as dt

import pymupdf
import pytest
from typer.testing import CliRunner

from rmink.beredskap import calc
from rmink.beredskap.build import STRIP, TABS, TOP, build_pdf, chunks, embedded, nice
from rmink.beredskap.load import BeredskapError, load
from rmink.beredskap.model import (
    EMBEDDED,
    KOMPETENSER,
    PRODUKTOMRADEN,
    RESURSER,
    MapView,
    Parm,
    Vara,
)
from rmink.cli import app
from rmink.devices import get_device
from rmink.forms.build import CLOSE, LEFT
from rmink.workbook.build import page_size

RM2 = get_device("rm2")


@pytest.fixture(scope="module")
def built() -> tuple[Parm, pymupdf.Document]:
    parm = load()
    doc = pymupdf.open(stream=build_pdf(parm, RM2), filetype="pdf")
    return parm, doc


def test_the_example_loads():
    p = load()
    assert p.tp.namn == "Björkbacken" and p.built == dt.date(2026, 12, 14)
    assert [h.id for h in p.hushall] == ["H1", "H2", "H3", "H4", "H5", "H6"]
    assert sum(h.personer() for h in p.hushall) == 17
    assert [(plats.id, plats.gemensam, len(plats.varor)) for plats in p.lager] == [
        ("A", True, 14),
        ("B", True, 11),
    ]
    assert {v.omrade for plats in p.lager for v in plats.varor} == set(PRODUKTOMRADEN)
    assert len(p.behov) == 6 and 10 <= len(p.markorer) <= 12
    assert p.hus("H1").antal() == "2 vuxna · 2 barn · 1 djur"
    assert all(k in KOMPETENSER for h in p.hushall for k in h.kompetenser)
    assert all(r in RESURSER for h in p.hushall for r in h.resurser)


def test_a_file_with_an_unknown_area_is_refused(tmp_path):
    path = tmp_path / "tp.toml"
    path.write_text(
        '[tp]\nnamn = "X"\n[[hushall]]\nnamn = "A"\n[[behov]]\nhushall = "H1"\nomrade = "luft"\n',
        "utf-8",
    )
    with pytest.raises(BeredskapError, match="okänt område"):
        load(path)
    path.write_text("[hushall]\n", "utf-8")
    with pytest.raises(BeredskapError, match="saknar"):
        load(path)


def test_days_follow_the_apps_rules():
    p = load()
    h1 = p.hus("H1")  # two adults, two children and a dog: 4.25 persons of water
    assert calc.water_per_day(h1) == pytest.approx(12.75)
    assert calc.hushall_dygn(h1)["vatten"] == pytest.approx(60 / 12.75)
    assert calc.hushall_dygn(h1)["mat"] == 6
    assert calc.lowest(calc.hushall_dygn(h1)) == ("el", 1.0)
    assert calc.lowest(calc.hushall_dygn(p.hus("H3"))) == ("el", 0.0)
    assert [calc.tone(d) for d in (2.9, 3, 6.9, 7)] == [
        "under_min",
        "under_mal",
        "under_mal",
        "over",
    ]


def test_the_whole_point_shares_homes_and_stores():
    p = load()
    total = calc.tp_dygn(p)
    # el: the homes' days by their people, plus petrol and powerbanks, over 17
    homes = 1 * 4 + 5 * 2 + 0 * 1 + 0.5 * 4 + 2 * 4 + 3 * 2
    assert total["el"] == pytest.approx((homes + 40 * 0.25 + 5 * 0.5) / 17)
    assert calc.lowest(total) == ("el", pytest.approx(2.5))
    assert total["vatten"] > calc.TARGET
    assert set(total) == {"el", "varme", "vatten", "mat", "medicin"}


def test_a_store_holds_what_went_in_less_what_went_out():
    p = load()
    a, b = p.plats("A"), p.plats("B")
    by = {v.namn: v for v in a.varor + b.varor}
    assert calc.saldo(p, a, by["Konserver"]) == 160  # 166 and 6 taken out
    assert calc.saldo(p, a, by["Batterier AA"]) == 8  # 6 and 2 put in
    assert calc.saldo(p, b, by["Dricksvatten i tank"]) == 600
    assert calc.niva(8, by["Batterier AA"]) == "under_min"
    assert calc.niva(240, by["Dricksvatten i dunk"]) == "under_mal"
    assert calc.niva(22, by["Filtar"]) == "over"
    assert [v.namn for v in a.varor if calc.utgangen(v, p.built)] == ["Knäckebröd"]
    assert by["Dricksvatten i dunk"].step() == 10 and by["Konserver"].step() == 5
    assert Vara(id="v", namn="x", omrade="mat", saldo=1).step() == 1


def test_needs_are_matched_to_those_who_can_help():
    p = load()
    by = {b.id: b for b in p.behov}
    assert [b.id for b in calc.oppna(p)] == ["B1", "B2", "B3", "B4", "B5", "B6"]
    found = calc.matcha(p, by["B1"])  # medicine: sjukvård first
    assert [h.id for h, _, _ in found] == ["H5", "H6"]
    assert found[0][1] == ["Sjukvårdsmaterial", "Sjukvård", "Första hjälpen"]
    assert found[0][2] == pytest.approx(0.356, abs=0.01)  # km
    assert "H4" not in [h.id for h, _, _ in calc.matcha(p, by["B3"])]  # never the one in need
    assert [v.namn for _, v, _ in calc.i_lager(p, "vatten")] == [
        "Dricksvatten i dunk",
        "Dricksvatten i tank",
    ]


def test_helpers():
    assert chunks(list(range(7)), 2, 3) == [[0, 1], [2, 3, 4], [5, 6]]
    assert chunks([], 2, 3) == [[]]
    assert [nice(v) for v in (0, 7, 12, 24, 180, 500, 1250)] == [1, 10, 20, 25, 200, 500, 2000]
    view = MapView(rect=(0, 0, 200, 200), centre=(100, 100), radius=80, radie_km=1)
    assert view.page(50, 50) == (100, 100) and view.page(100, 0) == (180, 20)
    assert view.grid(*view.page(21, 47)) == pytest.approx((21, 47))


def test_the_pages(built):
    parm, doc = built
    kinds = [ref.kind for ref in parm.layout.pages]
    assert kinds[0] == "laget" and kinds[-2:] == ["karta", "kvitto"]
    assert kinds.count("kort") == 6 and kinds.count("lager") == 4  # each store over two pages
    assert kinds.count("inventering") == len(PRODUKTOMRADEN)
    order = ["laget", "hushall", "kort", "behov", "matchning", "lager", "inventering", "karta"]
    assert sorted(set(kinds) - {"kvitto"}, key=kinds.index) == order
    assert len(doc) == len(parm.layout.pages)
    assert len({ref.key for ref in parm.layout.pages}) == len(doc)
    assert [t[1] for t in doc.get_toc()] == [ref.title for ref in parm.layout.pages]
    text = doc[0].get_text()
    assert "Flaskhals: El, 2,5 dygn" in text and "skiss" not in text.lower()


@pytest.mark.parametrize("device", ["rm2", "pro"])
def test_every_page_has_the_tabs_and_they_lead_somewhere(device):
    parm = load()
    dev = get_device(device)
    doc = pymupdf.open(stream=build_pdf(parm, dev), filetype="pdf")
    width, height = page_size(dev)
    first = {}
    for n, ref in enumerate(parm.layout.pages):
        first.setdefault(ref.kind, n)
    for n, page in enumerate(doc):
        links = page.get_links()
        assert all(
            link["kind"] == pymupdf.LINK_GOTO and 0 <= link["page"] < len(doc) for link in links
        )
        tabs = sorted(
            (link for link in links if link["from"].x0 >= width - STRIP - 3),
            key=lambda link: link["from"].y0,
        )
        targets = [first[kind] for _, kind, _ in TABS if first[kind] != n]
        assert [link["page"] for link in tabs] == targets, parm.layout.pages[n].key
        # nothing but the tabs right of the content, nothing under the close button
        for link in links:
            r = link["from"]
            assert r.x0 >= LEFT - 0.1 and r.y1 <= height
            assert not (r.y0 < TOP - 4 and r.x1 > width - CLOSE + 0.1)
        words = page.get_text("words")
        assert all(w[0] >= LEFT - 0.5 and w[2] <= width and w[3] <= height for w in words)


def test_cards_lists_and_stores_link_to_each_other(built):
    parm, doc = built
    index = {ref.key: n for n, ref in enumerate(parm.layout.pages)}

    def targets(key):
        return {link["page"] for link in doc[index[key]].get_links()}

    assert {index[f"kort/{h.id}"] for h in parm.hushall} <= targets("hushall")
    assert index["hushall"] in targets("kort/H3")
    assert {index["kort/H1"], index["lager/A"], index["lager/B"]} <= targets("karta")
    assert index["behov"] in targets("laget") and index["inventering/el"] in targets("laget")
    assert index["lager/A"] in targets("inventering/mat")


@pytest.mark.parametrize("device", ["rm2", "pro"])
def test_every_place_to_mark_has_a_zone_on_the_page(device):
    parm = load()
    dev = get_device(device)
    build_pdf(parm, dev)
    width, height = page_size(dev)
    right = width - STRIP - 4
    assert set(parm.layout.zones) == {ref.key for ref in parm.layout.pages}

    def inside(x0, y0, x1, y1):
        return LEFT - 0.1 <= x0 < x1 <= right and TOP - 4 <= y0 < y1 <= height - 10

    seen = 0
    for key, zones in parm.layout.zones.items():
        ids = [z.id for z in zones]
        assert len(ids) == len(set(ids)), key
        for z in zones:
            seen += 1
            if z.kind == "choice":
                assert z.boxes and all(inside(*b.rect) for b in z.boxes), (key, z.id)
                assert all(b.rect[2] - b.rect[0] == pytest.approx(16) for b in z.boxes)
            elif z.kind == "write":
                assert inside(*z.rect), (key, z.id)
            elif z.kind in ("axis", "lane"):
                assert (
                    z.scale and z.a[1] == z.b[1] and inside(z.a[0], z.a[1] - 1, z.b[0], z.b[1] + 1)
                )
            else:
                raise AssertionError(z.kind)
    assert seen > 300
    for key, shown in parm.layout.shown.items():
        assert all(inside(*s.rect) for s in shown), key


def test_the_zones_cover_every_view(built):
    parm, _ = built
    z = {key: {zone.id: zone for zone in zones} for key, zones in parm.layout.zones.items()}
    assert z["laget"] == {} and z["kvitto"] == {}
    assert [b.text for b in z["hushall"]["H3/status"].boxes] == ["aktiv", "hjalp", "inaktiv"]
    assert {"ny1/namn", "ny1/status", "ny3/namn"} <= set(z["hushall"])
    card = z["kort/H1"]
    assert len(card["H1/kompetenser"].boxes) == 12 and card["H1/kompetenser"].multi
    assert len(card["H1/resurser"].boxes) == 9
    assert [b.text for b in card["H1/m3/kategori"].boxes] == [
        "vuxen", "barn", "aldre", "sarskilda", "djur",
    ]  # fmt: skip
    water = card["H1/forrad/vatten"]
    assert water.kind == "axis" and water.scale.unit == "l" and water.scale.ticks[-1] == 200
    assert card["H1/forrad/mat"].scale.ticks == [0, 3, 7, 14]
    need = z["behov"]
    assert len(need["B1/omrade"].boxes) == 8 and len(need["B1/nar"].boxes) == 4
    assert need["B1/dygn"].kind == "lane" and need["B1/hur"].kind == "write"
    assert {"ny1/vem", "ny1/omrade", "ny1/dygn"} <= set(z["behov-2"])
    assert [b.text for b in z["matchning"]["B3/hjalpare"].boxes] == ["H2", "H1", "H6"]
    store = z["lager/A"]
    assert store["A/v1/ut"].kind == "write" and store["A/v3/in"].kind == "write"
    assert "A/v1/not" in store and "A/ny1/namn" in z["lager/A-2"]
    count = z["inventering/vatten"]
    assert {"A/v1/stammer", "A/v1/raknat", "A/v1/byt", "A/v1/antal", "B/v1/raknat"} <= set(count)
    assert count["A/v1/raknat"].scale.ticks == [0, 150, 400, 500]
    assert set(z["karta"]) == {"karta/ny"}
    on_map = {s.id for s in parm.layout.shown["karta"]}
    assert {"tp", "samling", "lager/A", "H1", "M1"} <= on_map
    view = parm.layout.karta
    x, y = view.page(50, 50)
    assert (x, y) == view.centre and view.rect[0] == LEFT


def test_the_binder_travels_in_the_pdf(built):
    parm, doc = built
    assert EMBEDDED in doc.embfile_names()
    back = embedded(doc.tobytes())
    assert back == parm
    assert back.format == "rmink/beredskap" and back.version == 1 and back.device == "rm2"
    assert back.layout.zones["behov"] == parm.layout.zones["behov"]
    assert Parm.model_validate_json(parm.model_dump_json()) == parm


def test_the_command_writes_the_pdf_locally(tmp_path):
    out = tmp_path / "p.pdf"
    result = CliRunner().invoke(app, ["beredskap", "ny", "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert "27 sidor" in result.output
    assert embedded(out.read_bytes()).tp.namn == "Björkbacken"
    bad = tmp_path / "bad.toml"
    bad.write_text("x = 1\n", "utf-8")
    result = CliRunner().invoke(app, ["beredskap", "ny", "--data", str(bad), "-o", str(out)])
    assert result.exit_code == 1 and "fel:" in result.output


# --- Artikelkatalogen ---------------------------------------------------------


@pytest.fixture(scope="module")
def catalogue():
    from rmink.beredskap import katalog as kat

    k = kat.load()
    doc = pymupdf.open(stream=kat.build_pdf(k, RM2), filetype="pdf")
    return k, doc


def test_the_catalogue_loads_with_a_drawing_for_every_article():
    from rmink.beredskap import figures
    from rmink.beredskap import katalog as kat

    k = kat.load()
    assert 50 <= len(k.artiklar) <= 70
    assert len({a.id for a in k.artiklar}) == len(k.artiklar)
    assert {a.omrade for a in k.artiklar} == set(PRODUKTOMRADEN)
    for a in k.artiklar:
        assert a.omrade in PRODUKTOMRADEN and a.namn and a.till and a.kategorier, a.id
        assert figures.known(a.figur), f"{a.id}: ingen figur {a.figur!r}"
    sizes = {a.id: a.figur for a in k.artiklar if a.id.startswith("VAT-") and "dunk" in a.figur}
    assert sizes == {"VAT-05": "dunk:5", "VAT-10": "dunk:10", "VAT-20": "dunk:20"}
    assert kat.ids() == {a.id for a in k.artiklar}


def test_one_area_can_be_built_alone_and_an_unknown_one_is_refused():
    from rmink.beredskap import katalog as kat

    k = kat.load(omrade="Vatten")
    assert {a.omrade for a in k.artiklar} == {"vatten"}
    assert kat.area_key("el och ljus") == "el" and kat.area_key("bränsle") == "bransle"
    with pytest.raises(BeredskapError, match="Okänt produktområde"):
        kat.load(omrade="luft")


def test_a_repeated_article_is_refused(tmp_path):
    from rmink.beredskap import katalog as kat

    row = '[[artiklar]]\nid = "X-1"\nnamn = "Sak"\nomrade = "mat"\n'
    path = tmp_path / "a.toml"
    path.write_text(row + row, "utf-8")
    with pytest.raises(BeredskapError, match="två gånger"):
        kat.load(path)


def test_text_is_wrapped_and_what_does_not_fit_is_marked():
    from rmink.beredskap.katalog import sort_key, wrap

    assert wrap("ett två tre", 500, 8, 2) == (["ett två tre"], False)
    lines, cut = wrap("ord " * 60, 100, 8, 2)
    assert cut and len(lines) == 2 and lines[-1].endswith("…")
    assert sorted(["Ägg", "Ost", "Ål", "Zink", "Öl"], key=sort_key) == [
        "Ost", "Zink", "Ål", "Ägg", "Öl",
    ]  # fmt: skip


@pytest.mark.parametrize("device", ["rm2", "pro"])
def test_the_catalogue_builds_with_tabs_links_and_zones(device):
    from rmink.beredskap import katalog as kat

    dev = get_device(device)
    k = kat.load()
    doc = pymupdf.open(stream=kat.build_pdf(k, dev), filetype="pdf")
    width, height = page_size(dev)
    pages = k.layout.pages
    assert len(doc) == len(pages) and pages[0].key == "start" and pages[-1].key == "skaffa"
    assert {r.kind for r in pages} == {"start", "index", "skaffa"} | {
        f"omrade/{a}" for a in PRODUKTOMRADEN
    }
    for page in doc:
        targets = [link["page"] for link in page.get_links()]
        assert targets and all(0 <= t < len(doc) for t in targets)
        tabs = [ln for ln in page.get_links() if ln["from"].x0 >= width - STRIP - 3]
        assert len(tabs) >= 11  # every tab but the page's own
    marked = set()
    for key, zones in k.layout.zones.items():
        for z in zones:
            rects = [b.rect for b in z.boxes] or [z.rect]
            for x0, y0, x1, y1 in rects:
                assert LEFT <= x0 < x1 <= width - STRIP and TOP - 4 <= y0 < y1 <= height, (
                    key,
                    z.id,
                )
            marked.add(z.id)
    for a in k.artiklar:
        assert {f"{a.id}/har", f"{a.id}/vill"} <= marked
    har = next(z for zs in k.layout.zones.values() for z in zs if z.id == "VAT-05/har")
    assert har.kind == "write" and not har.boxes
    assert "skaffa/ny1" in marked and not any(z for z in k.layout.zones["start"])
    # the index leads to the page of each article
    index = doc[[r.key for r in pages].index("index")]
    assert len([ln for ln in index.get_links() if ln["from"].x1 < width - STRIP - 3]) >= len(
        k.artiklar
    )


def test_the_cards_show_the_article_and_the_catalogue_travels_in_the_pdf(catalogue):
    from rmink.beredskap import katalog as kat

    k, doc = catalogue
    vatten = doc[[r.key for r in k.layout.pages].index("omrade/vatten")].get_text()
    assert "Vattendunk 5 liter" in vatten and "VAT-05" in vatten and "Riktmärke" in vatten
    assert "65 artiklar" in doc[0].get_text() or f"{len(k.artiklar)} artiklar" in doc[0].get_text()
    back = kat.embedded(doc.tobytes())
    assert back.format == kat.FORMAT and len(back.artiklar) == len(k.artiklar)
    assert back.layout.zones.keys() == k.layout.zones.keys()


def test_what_is_wanted_is_listed_to_get():
    from rmink.beredskap import katalog as kat

    k = kat.load()
    k.artikel("VAT-10").har = 1
    k.artikel("VAT-10").vill = 4
    k.artikel("VAT-05").har = 2
    k.artikel("VAT-05").vill = 2
    doc = pymupdf.open(stream=kat.build_pdf(k, RM2), filetype="pdf")
    text = doc[len(doc) - 1].get_text()
    assert "Vattendunk 10 liter" in text and "3 st" in text and "1 artiklar fattas" in text
    assert any(z.id == "VAT-10/kopt" for z in k.layout.zones["skaffa"])


def test_the_example_stores_point_at_articles(tmp_path):
    from rmink.beredskap import katalog as kat

    p = load()
    linked = [v.artikel for plats in p.lager for v in plats.varor if v.artikel]
    assert len(linked) >= 15 and set(linked) <= kat.ids()
    path = tmp_path / "tp.toml"
    path.write_text(
        '[tp]\nnamn = "X"\n[[lager]]\nnamn = "L"\n'
        'varor = [{ namn = "Sak", omrade = "mat", saldo = 1, artikel = "FINNS-EJ" }]\n',
        "utf-8",
    )
    with pytest.raises(BeredskapError, match="okänd artikel"):
        load(path)


def test_the_catalogue_command_writes_the_pdf_locally(tmp_path):
    out = tmp_path / "k.pdf"
    result = CliRunner().invoke(app, ["beredskap", "katalog", "-o", str(out), "--omrade", "vatten"])
    assert result.exit_code == 0, result.output
    assert "7 artiklar" in result.output and out.read_bytes().startswith(b"%PDF")
    bad = CliRunner().invoke(app, ["beredskap", "katalog", "-o", str(out), "--omrade", "luft"])
    assert bad.exit_code == 1 and "Okänt produktområde" in bad.output
