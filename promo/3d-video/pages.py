"""What the 3D film stands on: rmink's own pages, and the shapes that rise out of them.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=~/rmink-karta/src .venv/bin/python promo/3d-video/pages.py

Writes promo/out/3d/: a PNG for each page (1404 x 1872, as the tablet shows it) and data.json
with shapes in pixels of those pages: the houses round Kungsholmsgatan with their heights
from OpenStreetMap, the ways the answer gives, the bars of the binder, the boxes of the
architecture model. Everything is read from rmink's output; nothing is asked of the web.
Needs the pages of the other films (promo/README.md) and the worktrees karta and konst.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC, OUT = ROOT / "promo" / "out", ROOT / "promo" / "out" / "3d"
W, H = 1404, 1872


def module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def save(im: Image.Image, name: str) -> None:
    im = im.convert("RGB")
    im = im.crop((0, 0, im.width, min(im.height, round(im.width * 4 / 3))))
    im.resize((W, H), Image.LANCZOS).save(OUT / f"{name}.png")


def pdf_page(page: pymupdf.Page, name: str) -> float:
    """The page as a picture; returns pixels a point."""
    k = W / page.rect.width
    pm = page.get_pixmap(matrix=pymupdf.Matrix(2 * k, 2 * k))
    save(Image.frombytes("RGB", (pm.width, pm.height), pm.samples), name)
    return k


def face() -> dict:
    """The portrait (out/face.jpg, promo/make_face.py) as rmink draws it, in every style."""
    from rmink.api import style_previews
    from rmink.options import ConvertOptions, Shading

    Image.open(SRC / "face.jpg").convert("RGB").save(OUT / "photo.jpg", quality=93)
    names = {"none": "kontur", "stipple": "prickar", "halftone": "raster", "hatch": "skraffering", "crosshatch": "korsskraffering", "pencil": "blyerts"}
    got = {p.style: p for p in style_previews(SRC / "face.jpg", ConvertOptions(device="rm2"))}
    for style, p in got.items():
        save(p.image, f"face-{names[style.value]}")
    a = np.asarray(Image.open(OUT / "face-kontur.png").convert("L"))
    ys, xs = np.nonzero(a < 150)
    pick = np.random.default_rng(4).choice(len(xs), 14000)
    return {"strokes": got[Shading.none].strokes, "ink": [[int(xs[i]), int(ys[i])] for i in pick]}


def formats() -> None:
    """What else can be the input: two pages of a PDF, a PNG picture and an SVG logo, lying beside the photo."""
    from playwright.sync_api import sync_playwright

    book = pymupdf.open(SRC / "larobok" / "Läsa en ritning.pdf")     # promo/larobok/bygg.py
    for i, n in enumerate((5, 2)):
        pdf_page(book[n], f"in-pdf-{i}")
    logo, scene = ROOT / "promo/brand/hegwaldr-lockup-color.svg", ROOT / "deploy/vercel/public/scenes/bygg.svg"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1100, "height": 825})
        for name, f, width, height in (("in-svg", logo, "780px", "auto"), ("in-png", scene, "1100px", "825px")):
            page.set_content(f"<style>body{{margin:0;height:825px;background:#fff;display:grid;place-items:center}}svg{{width:{width};height:{height}}}</style>{f.read_text()}")
            page.screenshot(path=str(OUT / f"{name}.png"))
        browser.close()


ART = {  # one drawing of each: the book, the page
    "ansikte": [("Prov Människan r01", i) for i in (25, 30, 53, 69, 81, 84, 87, 90)],
}  # fmt: skip
AREAS = [  # one subject of each area, in four of its ready-made angles
    ("Huvud", "Huvudet r01", (12, 13, 14, 15)), ("Kroppar", "Rörelser 2 r01", (55, 56, 57, 58)), ("Händer", "Kroppen r01", (66, 67, 68, 69)), ("Rörelser", "Rörelser 2 r01", (148, 149, 150, 151)),
    ("Människor", "Prov Människan r01", (24, 25, 26, 27)), ("Djur", "Djur r01", (29, 30, 31, 32)), ("Fåglar", "Fåglar r01", (161, 162, 163, 164)), ("Blommor", "Blommor och växter r01", (57, 58, 59, 60)),
]  # fmt: skip


def konst() -> dict:
    """The art books of the branch konst: the head's 25 views, the one that opens, faces and other subjects."""
    books = ROOT.parent / "rmink-konst" / "output"
    head = pymupdf.open(books / "Huvudet r01.pdf")
    k = pdf_page(head[1], "huvud-vinklar")
    pdf_page(head[13], "huvud")

    def drawing(book: str, page: int) -> Image.Image:
        pm = pymupdf.open(books / f"{book}.pdf")[page].get_pixmap(dpi=220, clip=pymupdf.Rect(40, 48, 411, 440))
        im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
        return im.crop(im.convert("L").point(lambda v: 255 if v < 245 else 0).getbbox())

    areas = []
    for n, (area, book, views) in enumerate(AREAS):
        ims = [drawing(book, v) for v in views]
        if area == "Blommor":   # the flower itself, not the whole stalk
            ims = [im.crop((0, 0, im.width, round(im.height * 0.42))) for im in ims]
        k4 = min(940 / max(im.width for im in ims), 600 / max(im.height for im in ims))   # one scale, so that it turns in place
        angles = [re.search(r"Vridning (\d+)", pymupdf.open(books / f"{book}.pdf")[v].get_text())[1] for v in views]
        for i, im in enumerate(ims):
            im = im.resize((round(im.width * k4), round(im.height * k4)), Image.LANCZOS)
            im = im.point(lambda v: max(0, round(255 - (255 - v) * 1.8)))
            card = Image.new("RGB", (1000, 640), "white")
            card.paste(im, ((1000 - im.width) // 2, (640 - im.height) // 2))
            card.save(OUT / f"omrade-{n}-{i}.png")
        areas.append({"namn": area, "vinklar": angles})
    for name, views in ART.items():
        for n, (book, page) in enumerate(views):
            im = drawing(book, page)
            im.thumbnail((580, 730), Image.LANCZOS)
            im = im.point(lambda v: max(0, round(255 - (255 - v) * 1.7)))   # small cards: thin lines need more black
            card = Image.new("RGB", (640, 800), "white")
            card.paste(im, ((640 - im.width) // 2, (800 - im.height) // 2))
            card.save(OUT / f"{name}-{n}.png")
    cells = [q["from"] for q in head[1].get_links() if q["from"].width > 60 and q["from"].height > 60]
    return {"omraden": areas, "vinklar": [[round(v * k) for v in q] for q in cells]}


LAXA = [  # Alva's homework, the one of the film Läxan: question, first answer, facit, lines
    ("1. 7 · 8 = ?", "56", "56", 1),
    ("2. 36 : 4 = ?", "9", "9", 1),
    ("3. Tre paket pennor med 6 i varje. Hur många pennor blir det?", "18", "18", 1),
    ("4. Elias har 24 kr och köper 3 glassar för 7 kr styck. Hur mycket har han kvar?", "17 kr", "3 · 7 = 21 kr\n24 - 21 = 3\nSvar: 3 kr", 2),
]  # fmt: skip


def skola() -> dict:
    """Alva's page from rmink's own workbook builder: blank, marked, and marked again when
    she has put the fourth right. Only the calculation gets its facit here."""
    from rmink.devices import get_device
    from rmink.workbook.build import build_pdf, solution_strokes
    from rmink.workbook.model import Workbook

    rm2 = get_device("rm2")

    def page(name: str, last: str = "", graded: bool = False) -> Workbook:
        fields = []
        for n, (q, a, facit, lines) in enumerate(LAXA, 1):
            f = {"id": f"s1f{n}", "prompt": q, "lines": lines, "solution": facit if n == 4 else ""}
            if graded:
                right = n < 4 or last == "3 kr"
                f |= {"answer": last if n == 4 else a, "verdict": "correct" if right else "wrong", "awarded": 1.0 if right else 0.0}
            fields.append(f)
        wb = Workbook.model_validate({"name": "Läxa vecka 45", "sections": [{"id": "s1", "title": "Gånger och delat", "fields": fields}]})
        doc = pymupdf.open(stream=build_pdf(wb, rm2))
        assert len({f.page for f in wb.fields()}) == 1, "the homework must fit on one page"
        pdf_page(doc[wb.fields()[0].page], name)
        return wb

    page("laxa-blank")
    page("laxa-right", "3 kr", True)
    wb = page("laxa-marked", "17 kr", True)
    k = W / rm2.width
    strokes = [st for page_strokes in solution_strokes(wb, rm2).values() for st in page_strokes]
    box = [v * rm2.dpi / 72 for v in wb.field("s1f4").rect]
    layer = Image.new("RGBA", (W * 2, H * 2), (255, 255, 255, 0))
    draw = ImageDraw.Draw(layer)
    for st in strokes:
        if float(st.points[:, 1].min()) > box[3]:   # the fourth's
            draw.line([(float(x) * k * 2, float(y) * k * 2) for x, y in st.points], fill=(255, 255, 255, 255), width=8, joint="curve")
    layer.resize((W, H), Image.LANCZOS).save(OUT / "laxa-layer.png")
    return {f.id: [round(v * W / 447.292, 1) for v in f.rect] for f in wb.fields()}


YEAR4 = ["Sveriges landskap", "Städer på kartan", "Multiplikationstabellerna", "Gånger och delat", "Bråk av ett antal", "Omkrets", "Verb och tempus", "Väder på engelska"]
OLAND = {  # the riddle of the workbook about Sweden's 25 landskap
    "id": "s1f1", "kind": "single", "prompt": "Gåta: Jag är grå på kartan, lång och smal som en pinne, ligger tätt intill kusten och har en lång bro till Kalmar. Vem är jag?",
    "choices": [{"text": t, "correct": t == "Öland"} for t in ("Gotland", "Öland", "Bohuslän", "Blekinge")],
    "figure": {"view": ["Götaland"], "highlight": ["Öland"], "pins": ["Kalmar"], "lakes": ["Vänern", "Vättern", "Mälaren"], "height": 225.0},
}  # fmt: skip


def school(rm2, rows) -> dict:
    """A workbook for year 4: its contents, a riddle with a map, and Sweden to fill in, with
    every landskap's shape and the hidden answer layer. Built by rmink's own workbook code."""
    from rmink.workbook import maps
    from rmink.workbook.build import build_pdf, solution_strokes
    from rmink.workbook.model import Workbook

    sections = [{"id": f"s{i}", "title": t, "fields": [OLAND if i == 1 else {"id": f"s{i}f1", "prompt": "?"}]} for i, t in enumerate(YEAR4, 1)]
    wb = Workbook.model_validate({"name": "Årskurs 4", "sections": sections, "map_summary": True})
    doc = pymupdf.open(stream=build_pdf(wb, rm2))
    k = pdf_page(doc[0], "innehall-skola")
    f = wb.field("s1f1")
    pdf_page(doc[f.page], "geo-fraga")
    pdf_page(doc[wb.map_page], "geo-karta")
    q, layer = W / rm2.width * 2, Image.new("RGBA", (W * 2, H * 2), (255, 255, 255, 0))
    draw = ImageDraw.Draw(layer)
    for st in solution_strokes(wb, rm2)[wb.map_page]:
        draw.line([(float(x) * q, float(y) * q) for x, y in st.points], fill=(255, 255, 255, 255), width=6, joint="curve")
    layer.resize((W, H), Image.LANCZOS).save(OUT / "geo-layer.png")
    from rmink.workbook.build import summary_figure

    view = maps.view_of(summary_figure(wb), wb.map_rect)
    land = [
        {"n": m.name, "d": m.landsdel, "a": [round(float(v) * k) for v in view.page(m.anchor)], "r": [[[round(float(x) * k, 1), round(float(y) * k, 1)] for x, y in view.page(ring)] for ring in m.rings]}
        for m in maps.sverige().landskap.values()
    ]
    return {"skola": rows(doc[0], k)[: len(YEAR4)], "gata": [round(v * k) for v in f.choices[1].rect], "landskap": land}


def contents() -> dict:
    """Three ways in: a school workbook's contents, the method catalogue, the binder's tabs."""
    from rmink.devices import get_device
    from rmink.forms import catalog as methods
    from rmink.forms.build import build_pdf as build_form

    rm2, out = get_device("rm2"), {}

    def rows(page: pymupdf.Page, k: float) -> list:
        return [[round(v * k, 1) for v in ln["from"]] for ln in page.get_links() if ln["kind"] == pymupdf.LINK_GOTO]

    out |= school(rm2, rows)
    doc = pymupdf.open(stream=build_form(methods.catalogue(), rm2))
    out["metoder"] = rows(doc[0], pdf_page(doc[0], "innehall-metoder"))
    find = {q.get_text().split("\n")[0]: q for q in reversed(list(doc))}
    for i, (title, top) in enumerate([("Måste, bör, kan, inte nu", 122), ("Värde mot insats", 102), ("Jämfört med branschen", 88), ("Värmekarta", 118), ("Stegskala", 92)]):
        pm = find[title].get_pixmap(dpi=300)
        im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
        u = im.width / 470
        card = Image.new("RGB", (round(430 * u), round(332 * u)), "white")
        card.paste(im.crop((round(34 * u), round(6 * u), round(340 * u), round(36 * u))), (0, 0))   # the title, not the button
        card.paste(im.crop((round(34 * u), round(top * u), round(464 * u), round((top + 300) * u))), (0, round(32 * u)))
        card.resize((1290, 996), Image.LANCZOS).save(OUT / f"metod-{i}.png")
    doc = pymupdf.open(ROOT / "output" / "Kommun-demo r01.pdf")
    start = {t: p - 1 for level, t, p in reversed(doc.get_toc()) if level == 1}
    for i, n in enumerate(["Start", "Vyer", "Typer", "A-Ö", "Taggar", "Status"]):
        pdf_page(doc[start[n]], f"sig-{i}")
    k = W / doc[0].rect.width
    out["flikar"] = [[round(v * k, 1) for v in (415, 51 + i * 46, 445, 94 + i * 46)] for i in range(6)]
    return out


def bastu() -> None:
    """The sauna's r01-r03 anew, with "handritningen" where the log said "skissen"."""
    text = (ROOT / "promo" / "bastu-video" / "pages.py").read_text().replace("RITAD FRÅN SKISSEN", "FRÅN HANDRITNINGEN")
    tmp = OUT / "work-bastu"
    (tmp / "bastu-video").mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "promo" / "bygg-video", tmp / "bygg-video", dirs_exist_ok=True)
    (tmp / "bastu-video" / "pages.py").write_text(text)
    module("bastu_pages", tmp / "bastu-video" / "pages.py").main(tmp / "out")
    for r in ("r01", "r02", "r03"):
        save(Image.open(tmp / "out" / f"{r}-p01.png"), f"bastu-{r}")


def garage() -> dict:
    """The garage: its pages from the garage film, and the layers of its PDF, one picture each."""
    src = SRC / "bygg"
    for n, name in (("r01-p01-blank", "garage-r01"), ("r01-p02-s", "garage-alt"), ("r02-p01", "garage-r02")):
        im = Image.open(src / f"{n}.png").convert("RGB").crop((0, 0, W, H))
        if name != "garage-alt":   # the word for a hand drawing has changed since these were made
            ImageDraw.Draw(im).rectangle((1056, 1238, 1160, 1274) if name == "garage-r01" else (1056, 1072, 1160, 1108), fill="white")
            ImageDraw.Draw(im).rectangle((0, 1816 if name == "garage-r01" else 1636, W, H), fill="white")
        save(im, name)
    ink = [[[float(v) for v in q.split()] for q in s["d"].replace("M", "").split("L")] for s in json.loads((src / "r01-p01-ink.json").read_text())]
    for n in ("ops-layers", "ops-layers-off", "sheet-ink"):
        shutil.copy(SRC / "ops" / f"{n}.png", OUT / f"{n}.png")
    pdf = ROOT / "output" / "ark" / "liggande" / "Garage A3 liggande med bläck med mängder.pdf"
    names = ["Ritningshuvud", "Matt", "Barande", "Text", "Bläck", "Mängder"]
    for i, name in enumerate(names):
        doc = pymupdf.open(pdf)
        one = [x for x, v in doc.get_ocgs().items() if v["name"].startswith(name)]
        doc.set_layer(-1, basestate="OFF", on=one)
        keep = " ".join(f"{a.xref} 0 R" for a in doc[0].annots() if a.get_oc())   # the notes lie in no layer
        doc.xref_set_key(doc[0].xref, "Annots", f"[{keep}]")
        page = (doc := pymupdf.open("pdf", doc.tobytes()))[0]
        pm = page.get_pixmap(dpi=110)
        rgb = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, 3)
        rgba = np.full((pm.height, pm.width, 4), 255, np.uint8)
        rgba[..., 3] = np.clip((255 - rgb.min(axis=2).astype(int)) * 1.3, 0, 255)
        Image.fromarray(rgba).save(OUT / f"ops-l{i}.png")
        assert rgba[..., 3].mean() < 20 and rgba[..., 3].any(), name
    return {"answer": [s for s in ink if max(p[1] for p in s) < 1660]}


def karta() -> dict:
    sys.path.insert(0, str(ROOT.parent / "rmink-karta" / "src"))
    m = module("karta_pages", ROOT / "promo" / "karta-video" / "pages.py")
    m.SCALE = 4
    m.main(str(HERE / "karta.toml"), OUT / "karta")
    d = json.loads((OUT / "karta" / "karta.json").read_text())
    save(Image.open(OUT / "karta" / "master-del.png"), "karta")
    last = d["pages"][-1]["file"]
    save(Image.open(OUT / "karta" / last), "karta-svar")

    from rmink.karta.tiles import Tiles, world

    doc = next((OUT / "karta" / "work" / "platta").rglob(f"{m.NAME}.rmdoc"))
    import zipfile

    with zipfile.ZipFile(doc) as zf:
        pdf = pymupdf.open("pdf", zf.read(next(n for n in zf.namelist() if n.endswith(".pdf"))))
    info = next(p for p in json.loads(pdf.embfile_get("rmink.karta.json"))["pages"].values() if p["key"] == d["page"])
    x0, y0, x1, y1 = info["box"]
    ax0, ay0, ax1, ay1 = info["area"]
    k = W / d["size"][0]

    def at(wx: float, wy: float) -> list[float]:
        return [round((x0 + (wx - ax0) * (x1 - x0) / (ax1 - ax0)) * k, 1),
                round((y0 + (wy - ay0) * (y1 - y0) / (ay1 - ay0)) * k, 1)]  # fmt: skip

    tiles, n = Tiles(m.MAPFILE), 1 << 15
    houses, roads, seen = [], [], set()
    bx0, by0, bx1, by1 = (v * k for v in info["box"])
    for tx in range(int(ax0 * n), int(ax1 * n) + 1):
        for ty in range(int(ay0 * n), int(ay1 * n) + 1):
            layers = tiles.layers(15, tx, ty, None)
            for name in ("buildings", "roads"):
                extent, items = layers.get(name, (4096, []))
                for kind, props, paths in items:
                    pts = [[at((tx + px / extent) / n, (ty + py / extent) / n) for px, py in p] for p in paths]
                    if name == "buildings" and kind == 3 and props.get("kind") != "address":
                        ring = pts[0]
                        cx, cy = np.mean(ring, axis=0)
                        if not (bx0 < min(p[0] for p in ring) and max(p[0] for p in ring) < bx1
                                and by0 < min(p[1] for p in ring) and max(p[1] for p in ring) < by1):  # fmt: skip
                            continue
                        key = (round(cx), round(cy))
                        if key in seen:
                            continue
                        seen.add(key)
                        # A house without a height in OpenStreetMap gets that of its neighbours, about.
                        houses.append({"p": pts, "h": float(props.get("height") or 18.0)})
                    elif name == "roads" and kind == 2 and props.get("kind") in ("major_road", "medium_road", "minor_road"):
                        for p in pts:
                            p = [q for q in p if bx0 <= q[0] <= bx1 and by0 <= q[1] <= by1]
                            if len(p) > 1:
                                roads.append(p)
    ways = {}
    for f in d["records"][0]["närmast"]:
        ways.setdefault(f["lager"], {
            "namn": f["namn"], "meter": f["meter"], "nära": f["nära"],
            "väg": [at(*p) for p in f["punkter"]], "at": at(*world(f["lon"], f["lat"])),
        })  # fmt: skip
    assert "skyddsrum" not in ways
    metre = (x1 - x0) * k / 633
    return {"houses": houses, "roads": roads, "ways": ways, "metre": metre, "box": [bx0, by0, bx1, by1],
            "square": [v * k for v in d["square"]], "near": d["records"][0]["nära"]}  # fmt: skip


ARTICLES = [  # name, code, page and top of the row in the catalogue
    ("Vattendunk 10 liter", "VAT-10", 1, 179), ("Konserver", "MAT-KON", 3, 49), ("Gasolkök", "VAR-GAK", 6, 49), ("Ficklampa", "EL-FIC", 8, 179),
    ("Första hjälpen-låda", "MED-FHJ", 11, 49), ("Vevradio", "KOM-VEV", 15, 49), ("Toalettpapper", "HYG-TOA", 13, 309), ("Ved", "BRA-VED", 19, 439),
]  # fmt: skip


def stores() -> list:
    """The article catalogue, and Björkbacken's pages for stock-taking, needs and who can help."""
    doc = pymupdf.open(ROOT / "output" / "Artikelkatalog-r01.pdf")
    pdf_page(doc[1], "art-vatten")
    for i, (name, code, page, y) in enumerate(ARTICLES):
        text = doc[page].get_text()
        assert name in text and code in text, name
        pm = doc[page].get_pixmap(dpi=500, clip=pymupdf.Rect(44, y - 1, 132, y + 65))
        Image.frombytes("RGB", (pm.width, pm.height), pm.samples).save(OUT / f"artikel-{i}.png")
    doc = pymupdf.open(ROOT / "output" / "Bjorkbacken-r01.pdf")
    for page, name in ((17, "inventering"), (8, "behov"), (10, "matchning")):
        pdf_page(doc[page], name)
    return [[name, code] for name, code, *_ in ARTICLES]


def binders() -> dict:
    out = {}
    p = pymupdf.open(ROOT / "output" / "Bjorkbacken-r01.pdf")
    k = pdf_page(p[0], "beredskap")
    bars = [d["rect"] for d in p[0].get_drawings()
            if 125 < d["rect"].x0 < 127 and 13 < d["rect"].height < 15 and d["rect"].y0 < 240]  # fmt: skip
    rows: dict[int, list] = {}
    for r in bars:
        rows.setdefault(round(r.y0), []).append(r)
    out["bars"] = [[r.x0 * k, r.y0 * k, r.x1 * k, r.y1 * k] for _, rs in sorted(rows.items()) for r in [min(rs, key=lambda q: q.width)]]
    for i, name in ((2, "b2"), (4, "b3"), (6, "b4")):
        pdf_page(p[min(i, len(p) - 1)], f"beredskap-{name}")
    p = pymupdf.open(ROOT / "output" / "Kommun-demo r01.pdf")
    k = pdf_page(p[13], "sigurd")
    boxes = []
    for d in p[13].get_drawings():
        r = d["rect"]
        if 45 < r.width < 100 and 12 < r.height < 32 and r.x1 < 412 and r.y0 > 45:
            b = [round(v * k, 1) for v in (r.x0, r.y0, r.x1, r.y1)]
            if b not in boxes:
                boxes.append(b)
    out["boxes"] = boxes
    # The relations, as the page draws them: straight lines between the boxes.
    lines = []
    for d in p[13].get_drawings():
        for it in d["items"]:
            if it[0] == "l" and d["rect"].width > 100 and d["rect"].height > 100:
                q = [round(v * k, 1) for v in (it[1].x, it[1].y, it[2].x, it[2].y)]
                if max(q[0], q[2]) < 412 * k:
                    lines.append(q)
    out["lines"] = lines
    shutil.copy(ROOT.parent / "rmink-konst" / "exempel" / "konst" / "modeller" / "huvud.obj", OUT / "huvud.obj")
    from rmink.devices import get_device
    from rmink.forms import catalog
    from rmink.forms.build import build_pdf

    methods = pymupdf.open(stream=build_pdf(catalog.catalogue(), get_device("rm2")))
    radar = next(i for i, q in enumerate(methods) if q.get_text().startswith("Radar"))
    pdf_page(methods[radar], "radar")
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = {"face": face()}
    formats()
    data["laxa"] = skola()
    bastu()
    data["garage"] = garage()
    data["innehall"] = contents()
    data["konst"] = konst()
    data["artiklar"] = stores()
    for r in ("r01", "r02"):
        save(Image.open(SRC / "kalender" / f"{r}-2026-12-14.png"), f"kalender-{r}")
    data["karta"] = karta()
    data |= binders()
    (OUT / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(len(data["karta"]["houses"]), "houses,", len(data["bars"]), "bars,", len(data["boxes"]), "boxes,", len(data["lines"]), "lines")
    print({k: (v["namn"], round(v["meter"]), len(v["väg"])) for k, v in data["karta"]["ways"].items()})
    print({k: v for k, v in data["face"].items() if k != "ink"})


if __name__ == "__main__":
    main()
