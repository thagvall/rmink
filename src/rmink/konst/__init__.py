"""Konst: a 3D model drawn from many angles as ink that can be changed.

The lines are computed from the geometry (not from a picture of it): the
contours are where the surface turns away from the eye, and what lies behind
the surface is removed with a depth picture of the same view.
"""

from pathlib import Path

AREA = "Konst"


def examples() -> Path:
    """The folder of models and poses: in the installed package, else in the source tree."""
    inside = Path(__file__).resolve().parent / "exempel"
    return inside if inside.is_dir() else Path(__file__).resolve().parents[3] / "exempel" / "konst"


def poses(name: str | Path) -> Path:
    """The file of poses: a path, or the name of one that comes with rmink ("djur")."""
    path = Path(name)
    if path.is_file():
        return path
    ready = examples() / f"{path.stem}.toml"
    if path.name == str(name) and ready.exists():
        return ready
    raise ValueError(f"Hittar inte filen med ställningar: {name}")
