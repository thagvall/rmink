import zipfile

import numpy as np
import pymupdf
import pytest

from rmink.devices import get_device
from rmink.ingest.rm import read_page
from rmink.konst import bok as konst_bok
from rmink.konst import fagel, linjer, vaxt
from rmink.konst import har as hair
from rmink.konst.kamera import Kamera
from rmink.konst.mesh import Mesh, load_obj
from rmink.konst.modell import Del, Modell, cut, load_model, posed
from rmink.konst.pose import Skelett, join, place, pose
from rmink.konst.raster import depth_picture, in_front
from rmink.konst.vy import HAR, HJALP, KONTUR, SKUGGA, Ruta, Stil, draw


def ball(radius=1.0, rings=24, centre=(0.0, 0.0, 0.0)) -> Mesh:
    lat = np.linspace(0, np.pi, rings + 1)[1:-1]
    lon = np.linspace(0, 2 * np.pi, 2 * rings, endpoint=False)
    points = [(0.0, radius, 0.0)]
    for a in lat:
        for b in lon:
            points.append(
                (radius * np.sin(a) * np.cos(b), radius * np.cos(a), radius * np.sin(a) * np.sin(b))
            )
    points.append((0.0, -radius, 0.0))
    n, last = 2 * rings, len(points) - 1
    faces = []
    for j in range(n):
        faces.append((0, 1 + (j + 1) % n, 1 + j))
        faces.append((last, last - n + j, last - n + (j + 1) % n))
    for i in range(len(lat) - 1):
        for j in range(n):
            a, b = 1 + i * n + j, 1 + i * n + (j + 1) % n
            faces += [(a, b, a + n), (b, b + n, a + n)]
    return Mesh(np.array(points) + centre, np.array(faces))


def model(mesh: Mesh, **kw) -> Modell:
    return Modell("Klot", mesh, tuple(mesh.centre), mesh.radius, **kw)


def test_the_normals_of_a_ball_point_outwards():
    mesh = ball()
    assert np.einsum("ij,ij->i", mesh.normals, mesh.points).min() > 0.99


def test_the_contour_of_a_ball_is_one_closed_circle():
    mesh = ball()
    eye = np.broadcast_to([0.0, 0.0, 1.0], mesh.points.shape)
    chains = linjer.contours(mesh, eye)
    assert len(chains) == 1
    circle = chains[0]
    assert np.allclose(circle[0], circle[-1])
    assert np.allclose(np.linalg.norm(circle[:, :2], axis=1), 1.0, atol=0.01)
    assert np.abs(circle[:, 2]).max() < 0.05


def test_a_cube_has_twelve_sharp_edges_and_a_ball_none():
    corners = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], dtype=float)
    faces = [
        (0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
        (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3),
    ]  # fmt: skip
    cube = Mesh(corners, np.array(faces))
    edges = linjer.creases(cube, 30.0)
    assert sum(len(c) - 1 for c in edges) == 12
    assert linjer.creases(ball(), 30.0) == []


def test_a_point_behind_the_surface_is_not_in_front():
    mesh = ball()
    kamera = Kamera(0, 0, (0, 0, 0), 1.0)
    seen = kamera.see(mesh.points)
    zbuf, _ = depth_picture(kamera.project(seen, 200), seen[:, 2], mesh.faces, (200, 200))
    assert np.isfinite(zbuf[100, 100]) and not np.isfinite(zbuf[2, 2])
    assert zbuf[100, 100] == pytest.approx(1.0, abs=0.01)
    points = np.array([[0.0, 0.0, 1.0], [0.0, 0.0, -1.0], [0.3, 0.2, -0.5]])
    xy = kamera.project(kamera.see(points), 200)
    assert in_front(xy, points[:, 2], zbuf, 0.004).tolist() == [True, False, False]


def test_a_ball_behind_another_is_drawn_only_where_it_shows():
    front, back = ball(1.0), ball(1.0, centre=(1.0, 0.0, -3.0))
    both = Mesh(
        np.vstack([front.points, back.points]),
        np.vstack([front.faces, back.faces + len(front.points)]),
    )
    m = Modell("Två klot", both, (0.5, 0.0, 0.0), 2.2, antydda=None)
    strokes = draw(m, Kamera(0, 0, m.mitt, m.radie), Ruta(0, 0, 400), Stil.kontur, hjalp=False)
    k = 400 / (2 * 2.2)
    for s in strokes:
        # nothing of the far ball is drawn inside the near one's circle
        d = np.linalg.norm(s.points - [200 - 0.5 * k, 200], axis=1)
        assert d.min() > k * 0.97


def test_the_cut_closes_the_model_with_a_lid():
    mesh = cut(ball(), np.array([0.0, 1.0, 0.0]), -0.5)
    assert mesh.names[-1] == "lock"
    edges, sides = mesh.edges
    drawn = mesh.points[mesh.faces[~mesh.part("lock")]]
    assert drawn[:, :, 1].max(1).min() >= -0.5


def test_a_view_puts_contours_shadows_and_guides_on_their_layers():
    m = model(ball(), hjalplinjer={"mitt": 0.0, "ogon": 0.2})
    strokes = draw(m, Kamera(30, 10, m.mitt, m.radie), Ruta(100, 200, 600), Stil.skraffering)
    layers = {s.layer for s in strokes}
    assert layers == {KONTUR, SKUGGA, HJALP}
    for s in strokes:
        assert s.points[:, 0].min() >= 100 and s.points[:, 0].max() <= 700
        assert s.points[:, 1].min() >= 200 and s.points[:, 1].max() <= 800
    only = draw(m, Kamera(30, 10, m.mitt, m.radie), Ruta(0, 0, 600), Stil.kontur, hjalp=False)
    assert {s.layer for s in only} == {KONTUR}


def test_the_shadow_is_on_the_side_away_from_the_light():
    m = model(ball())
    strokes = draw(m, Kamera(0, 0, m.mitt, m.radie), Ruta(0, 0, 600), Stil.skraffering)
    shade = np.vstack([s.points for s in strokes if s.layer == SKUGGA])
    # the light comes from the upper left
    assert shade[:, 0].mean() > 330 and shade[:, 1].mean() > 330


def test_an_obj_file_is_read_with_its_groups(tmp_path):
    path = tmp_path / "m.obj"
    path.write_text(
        "o hud\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\no oga\nf 1/1 2/2 3/3\n",
        encoding="utf-8",
    )
    mesh = load_obj(path)
    assert len(mesh.faces) == 3 and mesh.names == ["hud", "oga"]
    assert mesh.part("oga").sum() == 1


def test_view_names_are_swedish():
    assert konst_bok.view_name(0, 0) == "Framifrån"
    assert konst_bok.view_name(45, 30) == "Snett framifrån, uppifrån"
    assert konst_bok.view_name(90, -60) == "Profil, lågt nerifrån"
    assert konst_bok.view_name(0, 90) == "Rakt uppifrån"


def test_a_book_has_linked_pages_and_ink_on_three_layers(tmp_path):
    mesh = ball()
    m = model(mesh, delar={"oga": Del("Ögat", (0.3, 0.2, 0.9), 0.3)})
    m.hjalplinjer = {"mitt": 0.0}
    sidor = [
        konst_bok.Sida("start", "Klotet", "start", 1, "innehall"),
        konst_bok.Sida("karta", "Vinkelkarta", "karta", 1, "karta"),
        konst_bok.Sida("runt/0", "Framifrån", "runt", 1, modell="klot", upp="karta"),
        konst_bok.Sida(
            "runt/1", "Snett", "runt", 0, modell="klot", vridning=45, lutning=30, upp="karta"
        ),  # fmt: skip
        konst_bok.Sida("del/0", "Ögat", "del", 1, modell="klot", del_="oga"),
    ]
    book = konst_bok.Bok("Klotet", "Klotet", "Ett klot.", sidor)
    device = get_device("rm2")
    path, pages = konst_bok.write(book, {"klot": m}, tmp_path / "klot", device, seed=1)
    assert path.suffix == ".rmdoc" and len(pages) == 5
    assert [bool(p.strokes) for p in pages] == [False, False, True, True, True]
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        pdf = next(z.read(n) for n in names if n.endswith(".pdf"))
        rm = sorted(n for n in names if n.endswith(".rm"))
        assert len(rm) == 3
        back = read_page(z.read(rm[0]), device)
    doc = pymupdf.open(stream=pdf)
    assert doc.page_count == 5
    assert [t[1] for t in doc.get_toc()] == ["Klotet", "Vinkelkarta", "Framifrån", "Ögat"]
    # the grid of angles leads to both views; the contents to every listed page
    assert sorted(link["page"] for link in doc[1].get_links() if link["page"] in (2, 3)) == [2, 3]
    assert {link["page"] for link in doc[0].get_links()} >= {1, 2, 4}
    assert {s.layer for s in back.strokes} <= {KONTUR, SKUGGA, HJALP}
    assert any(s.layer == KONTUR for s in back.strokes)


def test_the_two_books_name_only_parts_and_models_that_exist():
    for book in (konst_bok.prov(), konst_bok.huvudet(), konst_bok.kroppen()):
        keys = [s.key for s in book.sidor]
        assert len(keys) == len(set(keys))
        assert {t.key for t in book.tabs} <= set(keys)
        for s in book.sidor:
            assert s.kind != "vy" or s.modell in ("huvud", "plan", "kropp")
            assert s.del_ in (
                "", "oga", "nasa", "mun", "ora", "bal", "huvud", "arm", "hand", "ben", "fot"
            )  # fmt: skip
            assert not s.upp or s.upp in keys


def rod() -> tuple[Mesh, Skelett]:
    """A square rod along y with two bones end to end."""
    ys = np.linspace(0, 2, 21)
    ring = np.array([[0.1, 0.1], [-0.1, 0.1], [-0.1, -0.1], [0.1, -0.1]])
    points = np.array([[x, y, z] for y in ys for x, z in ring])
    faces = []
    for i in range(len(ys) - 1):
        for j in range(4):
            a, b = 4 * i + j, 4 * i + (j + 1) % 4
            faces += [(a, b, a + 4), (b, b + 4, a + 4)]
    bones = {
        "ben": {
            "nedre": {"start": [0, 0, 0], "slut": [0, 1, 0], "tjocklek": 0.1},
            "ovre": {"foralder": "nedre", "start": [0, 1, 0], "slut": [0, 2, 0], "tjocklek": 0.1},
        }
    }
    return Mesh(points, np.array(faces)), Skelett.from_toml(bones)


def test_the_skin_follows_the_nearest_bone_and_blends_at_the_joint():
    mesh, skelett = rod()
    w = skelett.weights(mesh)
    assert np.allclose(w.sum(1), 1.0)
    assert w[0, 0] > 0.99 and w[-1, 1] > 0.99
    joint = np.abs(mesh.points[:, 1] - 1.0) < 0.01
    assert 0.2 < w[joint, 0].mean() < 0.8


def test_a_pose_bends_the_rod_where_the_upper_bone_points():
    mesh, skelett = rod()
    w = skelett.weights(mesh)
    bent = pose(mesh, skelett, w, {"ovre": [1, 0, 0]})
    top = bent.points[-4:].mean(0)
    assert top[0] == pytest.approx(1.0, abs=0.05) and top[1] == pytest.approx(1.0, abs=0.15)
    assert np.allclose(bent.points[:4, [0, 2]], mesh.points[:4, [0, 2]], atol=0.02)
    assert bent.points[:, 1].min() == pytest.approx(0.0)
    with pytest.raises(ValueError, match="Okänt ben"):
        pose(mesh, skelett, w, {"svans": [1, 0, 0]})


def test_the_book_of_poses_leads_from_theme_to_pose_to_view():
    poses = {
        "titel": "Prov",
        "yoga": {
            "flik": "Y",
            "namn": "Yoga",
            "stallning": {"berget": {"namn": "Berget", "text": "Stå rakt.", "ben": {}}},
        },
    }
    book = konst_bok.rorelser(poses)
    by = {s.key: s for s in book.sidor}
    assert by["yoga/berget/alla"].upp == "yoga/alla"
    views = [s for s in book.sidor if s.upp == "yoga/berget/alla"]
    assert len(views) == 12 and all(s.modell == "yoga/berget" for s in views)
    assert {t.key for t in book.tabs} <= set(by)
    assert book.name == "Prov" and [t.label for t in book.tabs] == ["Start", "Y"]


def test_two_figures_are_placed_and_joined_as_one_mesh():
    mesh, skelett = rod()
    turned = place(mesh, skelett, plats=(1.0, 2.0), vand=90, hojd=0.5)
    # the rod's own z side now looks along x, and the rod stands over its place
    assert turned.points[:, 0].mean() == pytest.approx(1.0)
    assert turned.points[:, 2].mean() == pytest.approx(2.0)
    assert turned.points[:, 1].min() == pytest.approx(0.5)
    assert turned.points[0] == pytest.approx([1.1, 0.5, 1.9])
    both = join([mesh, turned])
    assert len(both.points) == 2 * len(mesh.points) and both.names == ["hud"]
    assert both.faces[len(mesh.faces) :].min() == len(mesh.points)


def test_a_pose_may_be_a_model_file_of_its_own(tmp_path):
    (tmp_path / "djur").mkdir()
    lines = ["o hud", "v 0 0 0", "v 1 0 0", "v 0 1 0", "v 0 0 1"]
    lines += ["f 1 3 2", "f 1 2 4", "f 2 3 4", "f 1 4 3"]
    (tmp_path / "djur" / "pyramid.obj").write_text("\n".join(lines) + "\n", encoding="utf-8")
    poser = tmp_path / "djur.toml"
    poser.write_text(
        'titel = "Djur"\nvridning = 60\n[a]\nnamn = "A"\n'
        '[a.stallning.p]\nnamn = "Pyramid"\nfil = "djur/pyramid.obj"\n',
        encoding="utf-8",
    )
    models, data = konst_bok.figurer(tmp_path, poser)
    assert len(models["a/p"].mesh.points) == 4
    book = konst_bok.rorelser(data)
    assert next(s for s in book.sidor if s.key == "a/p/alla").vridning == 60


def test_a_blade_a_tube_and_a_turned_shape_are_closed_solids():
    parts = {
        "blade": vaxt.blade(0.1, 0.04, bend=(0.5, -1.0), cup=0.3),
        "tube": vaxt.tube(vaxt.curve((0, 0, 0), (0, 1, 0), (0.1, 0, 0)), 0.02),
        "lathe": vaxt.lathe([(0, 0), (0.05, 0), (0.07, 0.1), (0, 0.1)]),
    }
    for name, (points, faces) in parts.items():
        mesh = Mesh(points, faces)
        assert (mesh.edges[1] >= 0).all(), name  # no open edge
        a, b, c = (points[faces[:, i]] - points.mean(0) for i in range(3))
        assert np.einsum("ij,ij->i", a, np.cross(b, c)).sum() > 0, name  # faces look outwards
    # the blade grows along z, lies across x and is thin
    size = np.ptp(parts["blade"][0], axis=0)
    assert size[0] == pytest.approx(0.04, abs=0.01) and size[2] > 0.05


def test_every_plant_is_built_and_a_flower_opens():
    for name in vaxt.PLANTS:
        mesh = vaxt.build(name)
        assert len(mesh.faces) > 100 and np.isfinite(mesh.points).all(), name
    wide = np.ptp(vaxt.build("tulpan", oppen=0.9).points[:, 0])
    assert wide >= np.ptp(vaxt.build("tulpan", oppen=0.0).points[:, 0])
    with pytest.raises(ValueError, match="Okänd växt"):
        vaxt.build("palm")


def test_a_book_may_choose_its_own_views():
    poses = {
        "vinklar": [[0, 10], [30, 75]],
        "a": {"namn": "A", "stallning": {"p": {"namn": "P", "vaxt": "tulpan"}}},
    }
    views = [s for s in konst_bok.rorelser(poses).sidor if s.upp == "a/p/alla"]
    assert [(s.vridning, s.lutning) for s in views] == [(0, 10), (30, 75)]


def test_every_bird_is_built_with_its_head_towards_z_and_two_like_sides():
    for name in fagel.BIRDS:
        mesh = fagel.build(name)
        assert len(mesh.faces) > 500 and np.isfinite(mesh.points).all(), name
    eagle = fagel.build("orn_flyger").points
    assert eagle[:, 0].max() == pytest.approx(-eagle[:, 0].min(), rel=0.02)  # the wings match
    assert np.ptp(eagle[:, 0]) > 1.5 * np.ptp(eagle[:, 2])  # and are wider than the bird is long
    with pytest.raises(ValueError, match="Okänd fågel"):
        fagel.build("struts")


def test_a_body_is_a_closed_skin_from_tail_to_beak():
    points, faces = fagel.kropp(
        [(0, 0, 0.001, 0.001), (0.1, 0, 0.05, 0.04), (0.2, 0.02, 0.001, 0.001)]
    )
    mesh = Mesh(points, faces)
    assert (mesh.edges[1] >= 0).all()
    size = np.ptp(points, axis=0)
    assert size[0] == pytest.approx(0.1, abs=0.01) and size[2] == pytest.approx(0.2, abs=0.01)


def cap_of_hair(count=400, radius=0.1) -> hair.Har:
    """Hairs over the top half of a ball, each from the crown down its side."""
    rng = np.random.default_rng(0)
    turn = rng.uniform(0, 2 * np.pi, count)
    down = np.linspace(0.05, 0.5 * np.pi, 16)
    r = radius * 1.03
    points = np.stack(
        [
            r * np.sin(down)[None, :] * np.cos(turn)[:, None],
            np.broadcast_to(r * np.cos(down), (count, 16)),
            r * np.sin(down)[None, :] * np.sin(turn)[:, None],
        ],
        axis=2,
    )
    return hair.Har(points, np.zeros(count, dtype=np.int8), ["har"])


def test_the_form_of_hair_is_closed_and_lies_around_the_hairs():
    har = cap_of_hair()
    form = har.form
    assert (form.edges[1] >= 0).all()  # closed
    assert form.points[:, 1].min() > -0.02 and form.points[:, 1].max() > 0.095  # the top half
    assert len(har.outer) > 0.9 * len(har.punkter)  # a thin layer: every hair is at its surface
    assert hair.GROUP in hair.with_form(ball(0.1), har).names


def test_hair_is_drawn_on_its_own_layer_and_only_where_it_shows():
    har = cap_of_hair()
    with_hair = model(hair.with_form(ball(0.1), har), har=har, antydda=None)
    ruta = Ruta(0, 0, 400)
    front = draw(with_hair, Kamera(0, 0, (0, 0, 0), 0.13), ruta, Stil.kontur, hjalp=False)
    hairs = [s for s in front if s.layer == HAR]
    assert 20 < len(hairs) <= 420
    assert all(s.points[:, 1].max() < 215 for s in hairs)  # none below the middle of the ball
    below = draw(with_hair, Kamera(0, -89, (0, 0, 0), 0.13), ruta, Stil.kontur, hjalp=False)
    assert not [s for s in below if s.layer == HAR]  # from below the ball hides the hair
    bald = draw(model(ball(0.1), antydda=None), Kamera(0, 0, (0, 0, 0), 0.13), ruta, Stil.kontur)
    assert not [s for s in bald if s.layer == HAR]


def test_a_person_is_read_with_hair_and_shown_as_a_part_in_views_of_its_theme(tmp_path):
    folder = tmp_path / "personer"
    folder.mkdir()
    mesh = ball(0.1)
    lines = ["o hud"] + [f"v {x} {y} {z}" for x, y, z in mesh.points]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in mesh.faces]
    (folder / "anna.obj").write_text("\n".join(lines), encoding="utf-8")
    (folder / "anna.toml").write_text(
        'namn = "Anna"\n[delar.huvud]\nnamn = "Huvudet"\nmitt = [0, 0.05, 0]\nradie = 0.08\n',
        encoding="utf-8",
    )
    har = cap_of_hair()
    np.savez(folder / "anna.npz", punkter=har.punkter, slag=har.slag, namn=np.array(har.namn))
    assert load_model(folder / "anna.obj").har is not None
    poser = tmp_path / "bok.toml"
    poser.write_text(
        'titel = "Folk"\npersonmapp = "personer"\n[ansikten]\nnamn = "Ansikten"\n'
        'del = "huvud"\nvinklar = [[0, 5], [90, 5]]\n[ansikten.stallning.a]\nperson = "anna"\n',
        encoding="utf-8",
    )
    models, data = konst_bok.figurer(tmp_path, poser)
    book = konst_bok.rorelser(data)
    views = [s for s in book.sidor if s.kind == "vy"]
    assert [s.del_ for s in views] == ["huvud", "huvud"]
    assert views[0].title.startswith("Anna")
    path, pages = konst_bok.write(book, models, tmp_path / "folk.rmdoc", get_device("rm2"), seed=1)
    drawn = [p for p in pages if p.strokes]
    assert drawn and all(HAR in p.layers for p in drawn)


def test_a_model_with_a_skeleton_is_posed_and_its_hair_follows_the_head():
    mesh, skelett = rod()
    top = skelett.ends[-1]
    hairs = top + np.linspace([0.0, 0.0, 0.0], [0.0, 0.1, 0.0], 16)[None] + np.zeros((3, 1, 3))
    har = hair.Har(hairs, np.ones(3, dtype=np.int8), ["har", "bryn"])  # fine hairs: no form
    one = Modell("Stav", mesh, tuple(mesh.centre), mesh.radius, antydda=None, har=har)
    with pytest.raises(ValueError, match="inget skelett"):
        posed(one, {})
    names = list(skelett.names)
    names[-1] = "huvud"  # the upper bone is the head here
    one.skelett = Skelett(names, skelett.parents, skelett.starts, skelett.ends, skelett.thick, 0.0)
    bent = posed(one, {"huvud": [1, 0, 0]})
    assert bent.mesh.points[:, 1].min() == pytest.approx(0.0)
    tips = bent.har.punkter[:, -1] - bent.har.punkter[:, 0]
    assert np.allclose(tips, [0.1, 0.0, 0.0], atol=1e-6)  # the hair points where the head does
    assert bent.mesh.points[:, 0].max() > mesh.points[:, 0].max() + 0.3


def test_the_poses_of_a_book_may_be_taken_by_a_person(tmp_path):
    folder = tmp_path / "personer"
    folder.mkdir()
    mesh, skelett = rod()
    lines = ["o hud"] + [f"v {x} {y} {z}" for x, y, z in mesh.points]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in mesh.faces]
    (folder / "anna.obj").write_text("\n".join(lines), encoding="utf-8")
    bones = ""
    for i, name in enumerate(skelett.names):
        parent = f'foralder = "{skelett.names[skelett.parents[i]]}"\n' if i else ""
        start, end = skelett.starts[i].tolist(), skelett.ends[i].tolist()
        bones += (
            f"[skelett.ben.{'huvud' if i else name}]\n{parent}start = {start}\n"
            f"slut = {end}\ntjocklek = {float(skelett.thick[i])}\n"
        )
    (folder / "anna.toml").write_text(
        f'namn = "Anna"\n[skelett]\nmitt = 0.0\n{bones}',
        encoding="utf-8",
    )
    poser = tmp_path / "bok.toml"
    poser.write_text(
        'titel = "Rörelser"\n[a]\nnamn = "A"\n[a.stallning.rak]\nnamn = "Rak"\n'
        '[a.stallning.rak.ben]\n[a.stallning.bojd]\nnamn = "Böjd"\n'
        "[a.stallning.bojd.ben]\nhuvud = [1, 0, 0]\n",
        encoding="utf-8",
    )
    models, data = konst_bok.figurer(tmp_path, poser, "anna", folder)
    assert data["titel"] == "Rörelser Anna"
    assert np.ptp(models["a/bojd"].mesh.points[:, 0]) > np.ptp(models["a/rak"].mesh.points[:, 0])
    assert models["a/bojd"].namn == "Böjd"
    with pytest.raises(ValueError, match="Hittar inte personen"):
        konst_bok.figurer(tmp_path, poser, "bo", folder)


def test_the_models_and_poses_come_with_the_package():
    """The wheel puts exempel/konst where the installed code looks for it."""
    import tomllib
    from pathlib import Path

    import rmink.konst as konst

    root = Path(__file__).parents[1]
    build = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["hatch"]
    into = build["build"]["targets"]["wheel"]["force-include"]["exempel/konst"]
    assert into == "rmink/konst/exempel"
    assert (konst.examples() / "modeller" / "huvud.obj").exists()
    for name in ("poser", "poser_vardag", "poser_dans", "djur", "vaxter", "faglar"):
        assert konst.poses(name) == konst.examples() / f"{name}.toml"
    with pytest.raises(ValueError, match="Hittar inte"):
        konst.poses("finns_inte")


def test_a_file_of_ones_own_goes_before_the_ready_poses(tmp_path, monkeypatch):
    from rmink.konst import poses

    monkeypatch.chdir(tmp_path)
    (tmp_path / "djur").mkdir()  # a folder of that name is not a file of poses
    assert poses("djur").name == "djur.toml"
    (tmp_path / "mina.toml").write_text('titel = "Mina"', encoding="utf-8")
    assert poses("mina.toml").read_text(encoding="utf-8") == 'titel = "Mina"'


@pytest.mark.parametrize("make", [konst_bok.huvudet, konst_bok.prov])
def test_a_model_of_ones_own_without_parts_leaves_their_pages_out(make):
    own, plan = model(ball()), model(ball())
    book = make()
    names = konst_bok.without_missing(book, {"huvud": own, "plan": plan})
    assert len(names) == 4 and all(not s.del_ for s in book.sidor)
    keys = {s.key for s in book.sidor}
    assert {t.key for t in book.tabs} <= keys and {s.upp for s in book.sidor if s.upp} <= keys
    assert not any(s.kind == "karta" and not any(o.upp == s.key for o in book.sidor)
                   for s in book.sidor)  # fmt: skip


def test_a_model_with_some_of_the_parts_keeps_those():
    own = model(ball(), delar={"mun": Del("Munnen", (0.0, 0.0, 1.0), 0.3)})
    book = konst_bok.prov()
    konst_bok.without_missing(book, {"huvud": own, "plan": own})
    assert [s.del_ for s in book.sidor if s.del_] == ["mun"]
    assert next(t.key for t in book.tabs if t.name == "del") == "del/mun"
    whole = konst_bok.huvudet()
    every = {k: Del(k, (0.0, 0.0, 1.0), 0.3) for k in ("oga", "nasa", "mun", "ora")}
    count = len(whole.sidor)
    full = model(ball(), delar=every)
    assert konst_bok.without_missing(whole, {"huvud": full, "plan": own}) == []
    assert len(whole.sidor) == count
