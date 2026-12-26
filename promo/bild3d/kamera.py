"""Räkna ut var kameran stod och hur stort motivet är, ur punkter avlästa i en bild.

`punkt(p)` ger punkterna i rummet (n, 3) för motivets egna mått p, i samma ordning som
`bild` (n, 2, pixlar). Kameran är sex tal och en brännvidd; bildens mitt antas vara optisk mitt.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares


@dataclass
class Kamera:
    plats: np.ndarray  # i motivets rum, z uppåt
    vrid: float  # radianer: 0 tittar längs +y
    luta: float  # uppåt positivt
    rulla: float
    f: float  # pixlar
    storlek: tuple[int, int]

    def axlar(self):
        cv, sv, cl, sl = np.cos(self.vrid), np.sin(self.vrid), np.cos(self.luta), np.sin(self.luta)
        fram = np.array([-sv * cl, cv * cl, sl])
        hoger = np.array([cv, sv, 0.0])
        upp = np.cross(hoger, fram)
        c, s = np.cos(self.rulla), np.sin(self.rulla)
        return c * hoger + s * upp, c * upp - s * hoger, fram

    def bild(self, p):
        h, u, fr = self.axlar()
        d = np.asarray(p, float) - self.plats
        z = np.maximum(d @ fr, 1e-3)
        return np.column_stack([self.storlek[0] / 2 + self.f * (d @ h) / z, self.storlek[1] / 2 - self.f * (d @ u) / z])


def _kam(v, storlek, mal, r0):
    vrid, luta, rulla, dx, dz, logd, logf = v
    fram = np.array([-np.sin(vrid) * np.cos(luta), np.cos(vrid) * np.cos(luta), np.sin(luta)])
    hoger = np.array([np.cos(vrid), np.sin(vrid), 0.0])
    plats = np.asarray(mal, float) - fram * r0 * np.exp(logd) + hoger * dx * r0 + np.array([0, 0, dz * r0])
    return Kamera(plats, vrid, luta, rulla, storlek[0] * np.exp(logf), storlek)


def losning(punkt, bild, p0, storlek, mal, r0, vikt=None, forvantat=None, kast=2.0):
    """Ger (kamera, mått, fel i pixlar per punkt, osäkerhet per mått)."""
    bild, p0 = np.asarray(bild, float), np.asarray(p0, float)
    vikt = np.ones(len(bild)) if vikt is None else np.asarray(vikt, float)
    skala = np.maximum(np.abs(p0), 1e-3)

    def fel(v):
        k = _kam(v[:7], storlek, mal, r0)
        r = ((k.bild(punkt(v[7:] * skala)) - bild) * vikt[:, None]).ravel()
        extra = [v[2] * 20, (v[6] - 0.2) * 0.5]  # rak horisont och vanlig brännvidd, svagt
        if forvantat is not None:
            extra += list(forvantat(v[7:] * skala, k))
        return np.r_[r, extra]

    bast = None
    for vrid in np.radians(np.arange(0, 360, 15)):
        for logf in (0.0, 0.6):
            v0 = np.r_[vrid, 0, 0, 0, 0, 1.3, logf, p0 / skala]
            s = least_squares(fel, v0, loss="soft_l1", f_scale=kast, x_scale="jac", max_nfev=60)
            if bast is None or s.cost < bast.cost:
                bast = s
    s = least_squares(fel, bast.x, loss="soft_l1", f_scale=kast, x_scale="jac", max_nfev=500)
    k = _kam(s.x[:7], storlek, mal, r0)
    p = s.x[7:] * skala
    avst = np.hypot(*(k.bild(punkt(p)) - bild).T)
    cov = np.linalg.pinv(s.jac.T @ s.jac) * max(1.0, 2 * s.cost / max(1, len(s.fun) - len(s.x)))
    return k, p, avst, np.sqrt(np.diag(cov))[7:] * skala
