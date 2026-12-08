"""The Hegwaldr logo on the pages rmink makes."""

from __future__ import annotations

import pymupdf
import test_workbook as tw

from rmink import brand
from rmink.devices import get_device
from rmink.forms import catalog
from rmink.forms.build import build_pdf as form_pdf
from rmink.workbook.build import build_pdf as workbook_pdf
from rmink.workbook.model import Workbook

RM2 = get_device("rm2")


def test_the_logo_is_vector_art_in_the_colour_asked_for():
    doc = pymupdf.open()
    page = doc.new_page(width=200, height=200)
    rect = brand.stamp(page, 190, 10, 43, "mark", color=brand.SEA, align="right")
    assert rect == pymupdf.Rect(160, 10, 190, 53)  # 60 x 86, to the left of x
    assert page.get_images() == []
    fills = {tuple(round(c, 2) for c in d["fill"]) for d in page.get_drawings() if d.get("fill")}
    assert fills == {tuple(round(c, 2) for c in brand.SEA)}
    assert all(d["rect"] in rect + (-1, -1, 1, 1) for d in page.get_drawings())


def test_the_signature_is_one_line_with_the_words_before_the_logo():
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=200)
    rect = brand.signed(page, 290, 20, 16, align="right")
    assert page.get_text().split() == ["rmink", "av"]
    (words,) = [pymupdf.Rect(b[:4]) for b in page.get_text("blocks")]
    logo = pymupdf.Rect()
    for d in page.get_drawings():
        logo |= d["rect"]
    assert rect.x1 == 290 and rect.height == 16
    assert words.x1 < logo.x0  # the words, then the logo
    assert rect.y0 <= logo.y0 and logo.y1 <= rect.y1 and words.y0 < logo.y1 and words.y1 > logo.y0


def test_a_workbook_has_the_whole_logo_on_its_cover_and_the_shield_below_the_margin():
    wb = Workbook.model_validate({**tw.WORKBOOK, "layout": 2})
    doc = pymupdf.open(stream=workbook_pdf(wb, RM2))
    assert "rmink av" in doc[0].get_text()
    h, margin = doc[0].rect.height, 22
    for page in doc.pages(1):
        drawn = [d["rect"] for d in page.get_drawings() if d["rect"].y0 > h - margin]
        assert drawn and all(r.y1 < h - 4 and r.height <= brand.MINI for r in drawn)
        assert "rmink av" not in page.get_text()


def test_the_forms_in_the_konsult_folder_carry_no_logo():
    # They are a consultancy's material (ai-doctor, a client's interview), not rmink's own.
    for form in (catalog.catalogue(), catalog.example()):
        doc = pymupdf.open(stream=form_pdf(form, RM2))
        assert all(page.get_xobjects() == [] for page in doc)
        assert all("rmink av" not in page.get_text() for page in doc)


def test_the_shield_in_pen_strokes_stays_in_its_box():
    paths = brand.mark_paths((100, 200), 56)
    for p in paths:
        assert p[:, 0].min() >= 100 - 0.01 and p[:, 0].max() <= 100 + brand.width("mark", 56) + 0.01
        assert p[:, 1].min() >= 200 and p[:, 1].max() <= 256
