"""Forms: marks drawn at known places are read back as the values they stand for."""

import json

import numpy as np
import pymupdf
import pytest

from rmink.devices import get_device
from rmink.forms import catalog, workflow
from rmink.forms.build import build_pdf
from rmink.forms.model import EMBEDDED, Block, Form, Row, Section
from rmink.forms.read import apply, embedded_form, read_form
from rmink.forms.scale import Scale, money, number
from rmink.forms.selftest import cross, ink_for, line, notebook, ring, run
from rmink.model import Stroke
from rmink.transport import CloudTransport, FolderTransport

RM2 = get_device("rm2")
K = RM2.dpi / 72


def built(form: Form) -> tuple[Form, bytes]:
    return form, build_pdf(form, RM2)


def read(form: Form, pdf: bytes, ink: dict) -> object:
    return read_form(notebook(pdf, ink, RM2))


def zone(form: Form, zone_id: str):
    return next((b, z) for b in form.blocks() for z in b.zones if z.id == zone_id)


def on_axis(form: Form, zone_id: str, value: float):
    _, z = zone(form, zone_id)
    t = z.scale.position(value)
    return (z.a[0] + t * (z.b[0] - z.a[0]), z.a[1] + t * (z.b[1] - z.a[1]))


def test_scales_go_there_and_back():
    money_scale = catalog.scale("pengar")
    assert money_scale.value(money_scale.position(350_000)) == 350_000
    assert money_scale.value(0.5) == 1_000_000
    months = catalog.scale("horisont")
    assert [months.position(v) for v in (0, 6, 36)] == [0, 0.4, 1]
    assert months.value(0.5) == 9  # halfway between 6 and 12
    assert Scale(ticks=[1, 5], snap=0.5).value(0.63) == 3.5


def test_numbers_are_written_the_swedish_way():
    assert number(3.5) == "3,5"
    assert number(12000) == "12 000"
    assert (money(350_000), money(2_400_000), money(900)) == ("350 tkr", "2,4 Mkr", "900 kr")


def test_every_method_reads_back_what_was_drawn():
    rows = run()
    assert len(rows) > 40
    assert [r for r in rows if not r[3]] == []


def test_the_pdf_has_contents_links_and_the_form_inside():
    form, pdf = built(catalog.catalogue())
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    assert abs(doc[0].rect.width - 447.3) < 0.1
    targets = [link["page"] for link in doc[0].get_links()]
    assert targets == [s.page for s in form.sections]
    assert [t[1] for t in doc.get_toc()][:2] == ["Innehåll", "Kundkort"]
    assert all(doc[n].get_links() for n in range(1, doc.page_count))  # a way back
    inside = Form.model_validate_json(doc.embfile_get(EMBEDDED))
    assert inside.name == "Metodkatalogen" and inside.zones()


def test_a_cross_is_today_and_a_ring_is_where_to_be():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "lage:1")
    ink = cross(on_axis(form, "lage:1", 3.5), K) + ring(on_axis(form, "lage:1", 2.0), K)
    r = read(form, pdf, {block.page: ink})
    assert r.values == {"lage:1:nu": 3.5, "lage:1:mal": 2.0}
    assert r.unclear == []


def test_a_ring_round_the_cross_means_no_gap():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "lage:1")
    at = on_axis(form, "lage:1", 3.0)
    r = read(form, pdf, {block.page: cross(at, K) + ring(at, K, 7.0)})
    assert r.values == {"lage:1:nu": 3.0, "lage:1:mal": 3.0}


def test_a_single_stroke_across_the_scale_counts_as_a_cross():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "storlek:tid")
    x, y = on_axis(form, "storlek:tid", 12)
    r = read(form, pdf, {block.page: line((x, y - 6), (x, y + 6), K)})
    assert r.values == {"storlek:tid": 12}


def test_two_crosses_on_a_scale_change_nothing_and_are_reported():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "lage:1")
    ink = cross(on_axis(form, "lage:1", 2), K) + cross(on_axis(form, "lage:1", 4), K)
    r = read(form, pdf, {block.page: ink})
    assert r.values == {}
    assert [(u.id, u.why) for u in r.unclear] == [("lage:1:nu", "flera kryss")]


def test_a_mark_away_from_the_scales_is_noted():
    form, pdf = built(catalog.catalogue())
    block, z = zone(form, "lage:1")
    r = read(form, pdf, {block.page: cross((z.a[0] + 40, z.a[1] + 22), K)})
    assert r.values == {}
    assert "hör inte till någon skala" in r.notes[0]


def test_the_radar_reads_each_axis():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "radar:cpq")
    ink = []
    for area, now, goal in (("cpq", 1.5, 4.0), ("kundservice", 3.0, 5.0)):
        ink += cross(on_axis(form, f"radar:{area}", now), K)
        ink += ring(on_axis(form, f"radar:{area}", goal), K)
    r = read(form, pdf, {block.page: ink})
    assert r.values == {
        "radar:cpq:nu": 1.5, "radar:cpq:mal": 4.0,
        "radar:kundservice:nu": 3.0, "radar:kundservice:mal": 5.0,
    }  # fmt: skip


def test_a_line_from_the_dot_places_the_thing_whichever_way_it_is_drawn():
    form, pdf = built(catalog.catalogue())
    block, z = zone(form, "matris:B")
    x0, y0, x1, y1 = block.geometry["area"]
    end = (x0 + 0.25 * (x1 - x0), y0 + 0.25 * (y1 - y0))
    for a, b in ((z.a, end), (end, z.a)):
        r = read(form, pdf, {block.page: line(a, b, K, bend=10)})
        assert r.values == {"matris:B": [2.5, 7.5]}


def test_a_line_from_nowhere_places_nothing():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "matris:B")
    x0, y0, x1, y1 = block.geometry["area"]
    r = read(form, pdf, {block.page: line((x0 + 20, y0 + 20), (x0 + 90, y0 + 60), K)})
    assert r.values == {}
    assert "går inte från en prick" in r.notes[0]


def test_the_time_line_reads_start_and_end_in_whole_months():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "horisont:A")
    a, b = on_axis(form, "horisont:A", 6), on_axis(form, "horisont:A", 12)
    r = read(form, pdf, {block.page: line((a[0] + 2, a[1] - 3), (b[0] - 2, b[1] + 3), K)})
    assert r.values == {"horisont:A": [6, 12]}


def test_two_lines_apart_in_a_row_are_unclear():
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "horisont:A")
    ink = line(on_axis(form, "horisont:A", 0), on_axis(form, "horisont:A", 3), K)
    ink += line(on_axis(form, "horisont:A", 12), on_axis(form, "horisont:A", 24), K)
    r = read(form, pdf, {block.page: ink})
    assert r.values == {} and r.unclear[0].why == "flera streck på samma rad"


def test_points_are_counted_and_a_wrong_sum_is_noted():
    form, pdf = built(catalog.catalogue())
    r = read(form, pdf, ink_for(form, {"poang:A": 50, "poang:B": 30}, RM2))
    assert r.values == {"poang:A": 50, "poang:B": 30}
    assert "summan är 80, inte 100" in r.notes[0]


def test_two_crosses_where_one_is_chosen_are_unclear_and_a_filled_box_is_taken_back():
    form, pdf = built(catalog.catalogue())
    block, z = zone(form, "steg:1:niva")
    two = ink_for(form, {"steg:1:niva": ["2", "4"]}, RM2)
    r = read(form, pdf, two)
    assert r.values == {} and r.unclear[0].why == "flera kryss där ett ska väljas"
    x0, y0, x1, y1 = (v * K for v in z.boxes[1].rect)
    filled = [
        Stroke(np.linspace((x0 + 2, y), (x1 - 2, y), 10), width=6.0)
        for y in np.arange(y0 + 2, y1 - 1, 4.0)
    ]
    two[block.page] += filled
    assert read(form, pdf, two).values == {"steg:1:niva": "4"}


def test_handwriting_comes_out_as_images_and_goes_in_as_text():
    form, pdf = built(catalog.catalogue())
    block, z = zone(form, "init:A")
    xs = np.linspace(z.rect[0] + 10, z.rect[0] + 120, 60)
    scribble = Stroke(np.column_stack([xs, (z.rect[1] + z.rect[3]) / 2 + 5 * np.sin(xs / 4)]) * K)
    r = read(form, pdf, {block.page: [scribble]})
    assert [w.id for w in r.written] == ["init:A"]
    assert r.written[0].png.startswith(b"\x89PNG")
    following = apply(r, {"init:A": " Nytt kundregister "})
    assert following.values["init:A"] == "Nytt kundregister"
    assert following.revision == 2
    with pytest.raises(ValueError, match="inget sådant fält"):
        apply(r, {"lage:1": "3"})


def test_the_next_revision_shows_the_name_on_the_pages_that_follow(tmp_path):
    form, pdf = built(catalog.example())
    r = read(form, pdf, ink_for(form, {"matris:A": [2.0, 8.0], "radar:cpq:nu": 2.0}, RM2))
    following, path = workflow.finish(r, {"init:A": "Nytt kundregister"}, tmp_path)
    assert path.name == "Nordviken r02.rmdoc"
    again = embedded_form(path.read_bytes())
    assert again.values["matris:A"] == [2.0, 8.0]
    assert zone(again, "matris:A")[1].what == "A Nytt kundregister"
    assert zone(again, "matris:A")[0].rows[0].label == "A"  # the name is not baked in
    saved = json.loads((tmp_path / workflow.READING).read_text("utf-8"))
    assert saved["varden"] == {"matris:A": [2.0, 8.0], "radar:cpq:nu": 2.0}
    assert workflow.saved_form(tmp_path).revision == 2
    # A mark on r02 replaces the value.
    pdf2 = build_pdf(again, RM2)
    r2 = read(again, pdf2, ink_for(again, {"radar:cpq:nu": 3.0}, RM2))
    assert apply(r2).values["radar:cpq:nu"] == 3.0


def test_the_command_reads_a_form_to_the_end(tmp_path):
    from typer.testing import CliRunner

    from rmink import cli

    form, pdf = built(catalog.example())
    sent = tmp_path / "sent.rmdoc"
    sent.write_bytes(notebook(pdf, ink_for(form, {"radar:cpq:nu": 2.0}, RM2), RM2))
    result = CliRunner().invoke(cli.app, ["form", "read", str(sent), "-o", str(tmp_path / "out")])
    assert result.exit_code == 0, result.exception
    assert "1 värde läst" in result.output
    assert "Nordviken r02.rmdoc" in result.output.replace("\n", "")


def test_long_cards_go_on_over_pages_and_keep_their_ids():
    rows = [Row(id=f"f{i}", label=f"Fråga {i}", lines=2) for i in range(14)]
    form = Form(name="Lång", sections=[Section(id="s", title="Frågor", blocks=[
        Block(id="svar", kind="card", title="Steg 1", rows=rows)])])  # fmt: skip
    build_pdf(form, RM2)
    pieces = form.sections[0].blocks
    assert len(pieces) > 1 and pieces[1].title == "Steg 1, forts."
    assert [z.id for z in form.zones()] == [f"svar:f{i}" for i in range(14)]
    assert len({b.page for b in pieces}) == len(pieces)
    assert all(b.rect[3] <= 596.4 for b in pieces)


def test_a_client_form_never_goes_through_the_cloud(tmp_path):
    form = catalog.example()
    path = workflow.build_revision(form, tmp_path / "f", RM2, seed=1)
    with pytest.raises(workflow.FormError, match="skickas inte via reMarkables moln"):
        workflow.send(form, path, CloudTransport("token"))
    with pytest.raises(workflow.FormError, match="hämtas inte via"):
        workflow.latest(CloudTransport("token"), "Nordviken")
    workflow.check_way(catalog.catalogue(), CloudTransport("token"))  # no client: any way


def test_a_client_form_goes_to_its_folder_and_the_newest_is_found(tmp_path):
    via = FolderTransport(tmp_path / "tablet")
    form = catalog.example()
    first = workflow.send(form, workflow.build_revision(form, tmp_path / "a", RM2, seed=1), via)
    assert first == "/rmink/Konsult/Nordviken/Nordviken r01"
    form.revision = 2
    workflow.send(form, workflow.build_revision(form, tmp_path / "b", RM2, seed=1), via)
    assert workflow.latest(via, "Nordviken") == "/rmink/Konsult/Nordviken/Nordviken r02"
    assert embedded_form(via.get(first)).client == "Nordviken"
    with pytest.raises(workflow.FormError, match="ingen mapp"):
        workflow.latest(via, "Ingen")


def test_a_notebook_that_is_no_form_says_so(examples, tmp_path):
    from rmink.workbook.agent import check_workbook
    from rmink.workbook.workflow import build_revision

    wb = check_workbook({"name": "Bok", "sections": [
        {"id": "s1", "title": "A", "fields": [{"id": "s1f1", "prompt": "Vad?"}]}]})  # fmt: skip
    path = build_revision(wb, tmp_path / "wb", RM2, seed=1)
    with pytest.raises(ValueError, match="inget formulär"):
        read_form(path.read_bytes())


def test_an_open_ring_and_a_line_along_the_scale_as_drawn_on_an_rm2():
    # Measured on an rm2: a ring 12 pt wide whose ends were 5 pt apart, and a line
    # drawn from the cross to the ring to show the gap.
    form, pdf = built(catalog.catalogue())
    block, _ = zone(form, "lage:2")
    now, goal = on_axis(form, "lage:2", 3.5), on_axis(form, "lage:2", 5.0)
    turn = np.linspace(0.3, 2 * np.pi - 0.55, 60)
    wobble = 6 + 0.9 * np.sin(3 * turn)
    open_ring = Stroke(
        np.column_stack([goal[0] + wobble * np.cos(turn), goal[1] + wobble * np.sin(turn)]) * K
    )
    ink = cross(now, K) + [open_ring] + line((now[0] + 3, now[1]), (goal[0] - 4, goal[1] + 2), K)
    r = read(form, pdf, {block.page: ink})
    assert r.values == {"lage:2:nu": 3.5, "lage:2:mal": 5.0}
    assert r.notes == []


def scribble_in(rect) -> Stroke:
    xs = np.linspace(rect[0] + 6, rect[2] - 6, 60)
    return Stroke(np.column_stack([xs, (rect[1] + rect[3]) / 2 + 4 * np.sin(xs / 3)]) * K)


def test_a_new_thing_takes_the_next_letter_and_is_named_where_it_is_graded(tmp_path):
    form, pdf = built(catalog.example())
    points = form.block("poang")
    name = next(z for z in points.zones if z.id == "init:D" and z.kind == "write")
    assert name.what == "Namn på D"
    ink = ink_for(form, {"poang:D": 30, "horisont:D": [3, 12]}, RM2)
    ink[points.page].append(scribble_in(name.rect))
    r = read(form, pdf, ink)
    assert r.values == {"poang:D": 30, "horisont:D": [3, 12]}  # the writing is no cross
    assert [w.id for w in r.written] == ["init:D"]
    following, _ = workflow.finish(r, {"init:D": "Superinitiativet"}, tmp_path)
    build_pdf(following, RM2)
    shown = [z.what for z in following.zones() if z.id in ("matris:D", "horisont:D", "poang:D")]
    assert shown == ["D Superinitiativet"] * 3
    card = next(z for z in following.block("init").zones if z.id == "init:D")
    assert card.kind == "write" and following.values["init:D"] == "Superinitiativet"


def test_a_name_beside_the_letter_on_the_time_line_is_not_a_bar():
    form, pdf = built(catalog.example())
    lanes = form.block("horisont")
    name = next(z for z in lanes.zones if z.id == "init:A" and z.kind == "write")
    r = read(form, pdf, {lanes.page: [scribble_in(name.rect)]})
    assert r.values == {} and r.unclear == []
    assert [w.id for w in r.written] == ["init:A"]


def test_a_name_is_shown_once_on_a_form_that_was_never_saved():
    form = catalog.example()  # its blocks share their rows until it has been to JSON and back
    form.values["init:A"] = "Kundhantering"
    build_pdf(form, RM2)
    shown = {z.what for z in form.zones() if z.id in ("poang:A", "matris:A", "horisont:A")}
    assert shown == {"A Kundhantering"}


def rows_of(form: Form, block_id: str) -> str:
    return "".join(r.id for b in form.blocks() if b.id == block_id for r in b.rows)


def test_the_pages_grow_with_the_things_that_are_named(tmp_path):
    form, pdf = built(catalog.example())
    grown = ("init", "prio", "poang", "matris", "horisont", "kostnad", "nytta", "resurser")
    assert {rows_of(form, b) for b in grown} == {"ABCD"}  # nothing named yet
    # A new thing is written on the card's next free line and graded on a page.
    card = next(z for z in form.block("init").zones if z.id == "init:C")
    ink = ink_for(form, {"poang:D": 20}, RM2)
    ink.setdefault(form.block("init").page, []).append(scribble_in(card.rect))
    r = read(form, pdf, ink)
    assert [w.id for w in r.written] == ["init:C"]
    following, path = workflow.finish(r, {"init:C": "Nytt kundregister"}, tmp_path)
    assert {rows_of(following, b) for b in grown} == {"ABCDEF"}  # D has points; two free after it
    again = embedded_form(path.read_bytes())  # as the tablet hands it back
    again.values["init:H"] = "Superinitiativet"
    build_pdf(again, RM2)
    assert {rows_of(again, b) for b in grown} == {"ABCDEFGHIJ"}
    assert len([b for b in again.blocks() if b.id == "kostnad"]) > 1  # it went over a page
    build_pdf(again, RM2)  # and laying it out again does not lose or double rows
    assert rows_of(again, "kostnad") == "ABCDEFGHIJ"
    ids = [z.id for z in again.zones() if z.id.startswith("kostnad:")]
    assert ids == [f"kostnad:{x}" for x in "ABCDEFGHIJ"]
    card = [z.id for z in again.block("init").zones]
    assert card == [f"init:{x}" for x in "ABCDEFGHIJ"]
    assert "poang:D" in again.values and again.values["init:C"] == "Nytt kundregister"


def test_the_example_is_to_look_at_and_nothing_on_it_is_read():
    form, pdf = built(catalog.catalogue())
    example = form.block("init-ex")
    assert example.example and "".join(r.id for r in example.rows) == "ABCD"  # no free rows
    assert not [z for z in form.block("poang-ex").zones if z.kind == "write"]  # no names to add
    last = next(z for z in example.zones if z.id == "init-ex:D")
    ink = {example.page: [scribble_in(last.rect)]}
    ink[form.block("lage-ex").page] = cross(on_axis(form, "lage-ex:1", 3.0), K)
    r = read(form, pdf, ink)
    assert (r.values, r.written, r.unclear) == ({}, [], [])


def test_points_are_shared_out_afresh_when_there_are_some_already(tmp_path):
    form = catalog.example()
    form.values.update({"poang:A": 60, "poang:B": 40, "init:A": "Kundhantering"})
    pdf = build_pdf(form, RM2)
    block = form.block("poang")
    assert block.geometry["again"]
    assert rows_of(form, "poang") == "ABCD"
    # Only the new rows are places to cross; the points so far are shown above them.
    places = [z for z in block.zones if z.kind == "choice"]
    assert [z.id for z in places] == [f"poang:{x}" for x in "ABCD"]
    assert places[0].rect[1] > block.rect[1] + 4 * 24
    # Nothing crossed: the points stand.
    assert read(form, pdf, {}).values == {}
    # A new thing C comes in: all rows are crossed again, and B gets none.
    r = read(form, pdf, ink_for(form, {"poang:A": 50, "poang:C": 50}, RM2))
    assert r.values == {"poang:A": 50, "poang:C": 50, "poang:B": 0, "poang:D": 0}
    assert r.notes == []
    r = read(form, pdf, ink_for(form, {"poang:C": 10}, RM2))
    assert "summan är 10, inte 100" in r.notes[0]
    following, _ = workflow.finish(r, None, tmp_path)
    assert rows_of(following, "poang") == "ABCDE"  # no points is not in use: C is the last


def test_a_block_made_taller_by_its_values_takes_a_new_page():
    form = catalog.catalogue()
    form.values.update({f"poang:{x}": 20 for x in "ABCDE"})
    build_pdf(form, RM2)
    example, own = form.block("poang-ex"), form.block("poang")
    assert own.page == example.page + 1  # empty, they share a page
    assert all(b.rect[3] <= 596.4 - 14 for b in form.blocks())


def test_an_example_shows_its_points_once():
    form, _ = built(catalog.catalogue())
    assert "again" not in form.block("poang-ex").geometry
    assert "again" not in form.block("poang").geometry  # nothing to share out afresh yet


def test_a_heat_map_is_read_as_crosses_and_shaded_where_it_is_hot():
    form = catalog.catalogue()
    block = form.block("varme")
    assert block.heat and len(block.rows) == 5 and len(block.columns) == 4
    drawn = {"varme:cpq:data": "3", "varme:kundservice:system": "1"}
    pdf = build_pdf(form, RM2)
    reading = read_form(notebook(pdf, ink_for(form, drawn, RM2), RM2))
    assert {k: reading.values[k] for k in drawn} == drawn

    def tones(pdf: bytes) -> list[float]:
        page = pymupdf.open(stream=pdf, filetype="pdf")[block.page]
        return sorted(round(d["fill"][0], 2) for d in page.get_drawings() if d.get("fill"))

    def count(pdf: bytes, tone: float) -> int:
        return tones(pdf).count(tone)

    after = build_pdf(apply(reading), RM2)
    assert count(after, 0.45) == count(pdf, 0.45) + 1  # the cell that burns
    assert count(after, 0.9) == count(pdf, 0.9) + 1  # the one that works
    text = pymupdf.open(stream=after, filetype="pdf")[block.page].get_text()
    assert "Varmast: Offert och pris (3)" in text


def test_things_are_listed_under_the_box_each_got():
    form = catalog.catalogue()
    drawn = {"sortera:A:val": "Måste", "sortera:B:val": "Inte nu", "sortera:C:val": "Måste"}
    pdf = build_pdf(form, RM2)
    reading = read_form(notebook(pdf, ink_for(form, drawn, RM2), RM2))
    assert {k: reading.values[k] for k in drawn} == drawn
    after = apply(reading)
    text = (
        pymupdf.open(stream=build_pdf(after, RM2), filetype="pdf")[after.block("sortera").page]
        .get_text()
        .split("Prova själv")[1]
    )
    assert "Måste: A, C" in text and "Inte nu: B" in text and "Bör:" not in text


def test_the_stairs_read_the_step_under_the_cross_and_the_ring():
    form, pdf = built(catalog.catalogue())
    zone = next(z for z in form.block("trappa").zones if z.kind == "steps")
    x0, y0, x1, y1 = zone.boxes[1].rect  # step 2, marked up in its corner
    a0, b0, a1, b1 = zone.boxes[4].rect
    ink = {form.block("trappa").page: cross((x1 - 12, y0 + 12), K) + ring((a0 + 12, b1 - 12), K)}
    reading = read(form, pdf, ink)
    assert reading.values == {"trappa:1:nu": 2, "trappa:1:mal": 5}
    two = {form.block("trappa").page: cross((x1 - 12, y0 + 12), K) + cross((a0 + 12, b1 - 12), K)}
    unclear = read(form, pdf, two)
    assert not unclear.values and [u.why for u in unclear.unclear] == ["flera kryss"]


def test_the_quarters_are_added_up():
    form = catalog.catalogue()
    drawn = {"belaggning:A:k1": "½", "belaggning:B:k1": "2", "belaggning:B:k4": "¼"}
    pdf = build_pdf(form, RM2)
    reading = read_form(notebook(pdf, ink_for(form, drawn, RM2), RM2))
    assert {k: reading.values[k] for k in drawn} == drawn
    after = apply(reading)
    pages = pymupdf.open(stream=build_pdf(after, RM2), filetype="pdf")
    text = pages[after.block("belaggning").page].get_text().split("Prova själv")[-1]
    assert text.split("Summa heltid")[1].split()[:4] == ["2,5", "0", "0", "0,25"]
