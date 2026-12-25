"""Where the model is seen from."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Kamera:
    """``vridning`` turns the model about its upright axis (0 the front, 90 a
    profile with the nose to the right, 180 the back); ``lutning`` raises the
    eye (positive: seen from above). ``avstand`` is the distance of the eye
    in radii; None is a parallel projection."""

    vridning: float = 0.0
    lutning: float = 0.0
    mitt: tuple[float, float, float] = (0.0, 0.0, 0.0)
    radie: float = 1.0
    avstand: float | None = None

    @property
    def rotation(self) -> np.ndarray:
        t, p = np.radians(self.vridning), np.radians(self.lutning)
        ry = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
        rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
        return rx @ ry

    def see(self, points: np.ndarray) -> np.ndarray:
        """Model points in the eye's frame: x right, y up, z towards the eye."""
        return (np.asarray(points) - np.asarray(self.mitt)) @ self.rotation.T

    def turn(self, vectors: np.ndarray) -> np.ndarray:
        return np.asarray(vectors) @ self.rotation.T

    def towards_eye(self, seen: np.ndarray) -> np.ndarray:
        """The direction from each seen point to the eye."""
        if self.avstand is None:
            return np.broadcast_to(np.array([0.0, 0.0, 1.0]), seen.shape)
        return np.array([0.0, 0.0, self.avstand * self.radie]) - seen

    def project(self, seen: np.ndarray, size: float) -> np.ndarray:
        """Picture coordinates in a square of ``size`` px, y down, the model's
        middle in the middle and its radius just inside the square."""
        k = size / (2.0 * self.radie)
        if self.avstand is None:
            s = np.ones(len(seen))
        else:
            d = self.avstand * self.radie
            s = d / (d - seen[:, 2])
        return np.column_stack([size / 2 + seen[:, 0] * s * k, size / 2 - seen[:, 1] * s * k])
