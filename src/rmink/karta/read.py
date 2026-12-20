"""What was drawn on a map document, and what it comes to on the ground.

:func:`read` finds the symbols by their shape; nothing here reads handwriting.
:func:`work_out` turns a line or a way into metres and streets.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import zipfile
from dataclasses import dataclass, field

import numpy as np
import pymupdf

from rmink.devices import DeviceProfile
from rmink.ingest.rm import read_rmdoc
from rmink.karta.build import EMBEDDED, around
from rmink.karta.streets import Streets, length
from rmink.karta.theme import Theme, load, parse
from rmink.karta.tiles import EARTH, KartaError, Tiles, lonlat

MARGIN = 350.0  # metres of streets round a question, for ways that go round
RING = 22.0  # pt across its corners: a ring this large is no letter
SMALLEST_RING = 12.0  # about 3 mm wide


@dataclass
class Mark:
    """A symbol: ``points`` is its place, or its two ends, or the way it goes (points on
    the page)."""

    what: str  # kryss, ring, pil, linje or väg
    points: np.ndarray
    strokes: list[int]  # which of the page's strokes it is made of
    unsure: bool = False  # a ring no larger than a letter may be one


@dataclass
class MapPage:
    number: int
    key: str
    title: str
    box: list[float]
    area: list[float]
    marks: list[Mark]
    strokes: list[np.ndarray]
    tags: list[dict] = field(default_factory=list)
    info: dict = field(default_factory=dict)

    def ground(self, p) -> tuple[float, float]:
        """Where on the earth (Web Mercator, 0 to 1) a point on the page is."""
        k = (self.area[2] - self.area[0]) / (self.box[2] - self.box[0])
        return self.area[0] + (p[0] - self.box[0]) * k, self.area[1] + (p[1] - self.box[1]) * k

    def id(self, mark: Mark) -> str:
        """The same for the same ink, however often it is read."""
        ink = b"".join(np.round(self.strokes[i]).astype("<i4").tobytes() for i in mark.strokes)
        return f"{self.key}:{hashlib.sha256(ink).hexdigest()[:12]}"


@dataclass
class Reading:
    kind: str  # karta or svar
    name: str
    pages: list[MapPage]  # those with ink on them
    pdf: bytes
    theme: Theme
    own: bool = False  # there are places from one's own sheets on it

    @property
    def print(self) -> str:
        """Changes when anything is drawn or rubbed out."""
        h = hashlib.sha256()
        for p in self.pages:
            for s in p.strokes:
                h.update(f"{p.number}".encode() + np.round(s).astype("<i4").tobytes())
        return h.hexdigest()


def _span(s: np.ndarray) -> float:
    return float(np.hypot(*(s.max(0) - s.min(0))))


def _bend(s: np.ndarray) -> float:
    """How far a stroke strays from the line between its ends, against that line's length.
    A hand's line is never quite straight, and may hook where the pen lifts."""
    u = s[-1] - s[0]
    off = np.abs(u[0] * (s[:, 1] - s[0, 1]) - u[1] * (s[:, 0] - s[0, 0]))
    return float(off.max() / max(u @ u, 1e-6))


def _round(s: np.ndarray) -> bool:
    """Whether a stroke goes round and comes back, about as wide as it is high."""
    if math.dist(s[0], s[-1]) >= 0.2 * length(s) or length(s) <= 2 * _span(s):
        return False
    if _span(s) >= RING:
        return True
    wide, high = s.max(0) - s.min(0)
    off = np.hypot(*(s - (s.max(0) + s.min(0)) / 2).T)
    return 0.6 < wide / max(high, 1e-6) < 1.7 and off.std() < 0.25 * off.mean()


def _in_a_word(ring: np.ndarray, others: list[np.ndarray]) -> bool:
    """Whether something is written close to the left of it, on the same line: then it is
    the 0 of 10. What stands to the right may be the ring's own code."""
    (x0, y0), (_, y1) = ring.min(0), ring.max(0)
    high = y1 - y0
    for s in others:
        (a0, b0), (a1, b1) = s.min(0), s.max(0)
        if b1 - b0 < 2.5 * high and min(b1, y1) - max(b0, y0) > 0.5 * high:
            if a0 < x0 and -0.3 * high < x0 - a1 < 0.8 * high:
                return True
    return False


def _head(shaft: np.ndarray, short: list[tuple[int, np.ndarray]]) -> list[int]:
    """The strokes that make an arrowhead at the end of ``shaft``: one like a V with its
    point there, or two that meet there. Both legs go back, one on each side; a letter
    written beside the end does not."""
    end = shaft[-1]
    near = shaft[np.hypot(*(shaft - end).T) < 18]
    way = end - near[0]
    way = way / max(np.hypot(*way), 1e-6)

    def side(p) -> int:
        """1 or -1 for a leg that ends at ``p``, 0 when it is none."""
        back, off = -(p - end) @ way, way[0] * (p - end)[1] - way[1] * (p - end)[0]
        return int(np.sign(off)) if 2 < back < 25 and 2 < abs(off) < 20 else 0

    legs: dict[int, int] = {}
    for j, h in short:
        if not 5 < length(h) < 50:
            continue
        tip = h[((h - end) @ way).argmax()]
        if math.dist(tip, end) > 6:
            continue
        if side(h[0]) * side(h[-1]) < 0:
            return [j]
        out = h[0] if math.dist(h[0], end) > math.dist(h[-1], end) else h[-1]
        if (way_side := side(out)) and _bend(h) < 0.25:
            legs.setdefault(way_side, j)
    return list(legs.values()) if len(legs) == 2 else []


def find_marks(strokes: list[np.ndarray], box, tags: list[dict] = ()) -> list[Mark]:
    """The symbols among the strokes on the map. What is none of them is writing."""
    marks, used = [], set()
    on = [i for i, s in enumerate(strokes)
          if len(s) > 2 and box[0] <= s[:, 0].mean() <= box[2] and box[1] <= s[:, 1].mean() <= box[3]]  # fmt: skip # noqa: E501
    for i, j in zip(on, on[1:], strict=False):
        a, b = strokes[i], strokes[j]
        if used & {i, j} or not (13 < _span(a) < 40 and 13 < _span(b) < 40):
            continue
        u, v = a[-1] - a[0], b[-1] - b[0]
        if min(np.hypot(*u), np.hypot(*v)) < 10 or max(_bend(a), _bend(b)) > 0.2:
            continue
        turn = abs(u @ v) / np.hypot(*u) / np.hypot(*v)
        if turn < 0.6 and math.dist((a[0] + a[-1]) / 2, (b[0] + b[-1]) / 2) < 5:
            used |= {i, j}
            marks.append(Mark("kryss", (a[[0, -1]].mean(0) + b[[0, -1]].mean(0))[None] / 2, [i, j]))
    for i in on:
        s = strokes[i]
        if i in used or _span(s) < SMALLEST_RING:
            continue
        small = _span(s) < RING
        if _round(s) and not (small and _in_a_word(s, [strokes[j] for j in on if j != i])):
            used.add(i)
            marks.append(Mark("ring", (s.max(0) + s.min(0))[None] / 2, [i], small))
            continue
        if _span(s) < 40:  # a word's longest stroke is shorter
            continue
        used.add(i)
        if head := _head(s, [(j, strokes[j]) for j in on if j not in used]):
            used |= set(head)
            marks.append(Mark("pil", s[[0, -1]], [i, *head]))
        elif _bend(s) < 0.06:
            marks.append(Mark("linje", s[[0, -1]], [i]))
        else:
            marks.append(Mark("väg", s, [i]))
    return marks


def read(data: bytes, device: DeviceProfile) -> Reading:
    """The ink of a map document or an answer to one."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            pdf = zf.read(next(n for n in zf.namelist() if n.endswith(".pdf")))
            content = json.loads(zf.read(next(n for n in zf.namelist() if n.endswith(".content"))))
        doc = pymupdf.open("pdf", pdf)
        if EMBEDDED not in doc.embfile_names():
            raise KeyError(EMBEDDED)
        carried = json.loads(doc.embfile_get(EMBEDDED))
    except (zipfile.BadZipFile, StopIteration, KeyError, ValueError) as e:
        raise KartaError("Anteckningsboken är ingen karta från `rmink karta ny`.") from e
    entries = [e for e in content.get("cPages", {}).get("pages", []) if "deleted" not in e]
    entries.sort(key=lambda e: (e.get("idx") or {}).get("value", ""))
    k = 72 / device.dpi
    pages = []
    for n, page in enumerate(read_rmdoc(data, device).pages):
        # a page added on the tablet has no "redir", and no map under it
        number = (entries[n].get("redir") or {}).get("value") if n < len(entries) else None
        info = carried["pages"].get(str(number))
        if info is None or not page.strokes:
            continue
        strokes = [s.points.astype(float) * k for s in page.strokes]
        marks = find_marks(strokes, info["box"])
        pages.append(MapPage(number, info["key"], info["title"], info["box"], info["area"], marks,
                             strokes, info.get("tags", []), info))  # fmt: skip
    # a map made before there were themes has the one they all had
    theme = parse(carried["tema"]) if "tema" in carried else load()
    return Reading(carried["kind"], carried["name"], pages, pdf, theme, bool(carried.get("egna")))


def chosen(page: MapPage) -> int | None:
    """The way ringed on an answer: the label the last ring goes round."""
    for mark in reversed([m for m in page.marks if m.what == "ring"]):
        s = strokes_box(page, mark)
        for tag in page.tags:
            x, y = (tag["rect"][0] + tag["rect"][2]) / 2, (tag["rect"][1] + tag["rect"][3]) / 2
            if s[0] <= x <= s[2] and s[1] <= y <= s[3]:
                return tag["väg"]
    return None


def strokes_box(page: MapPage, mark: Mark) -> tuple[float, float, float, float]:
    s = np.concatenate([page.strokes[i] for i in mark.strokes])
    return (*s.min(0), *s.max(0))


# --- on the ground ------------------------------------------------------------------------


def _around(points: np.ndarray, metres: float) -> tuple[float, float, float, float]:
    """The ground ``points`` (0 to 1) cover, with ``metres`` more on each side."""
    (x0, y0), (x1, y1) = points.min(0), points.max(0)
    lat = math.atan(math.sinh(math.pi * (1 - (y0 + y1))))
    more = metres / (EARTH * math.cos(lat))
    return x0 - more, y0 - more, x1 + more, y1 + more


def work_out(tiles: Tiles, page: MapPage, mark: Mark) -> dict:
    """A line or a way on the map, in metres and streets."""
    pts = np.array([page.ground(p) for p in mark.points])
    st = Streets(tiles, _around(pts, MARGIN))
    m = np.array([st.metres(*p) for p in pts])
    found = st.ways(m[0], m[-1]) if mark.what == "linje" else [st.follow(m)]
    ways = [{"meter": length(w), "gator": st.along(w), "punkter": [st.world(*p) for p in w]}
            for w in found]  # fmt: skip
    area, every = page.area, np.array([p for w in ways for p in w["punkter"]])
    (x0, y0), (x1, y1) = every.min(0), every.max(0)
    if x0 < area[0] or y0 < area[1] or x1 > area[2] or y1 > area[3]:
        # a way that leaves the page is shown on ground of its own
        lon, lat = lonlat((x0 + x1) / 2, (y0 + y1) / 2)
        half = max(x1 - x0, y1 - y0) / 2 * EARTH * math.cos(math.radians(lat)) / 1000
        area = around(lon, lat, half * 1.12)
    return {"typ": mark.what, "where": page.title, "area": list(area),
            "från": tuple(pts[0]), "till": tuple(pts[-1]), "rakt": math.dist(m[0], m[-1]),
            "vägar": ways, "namn": ["A", "B"]}  # fmt: skip


def record(tiles: Tiles, page: MapPage, mark: Mark, theme: Theme) -> dict:
    """A cross, a ring or an arrow, with its place."""
    pts = np.array([page.ground(p) for p in mark.points])
    st = Streets(tiles, _around(pts[-1:], 250.0))
    lon, lat = lonlat(*pts[-1])
    r = {"symbol": mark.what, "typ": theme.symbol(mark.what),
         "nära": st.address(st.metres(*pts[-1])), "lat": round(lat, 6),
         "lon": round(float(lon), 6), "sida": page.title, "id": page.id(mark)}  # fmt: skip
    if mark.what == "pil":
        r["meter"] = math.dist(st.metres(*pts[0]), st.metres(*pts[-1]))
        r["från"] = [round(float(v), 6) for v in lonlat(*pts[0])]
    return r


def same_place(page: MapPage, mark: Mark, r: dict) -> bool:
    """Whether ``r``, from before records had ids, is this mark."""
    lon, lat = lonlat(*page.ground(mark.points[-1]))
    return r["symbol"] == mark.what and abs(lat - r["lat"]) < 2e-6 and abs(lon - r["lon"]) < 2e-6


def picture(reading: Reading, page: MapPage, ids: dict[str, Mark], dpi: int = 150) -> bytes:
    """The page with its ink, and a red name at each symbol in ``ids``, as a PNG. It may be
    sent away to be read, so places from one's own sheets are covered, and the map with them."""
    doc = pymupdf.open("pdf", reading.pdf)
    p = doc[page.number]
    shape = p.new_shape()
    if reading.own:
        x0, y0, x1, y1 = page.box
        shape.draw_rect(pymupdf.Rect(x0 - 1, y0 - 1, x1 + 1, y1 + 45))  # and what they are called
        shape.finish(color=None, fill=(1, 1, 1))
    for s in page.strokes:
        if len(s) > 1:
            shape.draw_polyline([pymupdf.Point(*q) for q in s.tolist()])
    shape.finish(color=(0, 0, 0), width=1.4, closePath=False, lineCap=1, lineJoin=1)
    for name, mark in ids.items():
        x, y = mark.points[len(mark.points) // 2].tolist()
        if mark.what == "linje":
            x, y = mark.points.mean(0).tolist()
        shape.draw_rect(pymupdf.Rect(x - 8, y - 6, x + 8, y + 5))
        shape.finish(color=(0.8, 0, 0), fill=(1, 1, 1), width=0.8)
        shape.insert_text((x - 6, y + 3), name, fontsize=8, fontname="hebo", color=(0.8, 0, 0))
    shape.commit()
    return p.get_pixmap(dpi=dpi).tobytes("png")
