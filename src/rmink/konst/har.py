"""Hair: single hairs as curves in space, and the form they fill.

A head of hair is drawn the way the rest of a model is: the mass of hair is
made a closed form, so that it has an outline, hides what is behind it and
takes the light; some of the hairs that lie at its surface are then drawn on
it as strokes. Eyebrows and eyelashes are drawn hair by hair, and marked
curves (the iris) as they are."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

from .mesh import Mesh

FORM = ("har", "skagg")  # kinds that fill a form
FINE = ("bryn", "fransar")  # kinds drawn hair by hair, on the skin
MARKED = ("iris",)  # curves drawn whole
GROUP = "har"  # the form's group in the model's mesh
LEVEL = 0.55  # of the smoothed filling: higher makes the form tighter around the hairs


@dataclass
class Har:
    punkter: np.ndarray  # (n, K, 3): K points along each hair
    slag: np.ndarray  # (n,) index into namn
    namn: list[str]

    def of(self, *kinds: str) -> np.ndarray:
        """The hairs of these kinds."""
        wanted = [i for i, name in enumerate(self.namn) if name in kinds]
        return self.punkter[np.isin(self.slag, wanted)]

    @cached_property
    def form(self) -> Mesh | None:
        hairs = self.of(*FORM)
        return hull(hairs) if len(hairs) else None

    @cached_property
    def outer(self) -> np.ndarray:
        """The hairs of the form that lie at its surface, at least in part."""
        hairs = self.of(*FORM)
        if self.form is None:
            return hairs
        far, _ = cKDTree(self.form.points).query(hairs.reshape(-1, 3))
        near = (far.reshape(hairs.shape[:2]) < 3.0 * cell_of(hairs)).mean(1)
        return hairs[near > 0.5]


def load(path: str | Path) -> Har | None:
    """The hair saved beside a model, or None."""
    path = Path(path)
    if not path.exists():
        return None
    with np.load(path) as data:
        return Har(data["punkter"].astype(np.float64), data["slag"], [str(n) for n in data["namn"]])


def cell_of(hairs: np.ndarray) -> float:
    """The size of the cells the form is worked out in: fine for a moustache,
    coarser for a head of hair."""
    extent = np.ptp(hairs.reshape(-1, 3), axis=0).max()
    return float(np.clip(extent / 110.0, 0.001, 0.004))


def hull(hairs: np.ndarray, cell: float | None = None) -> Mesh:
    """A closed, smooth form around ``hairs`` (n, K, 3)."""
    cell = cell or cell_of(hairs)
    # points close enough along each hair that no cell is stepped over
    step = np.linalg.norm(np.diff(hairs, axis=1), axis=2).max()
    fill = max(1, int(np.ceil(step / (0.7 * cell))))
    t = np.linspace(0.0, hairs.shape[1] - 1, (hairs.shape[1] - 1) * fill + 1)
    i = np.minimum(t.astype(int), hairs.shape[1] - 2)
    dense = hairs[:, i] + (hairs[:, i + 1] - hairs[:, i]) * (t - i)[None, :, None]
    points = dense.reshape(-1, 3)
    pad = 5
    low = points.min(0) - pad * cell
    shape = np.ceil((points.max(0) - low) / cell).astype(int) + pad + 1
    filled = np.zeros(shape, dtype=bool)
    idx = np.floor((points - low) / cell).astype(int)
    filled[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    # single stray hairs are not part of the form; small gaps in it are
    filled = ndimage.binary_closing(filled, iterations=2)
    dense_enough = ndimage.uniform_filter(filled.astype(np.float32), 5) > 0.3
    field = ndimage.gaussian_filter((filled & dense_enough).astype(np.float32), 1.6)
    if field.max() <= LEVEL:
        field = ndimage.gaussian_filter(filled.astype(np.float32), 1.6)
    level = min(LEVEL, 0.5 * float(field.max()))  # sparse hairs: a form all the same
    verts, faces, _, _ = marching_cubes(field, level, spacing=(cell, cell, cell))
    verts = verts + low + cell / 2
    a, b, c = (verts[faces[:, k]] for k in range(3))
    if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() < 0:  # inside out
        faces = faces[:, ::-1]
    return Mesh(verts, faces.astype(np.int64), None, [GROUP])


def with_form(mesh: Mesh, har: Har) -> Mesh:
    """The model's mesh with the form of its hair as the group ``har``."""
    form = har.form
    if form is None:
        return mesh
    names = [*mesh.names, GROUP]
    return Mesh(
        np.vstack([mesh.points, form.points]),
        np.vstack([mesh.faces, form.faces + len(mesh.points)]),
        np.concatenate([mesh.group, np.full(len(form.faces), len(names) - 1)]),
        names,
    )


def some(hairs: np.ndarray, count: int, seed: int = 3) -> list[np.ndarray]:
    """At most ``count`` of the hairs, spread over all of them."""
    if len(hairs) <= count:
        return list(hairs)
    rng = np.random.default_rng(seed)
    return list(hairs[np.sort(rng.choice(len(hairs), count, replace=False))])
