import io
import json

import numpy as np
import pytest
from rmscene.scene_items import Pen

from rmink import api, recipes, transport
from rmink.devices import get_device
from rmink.ingest import load
from rmink.model import Stroke
from rmink.options import ConvertOptions
from rmink.studio import PROTOCOL, Engine, serve


@pytest.fixture
def engine():
    return Engine()


@pytest.fixture(autouse=True)
def _own_recipes_stay_out(monkeypatch, tmp_path):
    monkeypatch.setattr("rmink.recipes.path", lambda: tmp_path / "recipes.toml")


def test_stroke_json_round_trip():
    stroke = Stroke(
        [[1.26, 2.0], [3.0, 4.04]], width=1.5, widths=[1.0, 2.0], pressures=[10, 200],
        pen=Pen.PENCIL_2, layer="Facit",
    )  # fmt: skip
    data = json.loads(json.dumps(stroke.to_json()))
    assert data["p"] == [1.3, 2.0, 3.0, 4.0]
    back = Stroke.from_json(data)
    assert back.pen == Pen.PENCIL_2 and back.layer == "Facit" and back.width == 1.5
    np.testing.assert_allclose(back.points, [[1.3, 2.0], [3.0, 4.0]], atol=1e-5)
    np.testing.assert_allclose(back.widths, [1, 2])
    np.testing.assert_allclose(back.pressures, [10, 200])


def test_serve_answers_line_by_line():
    stdin = io.StringIO('{"id": 1, "op": "hello"}\n\nnot json\n{"id": 2, "op": "nope"}\n')
    out = io.StringIO()
    serve(stdin, out)
    hello, bad, unknown = [json.loads(line) for line in out.getvalue().splitlines()]
    assert hello["ok"] and hello["id"] == 1 and hello["protocol"] == PROTOCOL
    assert {d["key"] for d in hello["devices"]} >= {"rm2", "pro"}
    assert "hatch" in hello["choices"]["shading"]
    assert [r["id"] for r in hello["recipes"]][:2] == ["lines", "pencil"]
    assert bad == {"id": None, "ok": False, "error": bad["error"]}
    assert not unknown["ok"] and unknown["id"] == 2


def test_page_keeps_lines_while_shading_changes(engine, examples):
    photo = str(examples["photo"])
    first = engine.handle({"op": "page", "path": photo, "options": {"shading": "hatch"}})
    assert first["ok"] and not first["reused_lines"]
    assert first["lines"] and first["width"] == 1404 and first["height"] >= 1872
    assert first["points"] == sum(len(s["p"]) // 2 for s in first["lines"] + first["shading"])

    again = engine.handle({
        "op": "page", "path": photo, "have": first["lines_key"],
        "options": {"shading": "pencil", "pen": "pencil", "shade_density": 1.5},
    })  # fmt: skip
    assert again["reused_lines"] and again["lines_key"] == first["lines_key"]
    assert "lines" not in again
    assert {s["pen"] for s in again["shading"]} == {"PENCIL_2"}

    other = engine.handle({
        "op": "page", "path": photo, "have": first["lines_key"],
        "options": {"shading": "hatch", "simplify": 2.5},
    })  # fmt: skip
    assert other["lines_key"] != first["lines_key"] and other["lines"]


def test_pen_change_reuses_lines_and_relabels(examples):
    device = get_device("rm2")
    src = load(examples["photo"], "auto")[0]
    cache = api.LineCache()
    api.source_to_page(src, device, ConvertOptions(), cache)
    page = api.source_to_page(src, device, ConvertOptions(pen="marker"), cache)
    assert (cache.misses, cache.hits) == (1, 1)
    assert {s.pen for s in page.strokes} == {Pen.MARKER_2}


def test_page_over_budget_gives_the_joined_strokes(engine, examples):
    reply = engine.handle({
        "op": "page", "path": str(examples["photo"]),
        "options": {"max_points": 40},
    })  # fmt: skip
    assert reply["ok"] and "lines_key" not in reply and reply["strokes"]


def test_page_of_a_vector_file(engine, examples):
    reply = engine.handle({"op": "page", "path": str(examples["svg"])})
    assert reply["ok"] and reply["strokes"] and "lines" not in reply


def test_errors_are_answers(engine, tmp_path):
    missing = engine.handle({"id": 7, "op": "page", "path": str(tmp_path / "no.png")})
    assert missing == {"id": 7, "ok": False, "error": missing["error"]}
    assert "Filen finns inte" in missing["error"]
    bad = engine.handle({"op": "page", "path": "x.png", "options": {"shading": "glitter"}})
    assert not bad["ok"]


def test_tone_is_a_png_placed_on_the_page(engine, examples):
    reply = engine.handle({"op": "tone", "path": str(examples["photo"])})
    assert reply["ok"] and reply["png"].startswith("iVBOR")
    assert 0 < reply["width"] <= 1404


def test_build_puts_each_page_its_own_way(engine, examples, tmp_path):
    out = tmp_path / "bok.rmdoc"
    reply = engine.handle({
        "op": "build", "name": "Prov", "output": str(out), "seed": 1,
        "pages": [
            {"path": str(examples["photo"]), "options": {}},
            {"path": str(examples["photo"]), "options": {"shading": "stipple"}},
        ],
    })  # fmt: skip
    assert reply["ok"] and out.is_file() and reply["name"] == "Prov"
    plain, dotted = reply["pages"]
    assert dotted["strokes"] > plain["strokes"]
    assert api.inspect(out)["page_count"] == 2


def test_build_sends_through_the_transport(engine, examples, tmp_path, monkeypatch):
    monkeypatch.setenv("RMINK_TRANSPORT", f"folder:{tmp_path / 'tablet'}")
    reply = engine.handle({
        "op": "build", "name": "Prov", "output": str(tmp_path / "p.rmdoc"), "send": True,
        "folder": "/rmink/Bilder", "pages": [{"path": str(examples["photo"])}],
    })  # fmt: skip
    assert reply["ok"], reply
    assert reply["sent_as"] == "Prov" and reply["via"] == "folder"
    names = [e.name for e in transport.default().ls("/rmink/Bilder")]
    assert names == ["Prov"]


def test_build_without_a_transport_says_what_to_do(engine, examples, tmp_path, monkeypatch):
    monkeypatch.setattr("rmink.transport.default", lambda: None)
    reply = engine.handle({
        "op": "build", "output": str(tmp_path / "p.rmdoc"), "send": True,
        "pages": [{"path": str(examples["photo"])}],
    })  # fmt: skip
    assert not reply["ok"] and "rmink transport use" in reply["error"]


def test_recipes_save_load_delete(engine):
    saved = engine.handle({
        "op": "recipe_save", "title": "Porträtt åäö",
        "options": {"shading": "pencil", "shade_contrast": 1.3, "threshold": "140"},
    })  # fmt: skip
    assert saved["ok"] and saved["recipe"]["id"] == "portratt-aao"
    mine = recipes.get("portratt-aao")
    assert mine.title == "Porträtt åäö" and not mine.builtin
    assert mine.options == {"shading": "pencil", "shade_contrast": 1.3, "threshold": "140"}
    assert mine.apply(ConvertOptions(device="pro")).device == "pro"

    wrong = {"op": "recipe_save", "title": "x", "options": {"device": "pro"}}
    assert not engine.handle(wrong)["ok"]
    assert not engine.handle({"op": "recipe_delete", "key": "lines"})["ok"]
    left = engine.handle({"op": "recipe_delete", "key": "portratt-aao"})
    assert "portratt-aao" not in [r["id"] for r in left["recipes"]]


def test_own_recipe_replaces_a_builtin(engine):
    recipes.save("Min blyerts", {"shading": "pencil", "width": 3.0}, key="pencil")
    found = {r.id: r for r in recipes.load()}
    assert found["pencil"].title == "Min blyerts" and not found["pencil"].builtin
    assert len(found) == len(recipes.BUILTIN)


def test_convert_recipe_on_the_command_line(examples, tmp_path):
    from typer.testing import CliRunner

    from rmink.cli import app

    runner = CliRunner()
    out = tmp_path / "a.rmdoc"
    plain = tmp_path / "b.rmdoc"
    args = ["convert", str(examples["photo"]), "--seed", "1"]
    assert runner.invoke(app, [*args, "-o", str(out), "--recipe", "stipple"]).exit_code == 0
    assert runner.invoke(app, [*args, "-o", str(plain)]).exit_code == 0
    assert api.inspect(out)["pages"][0]["strokes"] > api.inspect(plain)["pages"][0]["strokes"]
    missing = runner.invoke(app, [*args, "-o", str(out), "--recipe", "finns-inte"])
    assert missing.exit_code == 1 and "inget recept" in missing.output
    assert "stipple" in runner.invoke(app, ["recipes"]).output


def test_library_has_the_catalogue_and_drawable_symbols(engine):
    reply = engine.handle({"op": "library"})
    assert reply["ok"]
    groups = reply["skola"]
    assert len(groups) >= 8 and all(g["topics"] and g["path"] for g in groups)
    assert groups[0]["topics"][0]["brief"]
    bygg = reply["bygg"]
    assert len(bygg["symbols"]) >= 33 and all(s["paths"] for s in bygg["symbols"])
    slab = next(a for a in bygg["assemblies"] if a["id"] == "platta_pa_mark")
    assert [v["key"] for v in slab["variants"]][:2] == ["A", "B"]
    assert slab["variants"][0]["u_estimate"] and slab["variants"][0]["layers"][0]["material"]
    assert json.loads(json.dumps(reply)) == reply


def test_round_of_reads_a_notebook_name():
    from rmink.studio import round_of

    assert round_of("Garage r03 · 2 frågor") == {"base": "Garage", "round": 3, "note": "2 frågor"}
    assert round_of("Bastu r00 skiss_2") == {"base": "Bastu", "round": 0, "note": "skiss_2"}
    assert round_of("Bastu r00 handritning") == {"base": "Bastu", "round": 0, "note": "handritning"}
    assert round_of("Symboler i rmink r01") == {"base": "Symboler i rmink", "round": 1, "note": ""}
    assert round_of("mona_lisa") == {} and round_of("Garage r09x") == {}


def test_tree_and_notebook_read_the_tablet(engine, examples, tmp_path, monkeypatch):
    monkeypatch.setenv("RMINK_TRANSPORT", f"folder:{tmp_path / 'tablet'}")
    monkeypatch.setattr("rmink.studio.workdir", lambda: tmp_path)
    for name in ("Prov r01", "Prov r02 · 1 fråga"):
        sent = engine.handle({
            "op": "build", "name": name, "output": str(tmp_path / "p.rmdoc"), "send": True,
            "folder": "/rmink/Bygg/Prov", "pages": [{"path": str(examples["photo"])}] * 2,
        })  # fmt: skip
        assert sent["ok"], sent

    top = engine.handle({"op": "tree"})
    assert top["ok"] and not top["cached"]
    assert top["entries"] == [{"name": "Bygg", "folder": True, "path": "/rmink/Bygg"}]
    tree = engine.handle({"op": "tree", "path": "/rmink/Bygg/Prov"})
    assert [(e["base"], e["round"], e["note"]) for e in tree["entries"]] == [
        ("Prov", 1, ""), ("Prov", 2, "1 fråga"),
    ]  # fmt: skip
    # The listing is kept: a notebook left there later shows with ``fresh``.
    (tmp_path / "tablet" / "rmink" / "Bygg" / "Prov" / "Prov r02 · 1 fråga.rmdoc").unlink()
    assert len(engine.handle({"op": "tree", "path": "/rmink/Bygg/Prov"})["entries"]) == 2
    again = engine.handle({"op": "tree", "path": "/rmink/Bygg/Prov", "fresh": True})
    assert [e["name"] for e in again["entries"]] == ["Prov r01"]

    page = engine.handle({"op": "notebook", "path": "/rmink/Bygg/Prov/Prov r01", "index": 1})
    assert page["ok"], page
    assert page["pages"] == 2 and page["index"] == 1 and page["width"] == get_device("rm2").width
    assert page["strokes"] and page["points"] == sum(len(s["p"]) // 2 for s in page["strokes"])
    missing = engine.handle({"op": "notebook", "path": "/rmink/Bygg/Prov/Finns inte"})
    assert not missing["ok"]
