import numpy as np

from rmink.geometry.hatch import hatch_mask, hatch_polygons
from rmink.geometry.order import chain_polylines
from rmink.geometry.simplify import chaikin, rdp
from rmink.package.rmdoc import page_indices


def test_rdp_removes_collinear_points():
    pts = np.array([[0, 0], [1, 0.01], [2, 0], [3, 0], [3, 3]], dtype=float)
    out = rdp(pts, 0.1)
    assert out.tolist() == [[0, 0], [3, 0], [3, 3]]


def test_chaikin_keeps_open_endpoints():
    pts = np.array([[0, 0], [10, 0], [10, 10]], dtype=float)
    out = chaikin(pts, iterations=2)
    assert np.allclose(out[0], pts[0]) and np.allclose(out[-1], pts[-1])
    assert len(out) > len(pts)


def test_page_indices_are_sorted_and_unique():
    for n in (1, 26, 27, 650, 651, 2000):
        idx = page_indices(n)
        assert len(idx) == n
        assert idx == sorted(idx)
        assert len(set(idx)) == n
    assert page_indices(3) == ["ba", "bb", "bc"]


def test_hatch_square_covers_area():
    square = np.array([[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]], dtype=float)
    paths = hatch_polygons([square], spacing=1.0)
    assert len(paths) == 1  # zig-zag joined into a single stroke
    ys = np.unique(paths[0][:, 1])
    assert len(ys) == 10


def test_hatch_polygon_with_hole_has_two_spans_per_row():
    outer = np.array([[0, 0], [30, 0], [30, 30], [0, 30]], dtype=float)
    hole = np.array([[10, 10], [20, 10], [20, 20], [10, 20]], dtype=float)
    paths = hatch_polygons([outer, hole], spacing=2.0)
    for p in paths:
        for (x0, y0), (x1, y1) in zip(p[:-1], p[1:], strict=True):
            if y0 == y1 and 10 < y0 < 20:
                lo, hi = sorted((x0, x1))
                assert hi <= 10 + 1e-9 or lo >= 20 - 1e-9


def test_hatch_mask_matches_rows():
    mask = np.zeros((20, 20), bool)
    mask[5:15, 5:15] = True
    paths = hatch_mask(mask, 2)
    assert paths and all(p[:, 0].min() >= 5 and p[:, 0].max() <= 14 for p in paths)


def test_chain_joins_collinear_but_not_perpendicular():
    a = np.array([[0, 0], [10, 0]], float)
    b = np.array([[11, 0], [20, 0]], float)
    c = np.array([[10.5, 1], [10.5, 30]], float)
    out = chain_polylines([a, b, c], gap=2)
    lengths = sorted(len(p) for p in out)
    assert len(out) == 2 and lengths == [2, 4]


def test_a_paper_coloured_shape_on_top_leaves_a_hole_in_the_fill(tmp_path):
    # A logo's white field on its coloured shield: the field must stay empty.
    from rmink.api import render
    from rmink.options import ConvertOptions

    def crosses_the_middle(shapes: str) -> bool:
        path = tmp_path / "mark.svg"
        path.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{shapes}</svg>',
            encoding="utf-8",
        )
        page = render([path], ConvertOptions(device="pro", seed=1)).document.pages[0]
        everything = np.vstack([s.points for s in page.strokes])
        lo, size = everything.min(axis=0), np.ptp(everything, axis=0)
        for stroke in page.strokes:
            p = (stroke.points - lo) / size
            a, b = p[:-1], p[1:]
            level = (np.abs(a[:, 1] - b[:, 1]) < 0.01) & (np.abs(a[:, 1] - 0.5) < 0.1)
            if (
                level & (np.minimum(a[:, 0], b[:, 0]) < 0.5) & (np.maximum(a[:, 0], b[:, 0]) > 0.5)
            ).any():
                return True
        return False

    shield = '<rect x="0" y="0" width="100" height="100" fill="#1F4E8C"/>'
    field = '<rect x="30" y="30" width="40" height="40" fill="#fff"/>'
    assert crosses_the_middle(shield)
    assert not crosses_the_middle(shield + field)
