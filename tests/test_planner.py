"""The planner: its pages and links, and a round of ink read back."""

from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pymupdf
import pytest

from rmink.devices import get_device
from rmink.forms.build import CLOSE, LEFT
from rmink.forms.selftest import cross, line
from rmink.model import Stroke
from rmink.planner import dates, sync, workflow
from rmink.planner.build import TOP, build_pdf, page_plan, side_by_side
from rmink.planner.model import Booking, Planner, Task
from rmink.planner.read import apply, embedded, parse_entry, read_planner
from rmink.planner.selftest import length, notebook, run, scribble, zone
from rmink.transport import FolderTransport
from rmink.workbook.read import read_ink

RM2 = get_device("rm2")
K = RM2.dpi / 72
TODAY = dt.date(2026, 12, 4)
DAY, WEEK = "2026-12-07", "2026-W50"


def a_week(**more) -> Planner:
    """One week in December 2026: a year, a month, a week and seven days."""
    p = workflow.new("2026-12-07", "2026-12-13", today=TODAY)
    return p.model_copy(update=more)


def round_trip(tmp_path, planner: Planner, ink: dict[str, list[Stroke]]):
    path = workflow.build_revision(planner, tmp_path / f"r{planner.revision}", RM2, seed=1)
    return read_planner(notebook(path, planner, ink, RM2))


def pdf_of(path) -> pymupdf.Document:
    return pymupdf.open(stream=read_ink(path.read_bytes(), RM2).pdf, filetype="pdf")


def middle(rect) -> tuple[float, float]:
    return (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2


def filled(rect) -> list[Stroke]:
    """A box inked over, line by line."""
    x0, y0, x1, y1 = rect
    return [s for y in np.arange(y0 + 1, y1, 1.0) for s in line((x0 + 1, y), (x1 - 1, y), K)]


# --- days and pages ----------------------------------------------------------


def test_weeks_and_red_days_are_swedish():
    assert dates.easter(2027) == dt.date(2027, 3, 28)
    assert dates.week_key(dt.date(2026, 12, 28)) == "2026-W53"
    assert dates.week_key(dt.date(2027, 1, 4)) == "2027-W01"
    red = {**dates.holidays(2026), **dates.holidays(2027)}
    for day, name in [
        (dt.date(2026, 12, 24), "Julafton"),
        (dt.date(2026, 12, 26), "Annandag jul"),
        (dt.date(2027, 1, 1), "Nyårsdagen"),
        (dt.date(2027, 1, 6), "Trettondedag jul"),
        (dt.date(2027, 6, 26), "Midsommardagen"),
    ]:
        assert red[day] == name
    assert dates.week_title(dt.date(2026, 12, 28)) == "Vecka 53 · 28 dec – 3 jan 2027"


def test_the_pages_come_in_the_order_of_a_swipe():
    pages = page_plan(dt.date(2026, 12, 1), dt.date(2027, 2, 28))
    kinds = [p.kind for p in pages]
    assert len(pages) == 108
    assert (kinds.count("year"), kinds.count("month"), kinds.count("week")) == (2, 3, 13)
    assert kinds.count("day") == 90
    keys = [p.key for p in pages]
    assert keys[:6] == ["2026", "2027", "2026-12", "2027-01", "2027-02", "2026-W49"]
    assert keys[6] == "2026-12-01"  # the Monday of that week is in November: it has no page
    sunday = keys.index("2026-12-06")
    assert keys[sunday + 1 : sunday + 3] == ["2026-W50", "2026-12-07"]
    assert keys[-1] == "2027-02-28"


def test_every_page_links_back_forward_and_up_and_keeps_clear_of_the_tablets_buttons():
    planner = workflow.new("2026-12", "2027-02", today=TODAY)
    doc = pymupdf.open(stream=build_pdf(planner, RM2), filetype="pdf")
    keys = [ref.key for ref in planner.layout.pages]
    width = doc[0].rect.width
    targets: dict[str, set[str]] = {}
    for n, page in enumerate(doc):
        links = page.get_links()
        rects = [pymupdf.Rect(link["from"]) for link in links]
        targets[keys[n]] = {keys[link["page"]] for link in links}
        for rect in rects:
            assert rect.x0 >= LEFT - 0.1  # clear of the toolbar
            assert rect.x1 <= width - CLOSE + 0.1 or rect.y0 >= TOP  # and of the close button
        for i, a in enumerate(rects):
            for b in rects[i + 1 :]:
                assert (a & b).is_empty or (a & b).width < 0.5 or (a & b).height < 0.5
    day = targets["2026-12-07"]
    assert {"2026-12-06", "2026-12-08", "2026-W50", "2026-12", "2026"} <= day  # back, forward, up
    assert {f"2026-12-{n:02d}" for n in range(8, 14)} <= day  # the week's days down the edge
    assert {"2027-01", "2027-02", "2027", "2026-12-04"} <= day  # months, years and "now"
    assert "2026-11-30" not in keys and "2026-12-02" in targets["2026-12-01"]
    assert {"2026-W49", "2026-W51", "2026-12", "2026", "2026-12-09"} <= targets["2026-W50"]
    assert {"2027-01", "2026", "2026-W53", "2026-12-24"} <= targets["2026-12"]
    assert {"2027", "2026-12", "2026-12-31"} <= targets["2026"]
    assert "2027-02-28" in targets["2027"] and "2027-01" in targets["2027"]
    # The Monday of the first week is outside the planner: its row leads nowhere.
    assert "2026-12-01" in targets["2026-W49"] and "2026-11" not in targets["2026-W49"]


def test_a_day_has_its_hours_its_tasks_and_the_name_of_a_red_day():
    planner = workflow.new("2026-12-24", "2026-12-24", today=TODAY)
    doc = pymupdf.open(stream=build_pdf(planner, RM2), filetype="pdf")
    text = doc[[r.key for r in planner.layout.pages].index("2026-12-24")].get_text()
    assert "Tor 24 dec 2026 · v 52" in text and "Julafton" in text
    assert all(f"{hour:02d}.00" in text for hour in range(7, 20))
    assert "00-07" in text and "20-24" in text and "06.00" not in text and "20.00" not in text
    ids = [z.id for z in planner.layout.zones["day"]]
    assert ids[:4] == ["hel", "tidig", "h07", "h08"] and ids[14:16] == ["h19", "sen"]
    assert [i for i in ids if i.endswith("/klar")] == [f"t{n}/klar" for n in range(1, 7)]
    assert embedded_of(doc).first == dt.date(2026, 12, 24)


def embedded_of(doc: pymupdf.Document) -> Planner:
    return Planner.model_validate_json(doc.embfile_get("rmink.planner.json"))


def test_a_narrow_tablet_is_refused(tmp_path):
    with pytest.raises(workflow.PlannerError, match="för smal"):
        workflow.build_revision(a_week(), tmp_path / "a", get_device("move"))
    with pytest.raises(workflow.PlannerError, match="slutar före"):
        workflow.new("2027-02", "2026-12")


# --- a round -----------------------------------------------------------------


def test_the_self_test_reads_back_what_it_drew():
    assert all(same for *_, same in run())


def test_times_are_read_from_the_start_of_a_line():
    assert parse_entry("15 Tandläkare") == (900, 960, "Tandläkare")
    assert parse_entry("15-16.30 Tandläkare") == (900, 990, "Tandläkare")
    assert parse_entry("kl 7:15 Flyg") == (435, 495, "Flyg")
    assert parse_entry("06.00 - Flyg till Stockholm") == (360, 420, "Flyg till Stockholm")
    assert parse_entry("Julkort") == (None, None, "Julkort")
    assert parse_entry("25 personer kommer") == (None, None, "25 personer kommer")


def test_writing_on_an_hour_is_a_booking_and_a_line_in_the_lane_its_length(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    ink = {
        DAY: scribble(zone(planner, "day", "h13").rect, K)
        + length(planner, 13 * 60, 15 * 60 + 20, K)
        + scribble(zone(planner, "day", "h16").rect, K)
        + scribble(zone(planner, "day", "hel").rect, K)
    }
    reading = round_trip(tmp_path, planner, ink)
    assert [f.id for f in reading.fields()] == [f"{DAY}/hel", f"{DAY}/h13", f"{DAY}/h16"]
    assert [f.label for f in reading.fields()] == ["Hela dagen", "13.00", "16.00"]
    assert reading.spans == {f"{DAY}/h13": (780, 930)}  # rounded to the half hour
    assert reading.pages[0].png[:4] == b"\x89PNG" and reading.pages[0].title == "Mån 7 dec 2026"
    texts = {f"{DAY}/h13": "Workshop", f"{DAY}/h16": "Ring  Stefan", f"{DAY}/hel": "07.15 Flyg"}
    after, _ = apply(reading, texts, TODAY)
    booked = {(b.start, b.end, b.text) for b in after.on(dt.date(2026, 12, 7))}
    assert booked == {(780, 930, "Workshop"), (960, 1020, "Ring Stefan"), (435, 495, "Flyg")}
    # A time written first on an hour row is the booking's own; with a start alone,
    # a line in the lane gives the length.
    timed, _ = apply(reading, {f"{DAY}/h16": "16.30-18 Middag", f"{DAY}/h13": "13 Möte"}, TODAY)
    assert {(b.start, b.end, b.text) for b in timed.bookings} == {
        (990, 1080, "Middag"),
        (780, 930, "Möte"),
    }
    assert after.revision == 2 and after.built == TODAY
    with pytest.raises(ValueError, match="Inget är skrivet"):
        apply(reading, {f"{DAY}/h20": "Bio"})


def test_two_lines_from_the_same_hour_are_unclear_and_one_without_a_booking_is_noted(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    two = length(planner, 540, 600, K) + length(planner, 545, 660, K)
    reading = round_trip(tmp_path, planner, {DAY: two})
    assert not reading.spans and [u.why for u in reading.unclear] == [
        "flera streck från samma timme"
    ]
    alone = round_trip(tmp_path, planner, {DAY: length(planner, 540, 660, K)})
    after, used = apply(alone, None, TODAY)
    assert not after.bookings and not used
    assert alone.notes == [f"{DAY} 09.00: ett streck utan bokning ändrar inget"]


def test_a_cross_makes_a_task_done_and_a_filled_box_takes_it_back(tmp_path):
    planner = a_week(tasks=[Task(id="t1", key=DAY, slot=2, text="Boka resa")], counter=1)
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    box = zone(planner, "day", "t2/klar").rect
    reading = round_trip(tmp_path, planner, {DAY: cross(middle(box), K)})
    assert reading.boxes == {f"{DAY}/t2": True} and not reading.fields()
    done, _ = apply(reading, None, TODAY)
    assert done.task(DAY, 2).done
    back = round_trip(tmp_path, done, {DAY: filled(box)})
    assert back.boxes == {f"{DAY}/t2": False}
    assert not apply(back, None, TODAY)[0].task(DAY, 2).done


def test_a_task_written_and_crossed_in_one_go_is_done(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    box = zone(planner, "week", "u1/klar").rect
    ink = {WEEK: scribble(zone(planner, "week", "u1").rect, K) + cross(middle(box), K)}
    reading = round_trip(tmp_path, planner, ink)
    after, used = apply(reading, {f"{WEEK}/u1": "Skriv offert"}, TODAY)
    assert [(t.key, t.slot, t.text, t.done) for t in after.tasks] == [
        (WEEK, 1, "Skriv offert", True)
    ]
    assert used == {f"{WEEK}/u1", f"{WEEK}/u1/klar"}
    # Not read yet: nothing changes, and the cross waits with the writing.
    waiting, used = apply(reading, None, TODAY)
    assert not waiting.tasks and not used and not reading.notes


def test_a_line_on_the_week_page_lands_on_its_day_and_hour(tmp_path):
    planner = workflow.new("2026-12-01", "2026-12-13", today=TODAY)  # week 50 is its second
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    reading = round_trip(tmp_path, planner, {WEEK: scribble(zone(planner, "week", "d3").rect, K)})
    assert [f.label for f in reading.fields()] == ["Ons 9 dec 2026, raden Ny"]
    after, _ = apply(reading, {f"{WEEK}/d3": "15-16.30 Tandläkare; Lämna bilen"}, TODAY)
    wednesday = [(b.start, b.end, b.text) for b in after.on(dt.date(2026, 12, 9))]
    assert wednesday == [(None, None, "Lämna bilen"), (900, 990, "Tandläkare")]


def test_a_line_through_a_booking_declines_it_and_through_a_task_removes_it(tmp_path):
    planner = a_week(
        bookings=[
            Booking(id="b1", day=dt.date(2026, 12, 7), start=540, end=600, text="Möte Addcent"),
            Booking(id="b2", day=dt.date(2026, 12, 7), start=660, end=720, text="Lunch"),
        ],
        tasks=[Task(id="t3", key=DAY, slot=1, text="Ring Stefan")],
        counter=3,
    )
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    shown = {s.id: s.rect for s in planner.layout.shown[DAY]}
    x0, y0, x1, y1 = shown["b1"]
    tx0, ty0, tx1, ty1 = shown["t3"]
    ink = {
        DAY: line((x0 + 2, (y0 + y1) / 2), (x1 - 2, (y0 + y1) / 2 + 1), K)
        + line((tx0, (ty0 + ty1) / 2), (tx1, (ty0 + ty1) / 2), K)
    }
    reading = round_trip(tmp_path, planner, ink)
    assert reading.struck == ["b1", "t3"] and not reading.fields()
    after, _ = apply(reading, None, TODAY)
    assert [(b.id, b.status) for b in after.bookings] == [("b1", "declined"), ("b2", "confirmed")]
    assert not after.tasks
    # A line through the declined one takes it away.
    again = round_trip(tmp_path, after, {DAY: ink[DAY][:1]})
    last, _ = apply(again, None, TODAY)
    assert [b.id for b in last.bookings] == ["b2"]


def test_taps_on_the_buttons_are_no_ink(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    tap = [Stroke(np.array([[60.0, 20.0], [60.4, 20.3]]) * K)]  # on the back arrow
    edge = [Stroke(np.array([[432.0, 200.0], [436.0, 206.0]]) * K)]  # on a tab
    dot = [Stroke(np.array([[200.0, 300.0], [200.5, 300.4]]) * K)]  # a stray touch
    reading = round_trip(tmp_path, planner, {DAY: tap + edge + dot})
    assert not reading.fields() and not reading.loose and not reading.unclear


# --- the next revision -------------------------------------------------------


def test_the_next_revision_prints_what_was_read_and_keeps_the_ink_that_was_not(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    margin = line((60, 580), (120, 590), K)  # a doodle under the tasks
    ink = {
        DAY: scribble(zone(planner, "day", "h09").rect, K)
        + scribble(zone(planner, "day", "h19").rect, K)
        + scribble(zone(planner, "day", "t1").rect, K)
        + margin,
    }
    reading = round_trip(tmp_path, planner, ink)
    assert len(reading.loose[DAY]) == 1
    texts = {f"{DAY}/h09": "Möte Addcent", f"{DAY}/t1": "Ring Stefan"}  # 19.00 was not readable
    after, path = workflow.finish(reading, texts, tmp_path / "las", TODAY)
    assert path.name == "Kalender r02.rmdoc"
    doc = pdf_of(path)
    page = {ref.key: n for n, ref in enumerate(after.layout.pages)}
    assert "09.00-10.00\nMöte Addcent" in doc[page[DAY]].get_text()  # printed plain
    assert "Ring Stefan" in doc[page[DAY]].get_text()
    assert "09.00 Möte Addcent" in doc[page[WEEK]].get_text()
    assert "0/1 klara" in doc[page[WEEK]].get_text()
    assert "09 Möte" in doc[page["2026-12"]].get_text()
    # On the tablet: the doodle and the unread row are still ink, the rest is print.
    kept = read_ink(path.read_bytes(), RM2).pages
    assert set(kept) == {page[DAY]} and len(kept[page[DAY]]) == 2
    again = read_planner(path.read_bytes())
    assert [f.id for f in again.fields()] == [f"{DAY}/h19"] and len(again.loose[DAY]) == 1
    saved = json.loads((tmp_path / "las" / workflow.READING).read_text("utf-8"))
    assert saved["skrivet"][0]["bild"] == f"skrivet-{DAY}.png"
    assert [f["text"] for f in saved["skrivet"][0]["falt"]] == ["Möte Addcent", "", "Ring Stefan"]
    cal = json.loads((tmp_path / "las" / workflow.CALENDAR).read_text("utf-8"))
    assert cal["bokningar"][0] == {
        "id": "b1", "dag": DAY, "start": "09.00", "slut": "10.00", "text": "Möte Addcent",
        "status": "bekräftad", "kalla": "platta", "externt_id": "",
    }  # fmt: skip
    assert (tmp_path / "las" / f"skrivet-{DAY}.png").is_file()


def test_writing_on_a_row_with_a_booking_is_a_booking_beside_it(tmp_path):
    planner = a_week(
        bookings=[Booking(id="b1", day=dt.date(2026, 12, 7), start=540, end=600, text="Möte")],
        counter=1,
    )
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    ink = {DAY: scribble(zone(planner, "day", "h09").rect, K) + length(planner, 540, 660, K)}
    reading = round_trip(tmp_path, planner, ink)
    after, used = apply(reading, {f"{DAY}/h09": "hos Addcent"}, TODAY)
    assert [(b.start, b.end, b.text) for b in after.bookings] == [
        (540, 600, "Möte"), (540, 660, "hos Addcent"),
    ]  # fmt: skip
    assert used == {f"{DAY}/h09", f"{DAY}/h09/span"}


def test_bookings_at_the_same_time_stand_side_by_side(tmp_path):
    assert side_by_side([(540, 600), (570, 630), (600, 660), (840, 900)]) == [
        (0, 2), (1, 2), (0, 2), (0, 1),
    ]  # fmt: skip
    day = dt.date(2026, 12, 7)
    planner = a_week(
        bookings=[
            Booking(id="b1", day=day, start=840, end=960, text="ARB Beslut"),
            Booking(id="b2", day=day, start=840, end=900, text="Säljmöte", status="tentative"),
            Booking(id="b3", day=day, start=900, end=930, text="Avstämning", status="declined"),
            Booking(id="b4", day=day, start=1020, end=1110, text="Middag"),
        ]
    )
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    frame = {s.id: pymupdf.Rect(s.rect) for s in planner.layout.shown[DAY]}
    rows = {z.id: z.rect for z in planner.layout.zones["day"]}
    assert frame["b1"].x1 <= frame["b2"].x0 and frame["b1"].x1 <= frame["b3"].x0  # two columns
    assert abs(frame["b1"].height - 2 * frame["b2"].height) < 3  # as tall as it is long
    assert frame["b4"].width > 1.9 * frame["b1"].width  # alone, it has the whole width
    assert not any(f.intersects(g) for f in frame.values() for g in frame.values() if f is not g)
    # The frames leave the rows free to write on, and only the unsettled have a box.
    assert all(f.x1 < rows["h14"][0] for f in frame.values())
    assert {s.id for s in planner.layout.confirm[DAY]} == {"b2", "b3"}


def test_a_question_mark_makes_a_booking_tentative_and_a_cross_in_its_frame_confirms_it(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    ink = {DAY: scribble(zone(planner, "day", "h10").rect, K)}
    reading = round_trip(tmp_path, planner, ink)
    after, _ = apply(reading, {f"{DAY}/h10": "? 10.30-11.30 Kundmöte"}, TODAY)
    assert [(b.start, b.end, b.text, b.status) for b in after.bookings] == [
        (630, 690, "Kundmöte", "tentative")
    ]
    workflow.build_revision(after, tmp_path / "layout2", RM2, seed=1)
    (box,) = after.layout.confirm[DAY]
    reading = round_trip(tmp_path, after, {DAY: cross(middle(box.rect), K, r=3.0)})
    assert reading.confirmed == [box.id] and not reading.unclear and not reading.fields()
    last, used = apply(reading, None, TODAY)
    assert last.bookings[0].status == "confirmed" and used == {f"{DAY}/{box.id}/ok"}
    workflow.build_revision(last, tmp_path / "layout3", RM2, seed=1)
    assert DAY not in last.layout.confirm  # confirmed: no box to cross


def test_revisions_go_to_the_folder_and_earlier_ones_are_put_away(tmp_path):
    via = FolderTransport(tmp_path / "tablet")
    planner = a_week()
    first, left = workflow.send(planner, workflow.build_revision(planner, tmp_path / "a", RM2), via)
    assert (first, left) == ("/rmink/Kalender/Kalender r01", [])
    assert embedded(via.get(first)).name == "Kalender"
    planner.revision = 2
    second, left = workflow.send(
        planner, workflow.build_revision(planner, tmp_path / "b", RM2), via
    )
    assert second == "/rmink/Kalender/Kalender r02" and left == []
    assert workflow.latest(via) == second
    assert [e.name for e in via.ls("/rmink/Kalender/Tidigare")] == ["Kalender r01"]
    with pytest.raises(workflow.PlannerError, match="Det finns ingen"):
        workflow.latest(via, "Annan")


def test_a_notebook_that_is_no_planner_says_so(tmp_path):
    from rmink.forms import catalog
    from rmink.forms import workflow as forms

    form = forms.build_revision(catalog.example(), tmp_path / "form", RM2, seed=1)
    with pytest.raises(ValueError, match="ingen kalender"):
        read_planner(form.read_bytes())
    with pytest.raises(ValueError, match="ingen kalender"):
        embedded(b"not a notebook")


def test_the_tall_rows_take_what_is_before_and_after_the_hours(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    ink = {
        DAY: scribble(zone(planner, "day", "tidig").rect, K)
        + scribble(zone(planner, "day", "sen").rect, K)
    }
    reading = round_trip(tmp_path, planner, ink)
    assert [f.label for f in reading.fields()] == ["00-07", "20-24"]
    texts = {f"{DAY}/tidig": "06.10 Flyg till Umeå", f"{DAY}/sen": "Bio med Anna"}
    after, path = workflow.finish(reading, texts, tmp_path / "las", TODAY)
    assert [(b.start, b.end, b.text, b.part) for b in after.bookings] == [
        (370, 430, "Flyg till Umeå", ""),
        (None, None, "Bio med Anna", "sen"),
    ]
    shown = {s.id: s.rect for s in after.layout.shown[DAY]}
    rows = {z.id: z.rect for z in after.layout.zones["day"]}
    assert rows["tidig"][1] < shown["b1"][1] < rows["tidig"][3]  # printed in the early row
    assert rows["sen"][1] < shown["b2"][1] < rows["sen"][3]  # and not under "Hela dagen"
    assert rows["tidig"][3] - rows["tidig"][1] > 1.8 * (rows["h07"][3] - rows["h07"][1])


def test_a_booking_for_the_whole_day_is_a_line_past_every_hour():
    def tall_bars(planner: Planner) -> list:
        doc = pymupdf.open(stream=build_pdf(planner, RM2), filetype="pdf")
        page = doc[[r.key for r in planner.layout.pages].index(DAY)]
        rows = {z.id: z.rect for z in planner.layout.zones["day"]}
        high = rows["sen"][3] - rows["tidig"][1]
        return [
            d["rect"] for d in page.get_drawings()
            if d.get("fill") and d["rect"].width < 5 and d["rect"].height > 0.95 * high
        ]  # fmt: skip

    whole = Booking(id="b1", day=dt.date(2026, 12, 7), text="I Helsingborg")
    timed = Booking(id="b2", day=dt.date(2026, 12, 7), start=540, end=600, text="Möte")
    assert len(tall_bars(a_week(bookings=[whole, timed]))) == 1
    assert not tall_bars(a_week(bookings=[timed]))


def test_a_one_that_starts_the_writing_beside_the_lane_is_no_length(tmp_path):
    planner = a_week(
        bookings=[Booking(id="b1", day=dt.date(2026, 12, 7), start=840, end=960, text="ARB")],
        counter=1,
    )
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    row = zone(planner, "day", "h14").rect
    one = line((row[0] + 1, row[1] + 4), (row[0] + 2, row[3] - 4), K)  # the "1" of "14.00"
    reading = round_trip(tmp_path, planner, {DAY: one + scribble(row, K)})
    assert not reading.spans and len(reading.written[f"{DAY}/h14"]) == 2


def test_a_start_and_an_end_in_the_text_go_before_a_line_in_the_lane(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    ink = {DAY: scribble(zone(planner, "day", "h14").rect, K) + length(planner, 840, 900, K)}
    reading = round_trip(tmp_path, planner, ink)
    assert reading.spans == {f"{DAY}/h14": (840, 900)}
    after, used = apply(reading, {f"{DAY}/h14": "14.00-14.30 Avstämning"}, TODAY)
    assert [(b.start, b.end, b.text) for b in after.bookings] == [(840, 870, "Avstämning")]
    assert f"{DAY}/h14/span" in used  # the line is read: it leaves the page


def test_a_start_alone_stands_and_the_line_ends_it_and_a_row_can_go_on_from_the_one_above(tmp_path):
    planner = a_week()
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    ink = {
        DAY: scribble(zone(planner, "day", "h15").rect, K)
        + scribble(zone(planner, "day", "h16").rect, K)
        + length(planner, 930, 1080, K)
    }
    reading = round_trip(tmp_path, planner, ink)
    assert reading.spans == {f"{DAY}/h15": (930, 1080)}
    texts = {f"{DAY}/h15": "15.00 Konsert Riddarholmen", f"{DAY}/h16": "-"}
    after, used = apply(reading, texts, TODAY)
    assert [(b.start, b.end, b.text) for b in after.bookings] == [
        (900, 1080, "Konsert Riddarholmen")
    ]
    assert f"{DAY}/h16" in used  # the second row's ink leaves the page with the first's


def test_a_big_cross_in_the_small_box_and_a_slanting_line_are_read_as_on_the_tablet(tmp_path):
    day = dt.date(2026, 12, 7)
    planner = a_week(
        bookings=[
            Booking(id="b1", day=day, start=720, end=780, text="Lunch", status="tentative"),
            Booking(id="b2", day=day, start=1020, end=1110, text="Middag"),
        ]
    )
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    (box,) = planner.layout.confirm[DAY]
    x0, y0, x1, y1 = next(s.rect for s in planner.layout.shown[DAY] if s.id == "b2")
    # A cross as wide as the box, and a line that drops 11 pt on its way through the frame.
    ink = {
        DAY: cross(middle(box.rect), K, r=5.0)
        + line((x0, (y0 + y1) / 2 - 5), (x1 + 18, (y0 + y1) / 2 + 6), K)
    }
    reading = round_trip(tmp_path, planner, ink)
    assert reading.confirmed == ["b1"] and reading.struck == ["b2"] and not reading.unclear
    after, _ = apply(reading, None, TODAY)
    assert [(b.id, b.status) for b in after.bookings] == [("b1", "confirmed"), ("b2", "declined")]
    kept = workflow.finish(reading, None, tmp_path / "las", TODAY)[1]
    assert not read_ink(kept.read_bytes(), RM2).pages  # the marks became print


# --- another calendar --------------------------------------------------------


def test_events_from_another_calendar_are_booked_changed_and_removed(tmp_path):
    planner = a_week()
    events = {
        "source": "google", "from": "2026-12-07", "to": "2026-12-13",
        "events": [
            {"id": "a", "summary": "STD UP", "start": {"dateTime": "2026-12-07T08:30:00Z"},
             "end": {"dateTime": "2026-12-07T09:30:00Z"},
             "attendees": [{"self": True, "responseStatus": "needsAction"}]},
            {"id": "b", "text": "Kundmöte", "start": "2026-12-07T10:00:00+01:00",
             "end": "2026-12-07T11:00:00+01:00", "status": "declined"},
            {"id": "c", "summary": "Mässa", "start": {"date": "2026-12-08"},
             "end": {"date": "2026-12-10"}},
            {"id": "d", "summary": "Struken", "status": "cancelled",
             "start": {"date": "2026-12-08"}},
            {"id": "e", "summary": "Januari", "start": {"date": "2027-01-08"}},
            {"summary": "Utan id", "start": {"date": "2026-12-08"}},
        ],
    }  # fmt: skip
    workflow.build_revision(planner, tmp_path / "layout", RM2, seed=1)
    reading = round_trip(tmp_path, planner, {DAY: scribble(zone(planner, "day", "h13").rect, K)})
    after, path = workflow.finish(
        reading, {f"{DAY}/h13": "Lunch"}, tmp_path / "las", TODAY, events=events
    )
    taken = reading.taken
    assert (taken.new, taken.outside, len(taken.skipped)) == (4, 1, 1)
    by = {b.external_id: b for b in after.bookings if b.source == "google"}
    assert (by["a"].start, by["a"].end, by["a"].status) == (570, 630, "tentative")  # Swedish time
    assert by["b"].status == "declined"
    assert {by[k].day.day for k in ("c/2026-12-08", "c/2026-12-09")} == {8, 9}
    assert by["c/2026-12-08"].start is None
    assert (
        "STD UP"
        in pdf_of(path)[
            next(n for n, ref in enumerate(after.layout.pages) if ref.key == DAY)
        ].get_text()
    )

    # The next time: one moved and accepted, one gone, what the pen wrote untouched.
    events["events"] = [
        {"id": "a", "summary": "STD UP", "start": {"dateTime": "2026-12-07T09:00:00+01:00"},
         "end": {"dateTime": "2026-12-07T09:30:00+01:00"},
         "attendees": [{"self": True, "responseStatus": "accepted"}]},
        events["events"][2],
    ]  # fmt: skip
    reading = round_trip(tmp_path, after, {})
    last, _ = workflow.finish(reading, None, tmp_path / "las2", TODAY, events=events)
    taken = reading.taken
    assert (taken.new, taken.changed, taken.same, taken.removed) == (0, 1, 2, 1)
    a = next(b for b in last.bookings if b.external_id == "a")
    assert (a.id, a.start, a.end, a.status) == (by["a"].id, 540, 570, "confirmed")
    assert [b.text for b in last.bookings if b.source == "platta"] == ["Lunch"]
    saved = json.loads((tmp_path / "las2" / "kalender.json").read_text("utf-8"))
    assert {b["kalla"] for b in saved["bokningar"]} == {"google", "platta"}


def test_bookings_written_on_the_tablet_are_listed_for_a_calendar_until_they_are_linked(tmp_path):
    planner = a_week(
        bookings=[
            Booking(id="b1", day=dt.date(2026, 12, 7), start=540, end=630, text="Möte"),
            Booking(id="b2", day=dt.date(2026, 12, 8), text="Resdag", status="tentative"),
            Booking(id="b3", day=dt.date(2026, 12, 8), start=600, end=660, text="Nej",
                    status="declined"),
            Booking(id="b4", day=dt.date(2026, 12, 9), start=600, end=660, text="Bowling",
                    source="google", external_id="x"),
        ],
        counter=4,
    )  # fmt: skip
    reading = round_trip(tmp_path, planner, {})
    workflow.finish(reading, None, tmp_path / "las", TODAY)
    waiting = json.loads((tmp_path / "las" / workflow.OUTGOING).read_text("utf-8"))
    assert waiting == [
        {"booking": "b1", "summary": "Möte", "all_day": False,
         "start": "2026-12-07T09:00:00", "end": "2026-12-07T10:30:00"},
        {"booking": "b2", "summary": "? Resdag", "all_day": True,
         "start": "2026-12-08", "end": "2026-12-09"},
    ]  # fmt: skip
    # Made there: the same reading again with the ids, and the calendar's own answer after.
    events = {"source": "google", "from": "2026-12-07", "to": "2026-12-13", "events": [
        {"id": "g1", "summary": "Möte", "start": {"dateTime": "2026-12-07T09:00:00+01:00"},
         "end": {"dateTime": "2026-12-07T10:30:00+01:00"}},
        {"id": "x", "summary": "Bowling", "start": {"dateTime": "2026-12-09T10:00:00+01:00"},
         "end": {"dateTime": "2026-12-09T11:00:00+01:00"}},
    ]}  # fmt: skip
    after, _ = workflow.finish(
        reading, None, tmp_path / "las", TODAY, events=events, linked={"ids": {"b1": "g1"}}
    )
    assert (reading.taken.new, reading.taken.same) == (0, 2)  # no second "Möte"
    assert [b.id for b in after.bookings] == ["b1", "b2", "b3", "b4"]
    left = json.loads((tmp_path / "las" / workflow.OUTGOING).read_text("utf-8"))
    assert [w["booking"] for w in left] == ["b2"]
    with pytest.raises(workflow.PlannerError):
        workflow.finish(reading, None, tmp_path / "las", TODAY, linked={"ids": {"b9": "g"}})


def test_a_linked_booking_stays_until_the_calendar_has_shown_it_once():
    planner = a_week(
        bookings=[Booking(id="b1", day=dt.date(2026, 12, 7), start=540, end=600, text="Möte")],
        counter=1,
    )
    sync.link(planner, {"b1": "g1"})
    feed = {"source": "google", "from": "2026-12-07", "to": "2026-12-13", "events": []}
    behind = sync.merge(planner, feed)  # the feed has not caught up
    assert (behind.removed, behind.unseen, len(planner.bookings)) == (0, 1, 1)
    shown = {**feed, "events": [{"id": "g1", "text": "Möte", "start": "2026-12-07T09:00:00",
                                 "end": "2026-12-07T10:00:00"}]}  # fmt: skip
    assert (sync.merge(planner, shown).same, planner.bookings[0].unseen) == (1, False)
    assert sync.merge(planner, feed).removed == 1  # removed there after: removed here
    assert planner.bookings == []


FEED = """BEGIN:VCALENDAR
X-WR-CALNAME:me@example.com
BEGIN:VEVENT
DTSTART;TZID=Europe/Stockholm:20240903T181500
DTEND;TZID=Europe/Stockholm:20240903T201500
RRULE:FREQ=WEEKLY;BYDAY=TU
EXDATE;TZID=Europe/Stockholm:20261215T181500
UID:bowl@google.com
SUMMARY:Bowling
END:VEVENT
BEGIN:VEVENT
DTSTART;TZID=Europe/Stockholm:20261223T190000
DTEND;TZID=Europe/Stockholm:20261223T210000
RECURRENCE-ID;TZID=Europe/Stockholm:20261222T181500
UID:bowl@google.com
SUMMARY:Bowling, flyttad
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:20261210
DTEND;VALUE=DATE:20261212
UID:conf@google.com
SUMMARY:Anne konferens
END:VEVENT
BEGIN:VEVENT
DTSTART:20261209T071500Z
DTEND:20261209T090000Z
UID:last@google.com
SUMMARY:Sista dag\\, RB och en lång rubrik som viks över
  två rader
ATTENDEE;PARTSTAT=NEEDS-ACTION;CN=x:mailto:me@example.com
END:VEVENT
BEGIN:VEVENT
DTSTART;TZID=Europe/Stockholm:20260105T100000
DTEND;TZID=Europe/Stockholm:20260105T110000
RRULE:FREQ=MONTHLY;BYDAY=2MO;UNTIL=20261231T000000Z
UID:month@google.com
SUMMARY:Månadsmöte
END:VEVENT
BEGIN:VEVENT
DTSTART:20261211T100000Z
RRULE:FREQ=HOURLY
UID:odd@google.com
SUMMARY:Varje timme
END:VEVENT
BEGIN:VEVENT
DTSTART:20261211T100000Z
STATUS:CANCELLED
UID:gone@google.com
SUMMARY:Inställd
END:VEVENT
END:VCALENDAR"""


def test_an_ical_feed_gives_each_time_of_a_repeating_event_with_the_id_google_gives_it():
    from rmink.planner import ics

    found = ics.events(FEED, dt.date(2026, 12, 7), dt.date(2026, 12, 27))
    got = [(e["id"], e["start"], e.get("end"), e["status"]) for e in found["events"]]
    assert got == [
        ("bowl_20261208T171500Z", "2026-12-08T18:15:00", "2026-12-08T20:15:00", "confirmed"),
        ("last", "2026-12-09T08:15:00", "2026-12-09T10:00:00", "tentative"),
        ("conf", "2026-12-10", "2026-12-12", "confirmed"),
        ("month_20261214T090000Z", "2026-12-14T10:00:00", "2026-12-14T11:00:00", "confirmed"),
        # 15 Dec is left out; 22 Dec is moved to the day after
        ("bowl_20261222T171500Z", "2026-12-23T19:00:00", "2026-12-23T21:00:00", "confirmed"),
    ]
    assert found["events"][1]["text"] == "Sista dag, RB och en lång rubrik som viks över två rader"
    assert found["skipped"] == ["Varje timme: regeln FREQ=HOURLY läses inte"]


def test_the_web_page_reads_the_tablet_takes_in_the_feeds_and_sends_the_next_revision(
    tmp_path, monkeypatch
):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from rmink.planner import hand
    from rmink.web import calendar
    from rmink.web.app import Limits, create_app

    monkeypatch.setenv("RMINK_ROUNDS_SECRET", "s3cret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("RMINK_CLOUD_TOKEN", "tok.en-1")
    monkeypatch.setenv("RMINK_CALENDAR_ICAL", "google=https://example.com/a.ics http://no/b.ics")
    planner = a_week()
    path = workflow.build_revision(planner, tmp_path / "r1", RM2, seed=1)
    ink = {DAY: scribble(zone(planner, "day", "h13").rect, K)}
    shelf = FolderTransport(tmp_path / "platta")
    workflow.make_folders(shelf, workflow.FOLDER)
    written = tmp_path / "Kalender r01.rmdoc"
    written.write_bytes(notebook(path, planner, ink, RM2))
    shelf.put(written, folder=workflow.FOLDER, name="Kalender r01")
    monkeypatch.setattr(workflow, "way", lambda via: shelf)
    monkeypatch.setattr(hand, "read_pages", lambda reading: ({f"{DAY}/h13": "Lunsch"}, 0.01))
    asked = []
    monkeypatch.setattr(calendar, "_fetch", lambda url: asked.append(url) or FEED)

    client = TestClient(create_app(Limits(2_000_000, 3, 5, 60, 1)))
    assert client.get("/kalender").status_code == 200
    assert client.post("/api/calendar/read").status_code == 401
    auth = {"X-Rmink-Secret": "s3cret"}
    read = client.post("/api/calendar/read", headers=auth).json()
    assert (read["revision"], read["feeds"]) == (1, ["google"])
    assert read["pages"][0]["fields"] == [{"id": f"{DAY}/h13", "label": "13.00", "text": "Lunsch"}]
    assert "example.com" not in json.dumps(read)  # an address never reaches the page

    stale = client.post("/api/calendar/save", headers=auth, json={"revision": 3, "texts": {}})
    assert stale.status_code == 422
    saved = client.post(
        "/api/calendar/save", headers=auth,
        json={"revision": 1, "texts": {f"{DAY}/h13": "Lunch"}},
    ).json()  # fmt: skip
    assert asked == ["https://example.com/a.ics"]
    assert saved["sent_as"] == "/rmink/Kalender/Kalender r02"
    assert saved["taken"][0] | {"skipped": []} == {
        "source": "google", "new": 4, "changed": 0, "removed": 0, "same": 0, "unseen": 0,
        "skipped": [],
    }  # fmt: skip
    assert [w["summary"] for w in saved["waiting"]] == ["Lunch"]
    after = embedded(shelf.get("/rmink/Kalender/Kalender r02"))
    assert {b.text for b in after.bookings} >= {"Lunch", "Bowling", "Anne konferens"}
