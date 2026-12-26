"""Avläsningen av templet: ringar med åtta hörn. Z A B C är hörnen från vänster till höger i bilden."""

import json
from pathlib import Path

import numpy as np

from kamera import losning

UT = Path(__file__).resolve().parents[2] / "output" / "bild3d" / "tempel"
RING = {  # namn: (gissad radie, gissad höjd, {hörn: pixel})
    "terrass2": (10, 0, dict(Z=(73, 333), A=(175, 345), B=(307, 332), C=(349, 307))),
    "terrass2u": (10, -1, dict(A=(175, 358), B=(307, 344))),
    "pelare2": (9.3, 0, dict(Z=(83, 325), A=(178, 341), B=(301, 330), C=(340, 306))),
    "takfot3": (12, 7, dict(Z=(64, 267), A=(177, 268), B=(307, 262), C=(352, 253))),
    "terrass3": (9, 9, dict(Z=(93, 234), A=(179, 236), B=(289, 232), C=(328, 227))),
    "terrass3u": (9, 8, dict(A=(179, 247), B=(289, 242))),
    "pelare3": (8.5, 9, dict(Z=(99, 232), A=(182, 233), B=(281, 230), C=(319, 226))),
    "takfot2": (10, 14, dict(Z=(84, 176), A=(178, 171), B=(287, 172), C=(330, 177))),
    "vagg4": (6.5, 16, dict(Z=(120, 158), A=(186, 158), B=(262, 158), C=(294, 162))),
    "vagg4o": (6.5, 19, dict(Z=(120, 138), A=(186, 131), B=(262, 131), C=(294, 139))),
    "takfot1": (9, 20, dict(Z=(97, 113), A=(180, 104), B=(281, 107), C=(319, 121))),
    "hals": (1.3, 25, dict(Z=(192, 64), C=(218, 64))),
    "takfot4": (13, -5, dict(B=(327, 373), C=(371, 337))),
    "tak4o": (10, -3, dict(B=(304, 353), C=(346, 323))),
}
TOPP = (205, 30)
NAMN = list(RING)
P0 = np.array([22.5] + [v for n in NAMN for v in RING[n][:2]] + [28.0])
VAR = [(i, "ZABC".index(h), px) for i, n in enumerate(NAMN) for h, px in RING[n][2].items()]


def punkt(p):
    ut = []
    for i, h, _ in VAR:
        a = np.radians(p[0] + 45 * h)
        r, z = p[1 + 2 * i], p[2 + 2 * i]
        ut.append((r * np.cos(a), r * np.sin(a), z))
    return np.array([*ut, (0, 0, p[-1])])


def fast(p, _):  # skala och nollhöjd: terrassen är 10 enheter till hörnet
    return [(p[1] - 10) * 100, p[2] * 100]


if __name__ == "__main__":
    k, p, fel, osak = losning(punkt, [v[2] for v in VAR] + [TOPP], P0, (640, 427), (0, 0, 10), 10, forvantat=fast)
    print(f"fel i bilden: median {np.median(fel):.1f} px, störst {fel.max():.1f} px av 640")
    print("kamera", k.plats.round(1), "luta", round(np.degrees(k.luta), 1), "rulla", round(np.degrees(k.rulla), 1), "f", round(k.f), "hörn", round(p[0], 1))
    for i, n in enumerate(NAMN):
        print(f"{n:10s} r {p[1+2*i]:6.2f} ±{osak[1+2*i]:.2f}   z {p[2+2*i]:6.2f} ±{osak[2+2*i]:.2f}  fel", [round(float(f), 1) for f, v in zip(fel, VAR) if v[0] == i])
    print("topp z", p[-1].round(2))
    (UT / "matt.json").write_text(json.dumps({
        "kamera": dict(plats=k.plats.tolist(), axlar=[a.tolist() for a in k.axlar()], f=k.f, storlek=k.storlek),
        "horn": float(p[0]), "topp": float(p[-1]),
        "ringar": {n: [float(p[1 + 2 * i]), float(p[2 + 2 * i])] for i, n in enumerate(NAMN)}}, indent=1))
