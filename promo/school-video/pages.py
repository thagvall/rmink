"""The real workbook pages for the skola video, as rmink prints them.

Usage (from the repo root, with the project venv):
  python promo/school-video/pages.py     # → promo/out/skola/*.png and pages.json

Workbooks built with rmink.workbook itself, the way a round leaves them:
  stav   "Stavning åk 3", a test with the three kinds of question: one choice
         (single), all that apply (multi) and written answers (text).
         r01 empty, r02 marked with everything right
  fel    the same test with one written answer wrong: r02 with "Fel" and the comment
  karta  "Sveriges landskap åk 4": questions with rmink's own maps of Sweden
  brak, glos   a page each of maths (written answers) and English (one choice)
Each page is rendered in grey, as an rm2 shows it; a page with a solution also as
<name>-facit.png, with the ink of the hidden "Facit" layer drawn on. pages.json
holds where the boxes lie (pt), so the video can write and cross in them.
"""

import copy
import json
from pathlib import Path

import pymupdf

from rmink.devices import get_device
from rmink.workbook.agent import grade_choice
from rmink.workbook.build import build_pdf, solution_strokes
from rmink.workbook.model import LAYOUT, AnswerField, Choice, MapFigure, Section, Workbook
from rmink.workbook.workflow import revision_title, workbook_folder

OUT = Path(__file__).resolve().parent.parent / "out" / "skola"
DEVICE = get_device("rm2")
DATE = "2026-12-10"


def book(name: str, group: str, mode: str, intro: str, *sections: Section) -> Workbook:
    return Workbook(name=name, title=name, mode=mode, layout=LAYOUT, intro=intro, area="Skola" if group else "",
                    group=group, sections=list(sections), date=DATE)  # fmt: skip


def one(id: str, prompt: str, *choices: tuple[str, bool, str], kind: str = "single", figure=None) -> AnswerField:
    return AnswerField(id=id, kind=kind, prompt=prompt, figure=figure,
                       choices=[Choice(text=t, correct=c, why=w) for t, c, w in choices])  # fmt: skip


def stavning() -> Workbook:
    return book(
        "Stavning åk 3", "Svenska/Stavning", "test",
        "Prov i dubbelteckning. Kryssa i rutorna och skriv svaren på raderna.",
        Section(id="s1", title="Dubbelteckning",
                text="Efter kort vokal skrivs konsonanten två gånger: katt. Efter lång vokal skrivs den en gång: tak.",
                fields=[
                    one("q1", "Det är varmt ute och glassbilen tutar. Vilket ord passar? Jag vill ha en ... med jordgubbssmak.",
                        ("glas", False, "Ett glas dricker man ur: långt a, ett s."), ("glass", True, "Kort a, två s.")),
                    one("q2", "Vilka ord har kort vokal och dubbel konsonant?",
                        ("boll", True, "Kort o, två l."), ("sol", False, "Långt o, ett l."),
                        ("hatt", True, "Kort a, två t."), ("mat", False, "Långt a, ett t."), kind="multi"),
                    AnswerField(id="q3", lines=2, solution="katt - kort a, två t",
                                prompt="Mormors nya husdjur spinner i soffan. Ett djur som säger mjau: en k _ _ _."),
                    AnswerField(id="q4", lines=2, solution="tak - långt a, ett k",
                                prompt="Det öser ner, men inne är det torrt. Det skyddar huset mot regn: ett t _ _."),
                ]),
    )  # fmt: skip


def karta() -> Workbook:
    return book(
        "Sveriges landskap åk 4", "", "practice",
        "Landskapen i Götaland och Svealand. Titta på kartan och svara.",
        Section(id="s1", title="Götaland",
                text="Götaland är den sydligaste landsdelen. Kartan visar landskapen där.",
                fields=[
                    one("q1", "Vilket landskap är grått på kartan?",
                        ("Skåne", False, "Skåne ligger längst i söder."), ("Småland", True, "Småland ligger mitt i Götaland."),
                        ("Halland", False, "Halland ligger vid västkusten."),
                        figure=MapFigure(view=["Götaland"], highlight=["Småland"], lakes=["Vänern", "Vättern"], height=240)),
                    AnswerField(id="q2", lines=2, solution="Gotland",
                                prompt="Vilken ö är grå på kartan? Skriv namnet.",
                                figure=MapFigure(view=["Götaland"], highlight=["Gotland"], lakes=["Vänern", "Vättern"], height=200)),
                ]),
    )  # fmt: skip


def subjects() -> dict[str, Workbook]:
    brak = book("Bråk åk 5", "Matematik/Bråk och division", "practice", "",
                Section(id="s1", title="Förlänga och förkorta", text="Dela täljare och nämnare med samma tal, så långt det går.",
                        fields=[AnswerField(id=f"q{i}", lines=2, prompt=p, solution=s) for i, (p, s) in enumerate(
                            [("Förkorta så långt det går: 6/8", "3/4"), ("Förkorta så långt det går: 10/15", "2/3"),
                             ("Förläng 1/2 till fjärdedelar.", "2/4")], 1)]))  # fmt: skip
    glos = book("Glosor åk 3", "Engelska/Glosor", "practice", "",
                Section(id="s1", title="Animals and food", text="Vad heter ordet på engelska? Kryssa i rätt ruta.",
                        fields=[
                            one("q1", "Vad heter häst på engelska?", ("house", False, "House betyder hus."),
                                ("horse", True, "Horse betyder häst."), ("mouse", False, "Mouse betyder mus.")),
                            one("q2", "Vad heter mjölk på engelska?", ("milk", True, "Milk betyder mjölk."),
                                ("meat", False, "Meat betyder kött."), ("bread", False, "Bread betyder bröd.")),
                            one("q3", "Vilka är djur?", ("cat", True, "Cat betyder katt."), ("cheese", False, "Cheese betyder ost."),
                                ("bird", True, "Bird betyder fågel."), kind="multi"),
                        ]))  # fmt: skip
    return {"brak": brak, "glos": glos}


def render(wb: Workbook, tag: str, info: dict, find: dict[str, str] | None = None) -> None:
    pdf = build_pdf(wb, DEVICE)
    facit = solution_strokes(wb, DEVICE)
    k = 72 / DEVICE.dpi
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    found = {}
    for i, page in enumerate(doc):
        for key, text in (find or {}).items():  # where a printed text lies, for the notes
            if hits := page.search_for(text):
                found[key] = {"page": i + 1, "rect": list(hits[0])}
        page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).save(OUT / f"{tag}-p{i + 1}.png")
        if facit.get(i):
            for s in facit[i]:  # on an rm2 the layer's ink is black
                pts = [(float(x) * k, float(y) * k) for x, y in s.points]
                page.draw_polyline(pts, color=(0.1, 0.1, 0.1), width=max(s.width * k, 0.7), closePath=False)
            page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY).save(OUT / f"{tag}-p{i + 1}-facit.png")
    info["size"] = [doc[0].rect.width, doc[0].rect.height]
    got, total = wb.score()
    info[tag] = {
        "pages": doc.page_count,
        "title": revision_title(wb),
        "folder": workbook_folder(wb),
        "score": [got, total],
        "found": found,
        "fields": {f.id: {"page": f.page + 1, "rect": f.rect, "solution": f.solution_rect,
                          "choices": [c.rect for c in f.choices],
                          "figure": f.figure.rect if f.figure else None} for f in wb.fields()},
    }  # fmt: skip


def mark(wb: Workbook, answers: dict[str, tuple[str, str, str]]) -> Workbook:
    """The next revision as a round writes it: crosses drawn in, answers as text,
    each with its verdict."""
    wb = copy.deepcopy(wb)
    wb.revision += 1
    for f in wb.fields():
        if f.is_choice():
            grade_choice(f, [i for i, c in enumerate(f.choices) if c.correct], wb.mode)
            continue
        f.answer, f.verdict, f.comment = answers[f.id]
        f.awarded = float(f.points) if f.verdict == "correct" else 0.0
    return wb


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    info: dict = {}
    stav = stavning()
    render(stav, "stav-r01", info)
    right = {"q3": ("katt", "correct", ""), "q4": ("tak", "correct", "")}
    render(mark(stav, right), "stav-r02", info, {"score": "4 av 4 poäng (100 %)"})
    wrong = right | {"q4": ("takk", "wrong", "Långt a: bara ett k, tak.")}
    render(mark(stav, wrong), "fel-r02", info, {"svar": "Svar: takk", "comment": "Fel 0/1 p - Långt a: bara ett k, tak."})
    render(karta(), "karta-r01", info)
    for tag, wb in subjects().items():
        render(wb, f"{tag}-r01", info)
    (OUT / "pages.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print(OUT)


if __name__ == "__main__":
    main()
