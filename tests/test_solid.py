"""A plan as a 3D model: walls, openings and what the plan does not say."""

from __future__ import annotations

import itertools
import json
from collections import Counter

import numpy as np
import pytest
from test_rounds import FakeClient, _turns, config_home, sketch  # noqa: F401
from test_usb import tablet  # noqa: F401
from typer.testing import CliRunner

from rmink.cli import app
from rmink.drawing.model import Alternatives, Dimension, Drawing, Element, Option, Symbol
from rmink.drawing.solid import PlanError, area, build, overlap, wall_question
from rmink.drawing.solid_files import _triangles, obj, partdown, write
from rmink.drawing.store import FileStore


def wall(id_, *points, closed=False):
    return Element(id=id_, kind="polyline", points=points, closed=closed, category="structure")


def room(**kw) -> Drawing:
    """6000 x 4000 mm at 10 mm per px, a wall across at x = 2000, a door in a
    gap of the front wall, a door in the inner wall, and a window at the back."""
    d = Drawing(
        name="Stuga",
        elements=[
            wall("v1", (300, 500), (100, 500), (100, 100), (700, 100), (700, 500), (390, 500)),
            Element(id="v2", kind="line", points=[(300, 100), (300, 500)], category="structure"),
            Element(id="ugn", kind="rect", points=[(310, 120), (370, 180)]),
            Element(id="t", kind="text", points=[(315, 155)], text="VEDUGN", size=10),
            Element(id="b", kind="rect", points=[(600, 100), (700, 500)], category="hidden"),
        ],
        dimensions=[
            Dimension(id="m1", start=(100, 100), end=(700, 100), text="6000", value=6000),
            Dimension(id="m2", start=(700, 100), end=(700, 500), text="4,0", unit="m"),
        ],
        symbols=[
            Symbol(id="d1", kind="door", at=(345, 455), size=90),
            Symbol(id="d2", kind="door", at=(260, 340), size=80, rotation=-90),
            Symbol(id="f1", kind="window", at=(500, 100), size=120),
        ],
    )
    return d.model_copy(update=kw)


def of(model, kind):
    return [s for s in model.solids if s.kind == kind]


def volume(model, s) -> float:
    return sum(area(p) * (b - a) for p, a, b in model.pieces(s))


def test_walls_get_their_written_size_and_do_not_overlap():
    m = build(room())
    assert m.size == pytest.approx((6000, 4000))
    assert len(of(m, "wall")) == 4 and len(of(m, "partition")) == 1
    walls = of(m, "wall") + of(m, "partition")
    for i, a in enumerate(walls):
        for b in walls[i + 1 :]:
            assert area(overlap(a.outline, b.outline)) < 1
    # A closed ring 120 mm thick, with the inner wall between its insides.
    assert sum(area(s.outline) for s in of(m, "wall")) == pytest.approx(6000 * 4000 - 5760 * 3760)
    assert area(of(m, "partition")[0].outline) == pytest.approx(95 * 3760)
    assert area(of(m, "floor")[0].outline) == pytest.approx(6000 * 4000)


@pytest.mark.parametrize(
    ("measured", "size"), [("outside", 6000), ("middle", 6120), ("inside", 6240)]
)
def test_what_the_dimensions_go_to(measured, size):
    d = room()
    d.build.measured = measured
    m = build(d)
    assert m.size[0] == pytest.approx(size)
    ring = size * (size - 2000) - (size - 240) * (size - 2240)
    assert sum(area(s.outline) for s in of(m, "wall")) == pytest.approx(ring)


def test_openings_are_cut_out():
    m = build(room())
    found = {o.id: (o.kind, o.end - o.start) for s in m.solids for o in s.openings}
    assert found == {
        "d1": ("door", pytest.approx(900)),
        "d2": ("door", pytest.approx(800)),
        "f1": ("window", pytest.approx(1200)),
    }
    for s in of(m, "wall") + of(m, "partition"):
        holes = sum(
            overlap(s.hole(o), s.outline).size and area(overlap(s.hole(o), s.outline)) * (b - a)
            for o in s.openings
            for a, b in [m.opening_levels(o)]
        )
        assert volume(m, s) == pytest.approx(area(s.outline) * 2300 - holes)
    assert len(of(m, "door")) == 2 and len(of(m, "window")) == 1


def test_a_gap_without_a_door_stays_open():
    d = room()
    d.symbols = [s for s in d.symbols if s.id != "d1"]
    front = [s for s in of(build(d), "wall") if np.ptp(s.outline[:, 1]) < 200]
    assert any(np.ptp(s.outline[:, 0]) < 3200 and s.outline[:, 1].max() < 200 for s in front)


def test_an_l_shaped_house_has_only_outer_walls():
    d = room(symbols=[])
    d.elements = [
        wall(
            "v", (100, 100), (700, 100), (700, 300), (400, 300), (400, 500), (100, 500), closed=True
        )
    ]
    m = build(d)
    assert len(of(m, "wall")) == 6 and not of(m, "partition")
    assert area(of(m, "floor")[0].outline) == pytest.approx(6000 * 4000 - 3000 * 2000)
    # All the thickness is inside the drawn lines.
    ring = sum(area(s.outline) for s in of(m, "wall"))
    assert ring == pytest.approx(120 * (20_000 - 4 * 120), rel=0.001)


def test_the_third_dimension_shows_what_the_plan_hides():
    remarks = " ".join(build(room()).remarks)
    assert "Vedugn står 52 mm från Innervägg 1, 80 mm från" in remarks
    assert "1000 mm på ritningen blir 880 mm innanför väggen" in remarks
    assert "Dörren d1 krockar med Innervägg 1 när den är öppen" in remarks
    assert "Dörren d2 krockar" not in remarks


def test_every_guess_is_listed_and_an_answer_ends_it():
    d = room()
    assert {a.key for a in build(d).assumed} == {
        "wall_height", "wall_thickness", "partition_thickness", "door_height", "window_sill",
        "window_height", "measured", "heights.ugn", "heights.b",
    }  # fmt: skip
    d.build.wall_height = 2500
    d.build.heights = {"ugn": 800}
    d = Drawing.model_validate_json(d.model_dump_json())  # as between two revisions
    m = build(d)
    assert {"wall_height", "heights.ugn"}.isdisjoint(a.key for a in m.assumed)
    assert of(m, "wall")[0].z1 == 2500 and of(m, "fire")[0].z1 == 800


def test_materials_the_drawing_names_follow_their_parts(tmp_path):
    d = room()
    d.symbols[0].label = "Glasdörr"
    d.build.materials = {"v1": "Trä", "d1": "Glas", "b": "Trä"}
    m = build(d)
    assert {s.material for s in of(m, "wall")} == {"Trä"} and of(m, "partition")[0].material == ""
    files = partdown(m)
    door = files["project/glasdorr_d1.part.txt"]
    assert 'material "Glas" (density: 2500 kg/m3)' in door and "#9cc3cf" in door
    write(m, tmp_path)
    used = {r for r in (tmp_path / "stuga_r01.obj").read_text().splitlines() if "usemtl" in r}
    made = (tmp_path / "stuga_r01.mtl").read_text()
    assert all(r.replace("usemtl", "newmtl") + "\n" in made for r in used)


def l_shaped() -> Drawing:
    points = [(100, 100), (700, 100), (700, 300), (400, 300), (400, 500), (100, 500)]
    size = Dimension(id="m1", start=(100, 100), end=(700, 100), text="6000", value=6000)
    return Drawing(name="Vinkel", elements=[wall("v", *points, closed=True)], dimensions=[size])


@pytest.mark.parametrize("plan", [room, l_shaped])
@pytest.mark.parametrize("measured", ["outside", "middle", "inside"])
@pytest.mark.parametrize("key", "ABCD")
def test_layers_fill_the_wall_and_go_round_the_corners(plan, measured, key):
    d = plan()
    d.build.measured = measured
    ask = build(d).ask
    assert [o.key for o in ask.options] == ["A", "B", "C", "D"]
    d.alternatives = [ask.model_copy(update={"chosen": key})]
    m = build(d)
    assert m.ask is None and "wall_thickness" not in {a.key for a in m.assumed}
    parts = of(m, "wall")
    first = [s for s in parts if s.label.startswith("Yttervägg 1,")]
    assert len(parts) == len(first) * len({s.label.split(",")[0] for s in parts})
    for a, b in itertools.combinations([*parts, *of(m, "partition")], 2):
        assert area(overlap(a.outline, b.outline)) < 1, (a.label, b.label)
    d.alternatives = []
    d.build.wall_thickness = sum(s.layer.thickness for s in first)
    whole = build(d)
    assert m.size == pytest.approx(whole.size)
    assert sum(volume(m, s) for s in parts) == pytest.approx(
        sum(volume(whole, s) for s in of(whole, "wall"))
    )


def test_the_question_fits_the_building():
    assert wall_question(room()).options[0].variant == "yv1_a"
    sauna = wall_question(room(name="Bastu"))
    assert [o.variant for o in sauna.options] == ["yvb_a", "yvb_b", "yvb_c", "yvb_d"]
    # The drawing's own question goes first, and another choice is none of the walls'.
    own = sauna.model_copy(update={"id": "egen", "options": sauna.options[:2]})
    slab = Alternatives(id="p", question="Platta", options=[Option(key="A", title="x")], chosen="A")
    d = room(alternatives=[slab, own])
    assert wall_question(d) is own
    assert build(d).ask is own


def test_an_open_question_is_told_and_a_letter_answers_it(tmp_path):
    file = tmp_path / "bastu.json"
    file.write_text(room(name="Bastu").model_dump_json(), encoding="utf-8")
    args = ["3d", str(file), "-o", str(tmp_path / "ut")]
    r = CliRunner().invoke(app, args)
    assert r.exit_code == 0 and "bastufolie" in r.output and "--vagg A" in r.output
    r = CliRunner().invoke(app, [*args, "--vagg", "b"])
    assert r.exit_code == 0, r.output
    assert "ytterväggens tjocklek" not in r.output and "--vagg A" not in r.output
    text = (tmp_path / "ut" / "bastu_r01.obj").read_text()
    assert "bastufolie" in text and "bastupanel" in text
    r = CliRunner().invoke(app, [*args, "--vagg", "x"])
    assert r.exit_code == 1 and "A, B, C, D" in r.output


def test_a_drawing_saved_before_opens():
    old = room().model_dump(mode="json")
    del old["build"]
    assert Drawing.model_validate(old).build.wall_height is None


def test_what_cannot_be_built_says_why():
    with pytest.raises(PlanError, match="inget mått"):
        build(room(dimensions=[]))
    with pytest.raises(PlanError, match="inga väggar"):
        build(room(elements=[]))
    d = room()
    d.build.window_sill = 2000
    with pytest.raises(PlanError, match="ovanför väggen"):
        build(d)


def test_a_tall_window_ends_level_with_the_door():
    d = room()
    d.build.window_height = 1500
    m = build(d)
    assert (of(m, "window")[0].z0, of(m, "window")[0].z1) == (500, 2000)
    assert "fönstrets underkant 500 mm" in map(str, m.assumed)


def test_two_benches_get_their_own_heights_and_a_narrow_door_is_told():
    d = room()
    d.elements[2].points, d.elements[4].points = [(310, 100), (700, 200)], [(310, 200), (700, 280)]
    d.elements[3].points = [(450, 160)]
    d.elements[3].text = "ÖVRE LAVE"
    d.elements.append(Element(id="u", kind="text", points=[(450, 250)], text="UNDRE LAVE", size=10))
    d.symbols[0].size, d.symbols[0].at = 45, (322, 478)
    m = build(d)
    assert {s.label: s.z1 for s in of(m, "thing")} == {"Övre lave": 950, "Undre lave": 450}
    assert "Dörren d1 är bara 450 mm bred som den är ritad." in m.remarks


def test_a_door_away_from_the_walls_is_left_out_and_told():
    d = room()
    d.symbols.append(Symbol(id="d9", kind="door", at=(550, 300), size=80))
    m = build(d)
    assert any("d9 ligger inte längs någon vägg" in r for r in m.remarks)


def test_the_obj_is_closed_and_has_the_right_volume():
    m = build(room())
    text = obj(m, "x.mtl")
    v = np.array([row.split()[1:] for row in text.splitlines() if row.startswith("v ")], float)
    edges, total = Counter(), 0.0
    for row in text.splitlines():
        if row.startswith("f "):
            f = [int(i) - 1 for i in row.split()[1:]]
            edges.update(zip(f, f[1:] + f[:1], strict=True))
            for a, b in zip(f[1:], f[2:], strict=False):
                total += v[f[0]] @ np.cross(v[a], v[b]) / 6
    assert all(edges[b, a] == n for (a, b), n in edges.items())
    assert total == pytest.approx(sum(volume(m, s) for s in m.solids) / 1e9, rel=0.001)


def test_triangles_of_an_l():
    p = np.array([(0, 0), (6, 0), (6, 2), (3, 2), (3, 4), (0, 4)], float)
    assert sum(area(p[list(t)]) for t in _triangles(p)) == pytest.approx(18)


def test_partdown_keeps_the_heights_adjustable(tmp_path):
    d = room()
    d.build.wall_height = 2400
    files = partdown(build(d))
    top = files["project/main.asm.txt"]
    assert 'param vagg_h = 2400 mm in 1200..3600 mm "Vägghöjd"' in top
    assert 'param dorr_h = 2000 mm in 1000..3000 mm "Dörröppningens höjd, antagen"' in top
    assert json.loads(files["project/design.json"])["risks"] == ["injury"]
    # A part that a later revision no longer has goes away.
    write(build(d), tmp_path)
    d.elements = [e for e in d.elements if e.id != "b"]
    write(build(d), tmp_path)
    left = {p.name for p in (tmp_path / "3D Builds" / "project").iterdir()}
    assert left == {k.removeprefix("project/") for k in partdown(build(d))}


def test_the_command(tmp_path):
    file = tmp_path / "stuga.json"
    file.write_text(room().model_dump_json(), encoding="utf-8")
    out = tmp_path / "ut"
    args = ["3d", str(file), "-o", str(out)]
    r = CliRunner().invoke(
        app, [*args, "--vagghojd", "2500", "--matt", "mitt", "--hojd", "ugn=800"]
    )
    assert r.exit_code == 0, r.output
    assert (out / "stuga_r01.obj").exists()
    assert "vägghöjd" not in r.output and "innerväggens tjocklek 95 mm" in r.output
    for bad in (["--matt", "kant"], ["--hojd", "x=1"], ["--hojd", "ugn=hög"], ["--vagghojd", "-1"]):
        r = CliRunner().invoke(app, [*args, *bad])
        assert r.exit_code == 1 and "fel:" in r.output, bad


def test_the_tool(tmp_path):
    from rmink.mcp_server import create_3d_model

    r = create_3d_model(room().model_dump(mode="json"), str(tmp_path / "ut"))
    assert r["size_mm"] == [6000, 4000]
    assert r["assumed"][0] == {
        "field": "wall_height", "label": "vägghöjd", "value": 2300.0, "text": "vägghöjd 2300 mm",
    }  # fmt: skip


# From a page drawn by hand

HAND = {
    "name": "x",
    "elements": [
        {"id": "V1", "kind": "rect", "points": [[200, 300], [1200, 1000]], "category": "structure"}
    ],
    "dimensions": [
        {"id": "M1", "start": [200, 300], "end": [1200, 300], "text": "4800", "value": 4800}
    ],
    "symbols": [{"id": "d1", "kind": "door", "at": [700, 900], "size": 200}],
}


@pytest.fixture
def hand(sketch, monkeypatch, tmp_path):  # noqa: F811
    """`rmink 3d` on a handmade page, with Claude's answers played back."""
    import anthropic

    clients = []

    def client():
        clients.append(FakeClient(_turns(HAND)))
        return clients[-1]

    monkeypatch.setattr(anthropic, "Anthropic", client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    def run(*args, answer=None):
        args = ["3d", str(sketch), "-o", str(tmp_path / "ut"), *args]
        return CliRunner().invoke(app, args, input=answer)

    run.clients, run.out, run.sketch = clients, tmp_path / "ut", sketch
    return run


def test_a_hand_drawing_is_shown_before_it_is_built(hand):
    r = hand(answer="j\n")
    assert r.exit_code == 0, r.output
    assert r.output.index("mått: 4800") < r.output.index("Stämmer det?")
    assert "väggar: 4" in r.output and "dörrar: 1" in r.output
    assert (hand.out / "tolkning.png").read_bytes()[:4] == b"\x89PNG"
    assert (hand.out / "altan_r01.obj").exists()
    assert FileStore().load("Altan").revision == 1
    # It is saved now: its name is enough, and the page is not paid for twice.
    r = hand("--ja")
    assert r.exit_code == 1 and "redan läst" in r.output and len(hand.clients) == 1
    r = CliRunner().invoke(app, ["3d", "Altan", "-o", str(hand.out)])
    assert r.exit_code == 0, r.output


@pytest.mark.parametrize("answer", ["n\n", ""])
def test_a_wrong_reading_leaves_nothing_saved(hand, answer):
    r = hand(answer=answer)
    assert r.exit_code == 1 and "Ingen ritning är sparad" in r.output
    assert not list(hand.out.glob("*.obj")) and FileStore().load("Altan") is None
    r = hand("--ja", "--note", "måttet är 4500")
    assert r.exit_code == 0, r.output
    assert "måttet är 4500" in str(hand.clients[-1].requests[0]["messages"])


def test_a_hand_drawing_needs_a_key(hand, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    r = hand()
    assert r.exit_code == 1 and "ANTHROPIC_API_KEY" in r.output and not hand.clients


def test_send_puts_the_read_drawing_on_the_tablet(hand, monkeypatch, tmp_path):
    folder = tmp_path / "platta"
    folder.mkdir()
    monkeypatch.setenv("RMINK_TRANSPORT", f"folder:{folder}")
    r = hand("--ja", "--send")
    assert r.exit_code == 0, r.output
    assert "Skickad som" in r.output and list(folder.rglob("*Altan r01*"))
    saved = FileStore().load("Altan")
    assert saved.sketch.sent_as and saved.sketch.written_ids


def test_what_is_no_drawing_is_told_plainly(tmp_path):
    picture = tmp_path / "x.png"
    picture.write_bytes(b"\x89PNG")
    for what, says in (
        (str(picture), "går inte att läsa som ritning"),
        ("Finns inte", 'skriv sökvägen: "/rmink/Finns inte"'),
        (str(tmp_path / "x.rmdoc"), "finns inte"),
    ):
        r = CliRunner().invoke(app, ["3d", what])
        assert r.exit_code == 1 and says in r.output.replace("\n", " "), r.output


def test_a_hand_drawing_goes_both_ways_over_the_cable(hand, tablet, tmp_path):  # noqa: F811
    folder = tablet.add("Rum", tablet.add("Bygg", tablet.add("rmink")))
    tablet.add("ritning", folder, hand.sketch.read_bytes())
    args = ["--via", f"usb:{tablet.host}", "3d", "/rmink/Bygg/Rum/ritning", "--ja", "--send"]
    r = CliRunner().invoke(app, [*args, "-o", str(tmp_path / "ut")])
    assert r.exit_code == 0, r.output
    assert tablet.uploads == [(folder, "Rum r01")] and (tmp_path / "ut" / "rum_r01.obj").exists()
