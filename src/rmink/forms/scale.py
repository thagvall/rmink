"""From a place along an axis to a value and back.

``t`` runs from 0 at the start of the axis to 1 at its end. A linear scale
spreads its first to last tick evenly; a log scale does the same with the
logarithm, for money; a step scale puts its ticks at equal distances whatever
their values (0, 3, 6, 12, 24, 36 months) and is linear between two of them.
"""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel


class Scale(BaseModel):
    kind: Literal["linear", "log", "steps"] = "linear"
    ticks: list[float]
    labels: list[str] = []  # one per tick; made from the values when empty
    unit: str = ""
    snap: float = 0.0  # round a read value to a multiple of this; 0 leaves it

    def position(self, value: float) -> float:
        lo, hi = self.ticks[0], self.ticks[-1]
        if self.kind == "log":
            t = (math.log10(max(value, lo)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
        elif self.kind == "steps":
            t = self._step_position(value)
        else:
            t = (value - lo) / (hi - lo)
        return min(max(t, 0.0), 1.0)

    def value(self, t: float) -> float:
        t = min(max(t, 0.0), 1.0)
        lo, hi = self.ticks[0], self.ticks[-1]
        if self.kind == "log":
            v = 10 ** (math.log10(lo) + t * (math.log10(hi) - math.log10(lo)))
            return _significant(v, 2)
        if self.kind == "steps":
            at = t * (len(self.ticks) - 1)
            i = min(int(at), len(self.ticks) - 2)
            v = self.ticks[i] + (at - i) * (self.ticks[i + 1] - self.ticks[i])
        else:
            v = lo + t * (hi - lo)
        return round(v / self.snap) * self.snap if self.snap else round(v, 2)

    def _step_position(self, value: float) -> float:
        n = len(self.ticks) - 1
        for i in range(n):
            a, b = self.ticks[i], self.ticks[i + 1]
            if value <= b or i == n - 1:
                return (i + (value - a) / (b - a)) / n
        return 1.0

    def tick_positions(self) -> list[tuple[float, str]]:
        labels = self.labels or [number(v) for v in self.ticks]
        return [(self.position(v), s) for v, s in zip(self.ticks, labels, strict=True)]

    def text(self, value: float) -> str:
        """'350 tkr', '4,5', '18 mån'."""
        if self.unit == "kr":
            return money(value)
        return f"{number(value)} {self.unit}".strip()


def _significant(v: float, digits: int) -> float:
    if v == 0:
        return 0.0
    k = digits - 1 - math.floor(math.log10(abs(v)))
    return round(v, k) if k > 0 else float(round(v / 10**-k) * 10**-k)


def number(v: float) -> str:
    """Swedish: a decimal comma, and no decimals on a whole number."""
    if abs(v - round(v)) < 1e-9:
        return f"{round(v):,}".replace(",", " ")
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def money(v: float) -> str:
    if v >= 1_000_000:
        return f"{number(round(v / 1_000_000, 2))} Mkr"
    if v >= 1_000:
        return f"{number(round(v / 1_000, 1))} tkr"
    return f"{number(v)} kr"
