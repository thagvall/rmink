"""A model ready to be drawn: the mesh, cut at the neck, and where its parts are."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from . import har as hair
from . import linjer
from .mesh import Mesh, curvature, load_obj

CAP = "lock"  # the group that closes the cut; never drawn


@dataclass
class Del:
    namn: str
    mitt: tuple[float, float, float]
    radie: float


@dataclass
class Modell:
    namn: str
    mesh: Mesh
    mitt: tuple[float, float, float]
    radie: float
    delar: dict[str, Del] = field(default_factory=dict)
    hjalplinjer: dict[str, float] = field(default_factory=dict)
    snitt: tuple[np.ndarray, float] | None = None  # the cut: keep normal . p >= level
    plan: float | None = None  # draw the edges between planes: how sharp, in 1 / radius
    antydda: float | None = 200.0  # strength of suggestive contours; None for none
    har: hair.Har | None = None  # hair, eyebrows and marked curves; its form is in the mesh

    def __post_init__(self) -> None:
        self.shape = curvature(self.mesh)
        self.tree = cKDTree(self.mesh.points)
        self.drawn = ~self.mesh.part(CAP)
        self.skin = self.mesh.part("hud")
        _, _, (e, f, g) = self.shape[0], self.shape[1], self.shape[2].T
        mean, spread = (e + g) / 2, np.sqrt(((e - g) / 2) ** 2 + f**2)
        # how sharply the surface bends at each point, outwards or (less) inwards
        self.bend = np.maximum(mean + spread, 0.6 * (spread - mean)) * self.radie


def cut(mesh: Mesh, normal: np.ndarray, level: float) -> Mesh:
    """The mesh where ``normal . p >= level``, the hole closed by a flat lid."""
    above = ((mesh.points @ normal)[mesh.faces] >= level).any(1)
    loops = [c for c in linjer.sections(mesh, normal, [level]) if len(c) > 3]
    if not loops:
        return mesh
    rim = max(loops, key=len)
    start = len(mesh.points)
    middle = rim.mean(0)
    idx = start + np.arange(len(rim))
    lid = np.column_stack([np.full(len(rim), start + len(rim)), idx, np.roll(idx, -1)])
    names = [*mesh.names, CAP]
    return Mesh(
        np.vstack([mesh.points, rim, middle]),
        np.vstack([mesh.faces[above], lid]),
        np.concatenate([mesh.group[above], np.full(len(lid), len(names) - 1)]),
        names,
    )


def load_model(path: str | Path) -> Modell:
    """An OBJ file and, if there is one, the ``.toml`` beside it."""
    path = Path(path)
    mesh = load_obj(path)
    side = path.with_suffix(".toml")
    data = tomllib.loads(side.read_text()) if side.exists() else {}
    snitt = None
    if "hals" in data:
        # the cut passes y = hals at z = halsz and rises towards the back
        slope = float(data.get("halslutning", 0.0))
        normal = np.array([0.0, 1.0, slope])
        snitt = (normal, float(data["hals"]) + slope * float(data.get("halsz", 0.0)))
        mesh = cut(mesh, *snitt)
    har = hair.load(path.with_suffix(".npz"))
    if har is not None:
        mesh = hair.with_form(mesh, har)
    used = mesh.points[np.unique(mesh.faces)]
    mitt = (used.min(0) + used.max(0)) / 2
    radie = float(np.linalg.norm(used - mitt, axis=1).max())
    delar = {
        key: Del(d.get("namn", key), tuple(d["mitt"]), d["radie"])
        for key, d in data.get("delar", {}).items()
    }
    return Modell(
        data.get("namn", path.stem.capitalize()),
        mesh,
        tuple(mitt),
        radie,
        delar,
        data.get("hjalplinjer", {}),
        snitt,
        data.get("plan"),
        data.get("antydda", 200.0) or None,
        har,
    )
