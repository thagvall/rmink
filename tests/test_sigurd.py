"""A Sigurd model as a binder: reading the file, the views, and the pages and their links."""

from __future__ import annotations

import datetime as dt
import json
import zipfile

import pymupdf
import pytest
from typer.testing import CliRunner

from rmink.cli import app
from rmink.devices import get_device
from rmink.forms.build import CLOSE, LEFT
from rmink.pages import STRIP, TOP, W, wrap
from rmink.sigurd import layout as lay
from rmink.sigurd import workflow
from rmink.sigurd.build import TABS, build_pdf, codes, embedded, flow
from rmink.sigurd.load import SigurdError, load, parse
from rmink.sigurd.model import EMBEDDED, content_hash
from rmink.sigurd.views import members, tree
from rmink.workbook.build import page_size

RM2 = get_device("rm2")
TODAY = dt.date(2026, 12, 16)


def compact() -> dict:
    """A small model in the form Sigurd saves: two areas, their plants and what they need."""
    types = ["Område", "Anläggning", "Funktion", "Aktör"]
    rels = ["ligger i", "försörjer", "ägs av"]
    nodes = [
        {"id": "centrum", "t": 0, "n": "Centrum", "x": 0, "y": 0, "tg": ["tätort"]},
        {"id": "norrby", "t": 0, "n": "Norrby", "x": 146, "y": 0},
        {
            "id": "vattenverk",
            "t": 1,
            "n": "Vattenverk Exån",
            "x": 0,
            "y": 70,
            "s": 2,
            "d": "Tar vatten ur Exån. " * 30,
            "c": "Källa: VA-planen",
            "ic": {"k": 1, "r": 3, "t": 3},
            "p": {"agare": "kommunen", "kritikalitet": "hog"},
            "tg": ["tätort", "va"],
        },
        {"id": "station", "t": 1, "n": "Ställverk Norr", "x": 146, "y": 70, "s": 3},
        {"id": "vatten", "t": 2, "n": "Vatten Centrum", "x": 0, "y": 140, "s": 1},
        {"id": "el", "t": 2, "n": "El Norrby → Åsen", "x": 146, "y": 140, "s": 4},
        {"id": "kommunen", "t": 3, "n": "Exempelköpings kommun", "x": 292, "y": 70},
        {"id": "id-9327f387", "t": 3, "n": "Ensam aktör"},
    ]
    links = [
        {"id": "r1", "s": "vattenverk", "t": "centrum", "r": 0},
        {"id": "r2", "s": "station", "t": "norrby", "r": 0},
        {"id": "r3", "s": "vattenverk", "t": "vatten", "r": 1, "l": "råvatten"},
        {"id": "r4", "s": "station", "t": "el", "r": 1},
        {"id": "r5", "s": "vattenverk", "t": "kommunen", "r": 2},
        {"id": "r6", "s": "station", "t": "vattenverk", "r": 1},
        {"id": "r7", "s": "el", "t": "station"},  # a relation without a type
    ]
    return {
        "version": 8,
        "schema": "compact-v8",
        "title": "Exempelköping",
        "types": types,
        "rels": rels,
        "relationTypes": ["ägs av", "försörjer", "ligger i", "oanvänd"],
        "relationStyles": {"ägs av": {"dashed": True, "directed": True}},
        "statusLabels": {"green": "I drift", "yellow": "Nedsatt", "red": "Utslaget"},
        "fields": [
            {"key": "agare", "label": "Ägare", "kind": "text", "scope": "node", "types": []},
            {
                "key": "kritikalitet",
                "label": "Kritikalitet",
                "kind": "enum",
                "scope": "node",
                "values": [{"value": "hog", "label": "Hög"}, {"value": "lag", "label": "Låg"}],
            },
        ],
        "tagInfo": {"va": {"description": "Vatten och avlopp"}},
        "nodes": nodes,
        "links": links,
        "viewpoints": {
            "v1": {
                "label": "01 Karta",
                "scope": "filter",
                "layout": "standard",
                "positions": {n["id"]: {"x": n["x"], "y": n["y"]} for n in nodes if "x" in n},
                "filters": {"typesOff": ["Aktör"], "relTypesOff": ["ägs av"], "hiddenNodes": []},
            },
            "v2": {
                "label": "02 Per område",
                "scope": "filter",
                "layout": "hierarchy",
                "filters": {},
                "hierarchy": {
                    "typeChain": ["Område", "Anläggning"],
                    "levelRules": [{"types": ["ligger i"], "direct": True}, None],
                    "hideEmpty": True,
                },
            },
            "v3": {
                "label": "03 Försörjning",
                "scope": "snapshot",
                "layout": "dagre-LR",
                "nodeIds": ["station", "vattenverk", "vatten", "el"],
                "linkIds": ["r3", "r4", "r6", "r7"],
            },
            "v4": {
                "label": "04 Bara det som hänger ihop",
                "scope": "filter",
                "layout": "force",
                "filters": {
                    "hideOrphans": True,
                    "statusesOff": ["none"],
                    "tags": {"selected": [], "mode": "or"},
                },
            },
        },
    }


def verbose() -> dict:
    """The same model in the long form that files made outside Sigurd use."""
    raw = compact()
    status = ["", "red", "yellow", "green", "planned"]
    nodes = [
        {
            "id": n["id"],
            "type": raw["types"][n["t"]],
            "name": n["n"],
            "status": status[n.get("s", 0)] or "none",
            "tags": n.get("tg", []),
            "description": n.get("d", ""),
            "comment": n.get("c", ""),
            "props": n.get("p", {}),
            **({"ic": n["ic"]} if "ic" in n else {}),
            **({"x": n["x"], "y": n["y"]} if "x" in n else {}),
        }
        for n in raw["nodes"]
    ]
    links = [
        {
            "id": k["id"],
            "source": k["s"],
            "target": k["t"],
            **({"type": raw["rels"][k["r"]]} if "r" in k else {}),
            "label": k.get("l", ""),
        }
        for k in raw["links"]
    ]
    out = {k: v for k, v in raw.items() if k not in ("types", "rels")}
    return {**out, "nodes": nodes, "links": links}


@pytest.fixture(scope="module")
def model():
    return parse(compact(), "Exempelköping-2026-12-16.json", "ab" * 32)


@pytest.fixture(scope="module")
def built(model):
    pdf, binder = build_pdf(model, RM2, today=TODAY)
    return binder, pymupdf.open(stream=pdf, filetype="pdf"), pdf


# --- reading the file --------------------------------------------------------------


def test_both_forms_give_the_same_model(model):
    long = parse(verbose(), "Exempelköping-2026-12-16.json", "ab" * 32)
    assert [n.model_dump() for n in long.nodes] == [n.model_dump() for n in model.nodes]
    assert [k.model_dump() for k in long.links] == [k.model_dump() for k in model.links]
    assert [v.model_dump() for v in long.views] == [v.model_dump() for v in model.views]
    assert {content_hash(n) for n in long.nodes} == {content_hash(n) for n in model.nodes}


def test_names_come_from_the_lists_the_indices_point_into(model):
    by_id = {k.id: k for k in model.links}
    # r indexes rels, not relationTypes, where the same names stand in another order
    assert by_id["r1"].type == "ligger i" and by_id["r5"].type == "ägs av"
    assert by_id["r7"].type == "" and by_id["r3"].label == "råvatten"
    node = next(n for n in model.nodes if n.id == "vattenverk")
    assert (node.type, node.status, node.ic) == ("Anläggning", "yellow", {"k": 1, "r": 3, "t": 3})
    assert (
        model.rel_types[:3] == ["ligger i", "försörjer", "ägs av"] and "oanvänd" in model.rel_types
    )
    assert model.dashed == ["ägs av"] and model.status_label("red") == "Utslaget"
    assert model.status_label("planned") == "Planerad"  # no label in the file: rmink's own
    assert model.field("kritikalitet").text("hog") == "Hög"


def test_a_hash_is_of_what_a_node_says_not_where_it_stands(model):
    node = model.nodes[0]
    moved = node.model_copy(update={"x": 500.0})
    renamed = node.model_copy(update={"name": "Centrum (nya)"})
    assert content_hash(moved) == content_hash(node) != content_hash(renamed)


def test_files_that_are_not_models_are_refused(tmp_path):
    for text, message in [
        ("<model/>", "inte JSON"),
        ('{"nodes": []}', "inga noder"),
        ('{"title": "x"}', "saknar listan nodes"),
        ('{"nodes": [{"id": "a"}, {"id": "a"}]}', "samma id"),
    ]:
        path = tmp_path / "m.json"
        path.write_text(text, "utf-8")
        with pytest.raises(SigurdError, match=message):
            load(path)
    with pytest.raises(SigurdError, match="går inte att läsa"):
        load(tmp_path / "saknas.json")


def test_a_relation_to_a_node_that_is_not_there_is_left_out_and_said():
    raw = compact()
    raw["links"].append({"id": "r9", "s": "centrum", "t": "borta", "r": 0})
    found = parse(raw)
    assert len(found.links) == 7 and "1 relationer pekar på noder som inte finns" in found.notes[0]


# --- views -------------------------------------------------------------------------


def test_what_a_view_shows(model):
    by_id = {v.id: v for v in model.views}
    karta = members(model, by_id["v1"])
    assert "kommunen" not in [n.id for n in karta.nodes] and len(karta.nodes) == 6
    assert [k.id for k in karta.links] == ["r1", "r2", "r3", "r4", "r6", "r7"]
    snap = members(model, by_id["v3"])
    assert [n.id for n in snap.nodes] == ["vattenverk", "station", "vatten", "el"]
    assert [k.id for k in snap.links] == ["r3", "r4", "r6", "r7"]
    tied = members(model, by_id["v4"])  # no status off, and then nothing without a relation
    assert [n.id for n in tied.nodes] == ["vattenverk", "station", "vatten", "el"]


def test_a_hierarchy_is_branches_along_the_chain_of_types(model):
    view = next(v for v in model.views if v.id == "v2")
    branches, loose = tree(model, view, members(model, view))
    assert [(b.node.id, [c.node.id for c in b.children]) for b in branches] == [
        ("centrum", ["vattenverk"]),
        ("norrby", ["station"]),
    ]
    assert loose == 0


def test_a_view_laid_out_in_sigurd_keeps_its_shape(model):
    view = next(v for v in model.views if v.id == "v1")
    found = members(model, view)
    placed = lay.place(view, found.nodes, found.links)
    r = placed.rects
    assert not placed.made
    assert r["centrum"][0] == r["vattenverk"][0] == r["vatten"][0] < r["norrby"][0]
    assert r["centrum"][1] < r["vattenverk"][1] < r["vatten"][1]
    boxes = list(r.values())
    for i, a in enumerate(boxes):
        for b in boxes[i + 1 :]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def test_a_view_sigurd_lays_out_itself_goes_in_layers_down_the_page(model):
    view = next(v for v in model.views if v.id == "v3")
    found = members(model, view)
    placed = lay.place(view, found.nodes, found.links)
    r = placed.rects
    assert placed.made and placed.width <= lay.ACROSS * lay.PITCH[0]
    # station -> vattenverk -> vatten; the relation back from el closes a circle
    assert r["station"][1] < r["vattenverk"][1] < r["vatten"][1]


def test_pieces_cover_a_large_view_and_keep_each_node_whole():
    room = (367.0, 500.0)
    pieces = lay.tiles(1000.0, 1200.0, room)
    assert max(p[2][2] for p in pieces) >= 1000 and max(p[2][3] for p in pieces) >= 1200
    for x in range(0, 1000 - 78, 37):
        box = (x, 600, x + lay.BOX[0], 600 + lay.BOX[1])
        assert any(
            box[0] >= p[2][0] and box[2] <= p[2][2] and box[1] >= p[2][1] and box[3] <= p[2][3]
            for p in pieces
        )
    assert len(lay.tiles(300.0, 400.0, room)) == 1


# --- pieces ------------------------------------------------------------------------


def test_codes_are_two_letters_and_differ():
    found = codes(["Anläggning", "Aktör", "Ansvar", "Analys", "A", "A"])
    assert len(set(found.values())) == 5  # the same name twice is one type
    assert all(len(c) == 2 and c[0] == "A" for c in found.values())


def test_text_wraps_to_the_width_and_long_words_are_cut():
    lines = wrap("Tar vatten ur Exån och renar det i tre steg " * 4, 120, 8.5)
    assert len(lines) > 3 and all(W(s, 8.5) <= 120 for s in lines)
    assert wrap("a\n\nb", 100, 8) == ["a", "", "b"]
    assert all(W(s, 8) <= 40 for s in wrap("Kommunikationsinfrastrukturförvaltning", 40, 8))


def test_a_heading_is_not_left_last_on_a_page():
    from rmink.sigurd.build import Row

    rows = [Row(40, None), Row(20, None, heading=True), Row(30, None), Row(30, None)]
    assert [[r.high for r in page] for page in flow(rows, 75)] == [[40], [20, 30], [30]]


# --- the binder --------------------------------------------------------------------


def test_the_pages(model, built):
    binder, doc, _ = built
    refs = binder.layout.pages
    kinds = [ref.kind for ref in refs]
    assert kinds[0] == "start" and len(doc) == len(refs) == len({ref.key for ref in refs})
    order = ["start", "vyer", "vy", "typer", "relationer", "typ", "nod", "index", "taggar", "tagg"]
    assert sorted(set(kinds) - {"status", "statuslista"}, key=kinds.index) == order
    assert {f"nod/{n.id}" for n in model.nodes} <= {ref.key for ref in refs}
    assert {f"vy/{v.id}" for v in model.views} <= {ref.key for ref in refs}
    assert [t[:2] for t in doc.get_toc()][:4] == [
        [1, "Start"],
        [1, "Vyer"],
        [2, "01 Karta"],
        [2, "02 Per område"],
    ]
    text = doc[0].get_text()
    assert "Exempelköping" in text and "8" in text and "Utslaget" in text
    assert all("skiss" not in page.get_text().lower() for page in doc)


def test_a_node_page_says_what_the_node_says_and_leads_to_its_relations(model, built):
    binder, doc, _ = built
    index = {ref.key: n for n, ref in enumerate(binder.layout.pages)}
    pages = [n for key, n in index.items() if key.startswith("nod/vattenverk")]
    assert len(pages) >= 2  # the long description goes on over a page
    text = "".join(doc[n].get_text() for n in pages)
    for word in [
        "Anläggning",
        "Nedsatt",
        "K 1",
        "va",
        "Tar vatten ur Exån.",
        "Källa: VA-planen",
        "Ägare",
        "kommunen",
        "Kritikalitet",
        "Hög",
        "försörjer",
        "ligger i",
        "ägs av",
        "Relationer ut",
        "Relationer in",
        "Finns i vyer",
        "01 Karta",
        "råvatten",
    ]:
        assert word in text, word
    targets = {link["page"] for n in pages for link in doc[n].get_links()}
    for other in ["centrum", "vatten", "kommunen", "station"]:
        assert index[f"nod/{other}"] in targets, other
    assert {
        index["typ/Anläggning"],
        index["tagg/va"],
        index["status/yellow"],
        index["vy/v1"],
    } <= targets
    shown = [s for n in pages for s in binder.layout.shown.get(binder.layout.pages[n].key, [])]
    assert {s.id for s in shown if s.kind == "link"} == {"r1", "r3", "r5", "r6"}
    # an arrow in the name is written with what the font has
    assert "El Norrby -> Åsen" in doc[index["nod/el"]].get_text()


def test_a_view_page_leads_to_its_nodes(model, built):
    binder, doc, _ = built
    index = {ref.key: n for n, ref in enumerate(binder.layout.pages)}
    for key, ids in [("vy/v1", 6), ("vy/v2", 4), ("vy/v3", 4)]:
        shown = binder.layout.shown[key]
        assert len(shown) == ids, key
        targets = {link["page"] for link in doc[index[key]].get_links()}
        assert {index[f"nod/{s.id}"] for s in shown} <= targets
    assert "Sigurd ritar vyn själv" in doc[index["vy/v3"]].get_text()
    assert "Område > Anläggning" in doc[index["vy/v2"]].get_text()


def test_a_view_larger_than_the_page_gets_an_overview_and_pieces():
    raw = compact()
    raw["nodes"] = [
        {"id": f"n{i}", "t": i % 4, "n": f"Nod {i}", "x": (i % 12) * 146, "y": (i // 12) * 70}
        for i in range(240)
    ]
    raw["links"] = [{"id": f"k{i}", "s": f"n{i}", "t": f"n{i + 1}", "r": 0} for i in range(239)]
    raw["viewpoints"] = {
        "stor": {"label": "Stor", "scope": "filter", "layout": "standard", "filters": {}}
    }
    pdf, binder = build_pdf(parse(raw), RM2, today=TODAY)
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    index = {ref.key: n for n, ref in enumerate(binder.layout.pages)}
    pieces = [key for key in index if key.startswith("vy/stor/")]
    assert len(pieces) >= 4
    overview = {link["page"] for link in doc[index["vy/stor"]].get_links()}
    assert {index[key] for key in pieces} <= overview
    seen = {s.id for key in pieces for s in binder.layout.shown[key]}
    assert seen == {f"n{i}" for i in range(240)}
    width, height = page_size(RM2)
    for key in pieces:
        for s in binder.layout.shown[key]:
            assert s.rect[0] >= LEFT - 0.1 and s.rect[2] <= width - STRIP - 7.9
            assert s.rect[1] >= TOP and s.rect[3] <= height - 20
    # a node's page leads to the piece where the node is whole
    back = [link["page"] for link in doc[index["nod/n100"]].get_links()]
    assert any(binder.layout.pages[n].key.startswith("vy/stor/") for n in back)


@pytest.mark.parametrize("device", ["rm2", "pro"])
def test_every_page_has_the_tabs_and_they_lead_somewhere(model, device):
    dev = get_device(device)
    pdf, binder = build_pdf(model, dev, today=TODAY)
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    width, height = page_size(dev)
    first = {ref.key: n for n, ref in enumerate(binder.layout.pages)}
    for n, page in enumerate(doc):
        links = page.get_links()
        assert all(
            link["kind"] == pymupdf.LINK_GOTO and 0 <= link["page"] < len(doc) for link in links
        )
        tabs = sorted(
            (link for link in links if link["from"].x0 >= width - STRIP - 3),
            key=lambda link: link["from"].y0,
        )
        targets = [first[kind] for _, kind in TABS if first[kind] != n]
        assert [link["page"] for link in tabs] == targets, binder.layout.pages[n].key
        for link in links:
            r = link["from"]
            assert r.x0 >= LEFT - 0.1 and r.y1 <= height
            assert not (r.y0 < TOP - 4 and r.x1 > width - CLOSE + 0.1)
        words = page.get_text("words")
        assert all(w[0] >= LEFT - 0.5 and w[2] <= width and w[3] <= height for w in words)


def test_every_node_is_reached_from_the_start(model, built):
    binder, doc, _ = built
    reached, queue = {0}, [0]
    while queue:
        for link in doc[queue.pop()].get_links():
            if link["page"] not in reached:
                reached.add(link["page"])
                queue.append(link["page"])
    assert reached == set(range(len(doc)))


def test_the_binder_is_carried_in_the_pdf(model, built):
    binder, doc, pdf = built
    assert EMBEDDED in doc.embfile_names()
    carried = embedded(pdf)
    assert carried == binder and carried.built == TODAY and carried.device == "rm2"
    assert carried.source.sha256 == "ab" * 32
    assert carried.source.nodes == {n.id: content_hash(n) for n in model.nodes}
    assert set(carried.source.links) == {k.id for k in model.links}
    assert len(carried.layout.nav) == 2


def test_a_narrow_tablet_is_refused(model):
    with pytest.raises(ValueError, match="för smala"):
        build_pdf(model, get_device("move"))


# --- writing and sending -----------------------------------------------------------


def test_a_binder_as_a_notebook_and_as_a_pdf(model, tmp_path):
    path, binder = workflow.build_revision(model, tmp_path / "parm", RM2, today=TODAY, seed=1)
    assert path.suffix == ".rmdoc"
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        pdf = next(z.read(n) for n in names if n.endswith(".pdf"))
        content = json.loads(next(z.read(n) for n in names if n.endswith(".content")))
    assert embedded(pdf).name == "Exempelköping"
    assert len(content["cPages"]["pages"]) == len(binder.layout.pages)
    plain, _ = workflow.build_revision(model, tmp_path / "parm.pdf", RM2, today=TODAY)
    assert plain.read_bytes()[:5] == b"%PDF-"


def test_the_cloud_is_refused_unless_asked_for(monkeypatch):
    from rmink import cloud

    monkeypatch.setattr(cloud, "load_token", lambda: "token")
    with pytest.raises(SigurdError, match="reMarkables moln"):
        workflow.way(None)  # nothing chosen, and connected: the cloud would be next
    with pytest.raises(SigurdError, match="--moln"):
        workflow.way("cloud")
    assert workflow.way("cloud", moln=True) is not None


def test_sending_numbers_the_binders_and_puts_earlier_ones_away(model, tmp_path):
    tablet = tmp_path / "tablet"
    via = workflow.way(f"folder:{tablet}")
    assert workflow.next_revision(via, "Exempelköping") == 1
    for revision in (1, 2):
        assert workflow.next_revision(via, "Exempelköping") == revision
        path, binder = workflow.build_revision(
            model, tmp_path / f"r{revision}", RM2, revision=revision, today=TODAY
        )
        sent, left = workflow.send(binder, path, via)
        assert sent == f"/rmink/Sigurd/Exempelköping/Exempelköping r{revision:02d}" and not left
    folder = tablet / "rmink" / "Sigurd" / "Exempelköping"
    assert sorted(p.name for p in folder.iterdir()) == ["Exempelköping r02.rmdoc", "Tidigare"]
    assert [p.name for p in (folder / "Tidigare").iterdir()] == ["Exempelköping r01.rmdoc"]


def test_the_command(tmp_path):
    source = tmp_path / "Exempelköping.json"
    source.write_text(json.dumps(compact()), "utf-8")
    runner = CliRunner()
    out = tmp_path / "parm.pdf"
    result = runner.invoke(app, ["sigurd", "ny", str(source), "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert "8 noder, 7 relationer, 4 vyer" in result.output and out.read_bytes()[:5] == b"%PDF-"
    tablet = tmp_path / "tablet"
    result = runner.invoke(
        app,
        [
            "--via",
            f"folder:{tablet}",
            "sigurd",
            "ny",
            str(source),
            "-o",
            str(tmp_path / "p"),
            "--send",
            "--name",
            "Kund A",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Skickad: /rmink/Sigurd/Kund A/Kund A r01" in result.output
    bad = tmp_path / "bad.json"
    bad.write_text("{}", "utf-8")
    result = runner.invoke(app, ["sigurd", "ny", str(bad)])
    assert result.exit_code == 1 and "fel: Filen är ingen Sigurd-modell" in result.output
    result = runner.invoke(app, ["sigurd", "ny", str(source), "-o", str(out), "--send"])
    assert result.exit_code == 1 and "fel:" in result.output
