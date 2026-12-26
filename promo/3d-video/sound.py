"""The sound of the 3D film: own music and effects, made here, mixed under the voice.

Usage (from the repo root, after render.py and voice_klon.py --wav):
  python promo/3d-video/sound.py     # out/rmink-3d-sv-16x9-tommy.mp4

Nothing is sampled or borrowed: every tone and noise is computed below. The times of the
effects are the scenes' own clocks, as in film.js; timeline.json places them in the film.
"""

import json
import os
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

OUT = Path(__file__).resolve().parent.parent / "out"
SR = 48000
VOICE = os.environ.get("VOICE", "tommy")  # the voice from voice_klon.py
FILM = os.environ.get("FILM", "")     # FILM=sigurd: the short film of that folder
NAME, HERE = f"3d-{FILM}" if FILM else "3d", Path(__file__).parent / FILM
SCENES = json.loads((HERE / "timeline.json").read_text())
START, LEN = {}, 0.0
for s in SCENES:
    START[s["name"]] = LEN
    LEN += (s["to"] - s["from"]) / s["rate"]
N = int(SR * LEN)
rng = np.random.default_rng(4)
music, fx = np.zeros((2, N)), np.zeros((2, N))


def band(x, lo=None, hi=None, order=2):
    if lo:
        x = sosfilt(butter(order, lo, "high", fs=SR, output="sos"), x)
    if hi:
        x = sosfilt(butter(order, hi, "low", fs=SR, output="sos"), x)
    return x


def put(bus, t, x, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= N:
        return
    x = x[: N - i] * gain
    bus[0, i : i + len(x)] += x * np.sqrt((1 - pan) / 2)
    bus[1, i : i + len(x)] += x * np.sqrt((1 + pan) / 2)


def hit(clock, x, gain=1.0, pan=0.0):
    """An effect at a scene's own time."""
    s = next((s for s in SCENES if s["from"] - 0.01 <= clock < s["to"]), None)
    if s is None and FILM:     # a scene that the short film leaves out
        return
    put(fx, START[s["name"]] + (clock - s["from"]) / s["rate"], x, gain, pan)


def times(d):
    return np.arange(int(d * SR)) / SR


def hz(n):
    return 440 * 2 ** ((n - 69) / 12)


# ---- music: 96 beats a minute, a bar is 2.5 s
CHORDS = [(45, [57, 60, 64, 71]), (41, [57, 60, 65, 67]), (48, [55, 60, 64, 71]), (43, [55, 59, 62, 69])]
BEAT = 0.625


def pad(notes, d):
    t = times(d + 1.6)
    env = np.minimum(t / 1.2, 1) * np.clip((d + 1.6 - t) / 1.6, 0, 1)
    out = []
    for side in (-1, 1):
        x = sum(np.sin(2 * np.pi * hz(n) * (1 + side * 0.0012) * t + h) / h**1.7 for n in notes for h in (1, 2, 3, 4))
        out.append(band(x, 90, 1800) * env * (0.85 + 0.15 * np.sin(2 * np.pi * 0.2 * t + side)))
    return out


def pluck(n, d=1.1):
    t = times(d)
    return (np.sin(2 * np.pi * hz(n) * t) + 0.35 * np.sin(4 * np.pi * hz(n) * t) * np.exp(-9 * t)) * np.exp(-4.5 * t) * np.minimum(t / 0.004, 1)


def bass(n, d):
    t = times(d)
    return np.tanh(1.6 * np.sin(2 * np.pi * hz(n) * t)) * np.minimum(t / 0.02, 1) * np.clip((d - t) / 0.12, 0, 1)


def kick():
    t = times(0.34)
    return np.sin(2 * np.pi * (46 * t + 5.5 * (1 - np.exp(-28 * t)))) * np.exp(-11 * t)


def hat():
    t = times(0.07)
    return band(rng.standard_normal(len(t)), 7000) * np.exp(-60 * t)


def energy(t):
    """How full the music is: quiet hook, building through the worlds, still before the finale."""
    g = START
    if FILM:
        return float(np.interp(t, [0, 3.2, 12, LEN * 0.5, g["slut"] - 1, g["slut"], LEN], [.3, .2, .5, .8, .8, .95, .7]))
    return float(np.interp(t, [0, 3.2, g["ink"], g["skola"], g["bygg"], g["kalender"], g["karta"], g["karta"] + 5, g["karta"] + 7, g["karta"] + 12, g["konsult"], g["final"], g["fraga"] - 1.4, g["fraga"] - .5, g["fraga"] - .3, g["fraga"] + 1.2, g["slut"] - 1, g["slut"], LEN],
                           [.3, .2, .3, .5, .65, .8, .8, .3, .3, .75, .8, .95, .5, 0, 1, .4, .5, .95, .7]))


for bar in range(int(LEN / (4 * BEAT))):
    t0 = bar * 4 * BEAT
    root, notes = CHORDS[bar % 4]
    e = energy(t0)
    left, right = pad(notes, 4 * BEAT)
    put(music, t0, left, 0.05, -0.7)
    put(music, t0, right, 0.05, 0.7)
    if e > 0.2:
        for k in range(8):
            put(music, t0 + k * BEAT / 2, pluck([*notes, notes[1] + 12][(k * 3) % 5] + 12), 0.05 * e, 0.6 * np.sin(k * 1.7 + bar))
    if e > 0.4:
        for k in (0, 1.5, 2, 3.5):
            put(music, t0 + k * BEAT, bass(root - 12, 0.5), 0.13 * e)
    if e > 0.45:
        for k in range(4):
            put(music, t0 + k * BEAT, kick(), 0.3 * e)
            put(music, t0 + (k + 0.5) * BEAT, hat(), 0.05 * e, 0.3)


# ---- effects
def whoosh(d=1.2, lo=300, hi=5000, peak=0.6):
    t = times(d)
    n, f = rng.standard_normal(len(t)), t / d
    shape = np.where(f < peak, (f / peak) ** 2, ((1 - f) / (1 - peak)) ** 1.5)
    return (band(n, lo, hi * 0.35) * (1 - shape) + band(n, lo * 2, hi) * shape) * shape


def riser(d):
    t = times(d)
    f = t / d
    return (band(rng.standard_normal(len(t)), 500, 7000) * 0.6 + np.sin(2 * np.pi * (110 * t + 330 * t**2 / (2 * d)))) * f**2.4


def scratch(d):
    t = times(d)
    n = band(rng.standard_normal(len(t)), 1800, 6500)
    strokes = 0.45 + 0.55 * np.abs(np.sin(2 * np.pi * 3.1 * t + 0.6 * np.sin(5 * t)))
    return n * strokes * np.minimum(t / 0.02, 1) * np.clip((d - t) / 0.04, 0, 1)


def chime(notes, d=2.2, step=0.07):
    x = np.zeros(int((d + step * len(notes)) * SR))
    for i, n in enumerate(notes):
        t = times(d)
        y = sum(np.sin(2 * np.pi * hz(n) * r * t) * g for r, g in ((1, 1), (2.76, 0.25), (5.4, 0.1))) * np.exp(-3.2 * t)
        a = int(i * step * SR)
        x[a : a + len(y)] += y * np.minimum(t / 0.003, 1)
    return x


def thud(f=52, d=0.8):
    t = times(d)
    return np.sin(2 * np.pi * (f * t + 3 * (1 - np.exp(-20 * t)))) * np.exp(-6 * t) + band(rng.standard_normal(len(t)), 80, 900) * np.exp(-24 * t) * 0.6


def pop(f=700):
    t = times(0.16)
    return np.sin(2 * np.pi * (f * t + 260 * t**2 * 6)) * np.exp(-26 * t)


def crackle(d):
    x = np.zeros(int(d * SR))
    for a in rng.uniform(0, d - 0.03, int(d * 16)):
        t = times(0.012)
        x[int(a * SR) : int(a * SR) + len(t)] += rng.standard_normal(len(t)) * np.exp(-420 * t) * rng.uniform(0.2, 1)
    return band(x, 900, 8000) + band(rng.standard_normal(len(x)), 60, 420) * 0.12


def drop():
    t = times(0.5)
    return np.sin(2 * np.pi * (520 * t + 900 * t**2)) * np.exp(-13 * t)


for a, b in [(-18.9, -17.5), (-17.2, -15.9), (-15.7, -14.3), (709.3, 710.8), (713.6, 714.4), (714.6, 714.9), (715, 715.8), (716, 716.3), (200.9, 201.7), (202, 202.5), (202.8, 203.6), (204.2, 205.5), (220.7, 221.7),
             (53.9, 55.7), (55.9, 56.8), (56.95, 57.45), (57.6, 59.3), (261.7, 263), (263.4, 264.6), (84.6, 86), (86.25, 86.7), (87, 88.3), (88.5, 89.4),
             (120.7, 122.2), (122.6, 124.4),
             (724.95, 725.45), (725.6, 726.2), (726.3, 726.56), (726.66, 727.06), (727.14, 727.3), (727.38, 727.52), (727.6, 727.74), (774.9, 775.3), (775.7, 776.2), (779.1, 779.36), (779.48, 779.74), (780.3, 780.56), (780.68, 780.94), (786.4, 786.66), (786.78, 787.04), (752.2, 752.5), (752.65, 752.95), (755.2, 756.2), (756.5, 757.5), (757.8, 758.8), (500.6, 502), (502.1, 502.95), (503.05, 503.9), (511, 512.9)]:  # fmt: skip
    hit(a, scratch(b - a), 0.05, 0.25)
for a in (101 + i * 0.72 for i in range(5)):
    hit(a, scratch(0.16), 0.06, 0.2)
    hit(a + 0.24, scratch(0.16), 0.06, 0.2)
for before, s in zip(SCENES, SCENES[1:-1], strict=False):
    if s["name"].startswith("in-"):     # to the next area: the sheet sweeps in, the stone lands, and the sheet leaves
        put(fx, START[s["name"]] - 0.5, whoosh(0.9, 200, 5000, 0.7), 0.16, -0.3)
        put(fx, START[s["name"]] + 0.02, thud(62, 0.7), 0.24)
        put(fx, START[s["name"]] + 0.1, chime([69, 76, 81], 1.8), 0.035)
    elif before["name"].startswith("in-"):
        put(fx, START[s["name"]] - 0.1, whoosh(0.9, 300, 6000, 0.4), 0.14, 0.3)
    else:
        put(fx, START[s["name"]] - 0.65, whoosh(1.3), 0.13, rng.uniform(-0.4, 0.4))   # to the next page
for a in (59.7, 206.2, 222.4, 266.4, 96.4, 504.2, 724.6, 754.3, 777.4, 781.6, 785.3, 510.3, 513.4, 641.5, 642.6, 643.7, 644.8, 645.9, 647.2):
    hit(a - 0.65, whoosh(1.3), 0.1, rng.uniform(-0.4, 0.4))
put(fx, 0.1, chime([57, 64, 69, 76, 81], 3.4, 0.09), 0.05)
hit(-18.9, thud(44, 1.6), 0.4)
hit(-18.9, chime([69, 76, 81, 88], 3), 0.05)
hit(-14.4, riser(3), 0.05)
for i in range(9):
    hit(300.25 + i * 0.11, pop(420 + i * 70), 0.07, (i % 5 - 2) / 3)
    hit(301.5 + i * 0.24, chime([69 + [0, 3, 5, 7, 10, 12, 15, 17, 19][i]], 0.9), 0.022, (i % 5 - 2) / 3)
hit(303.7, whoosh(1, 400, 5000, 0.7), 0.1)
for i in range(8):   # ways in: the parts, the methods, the tabs, the layers
    hit(600.6 + i * 0.1, pop(400 + i * 45), 0.05, (i % 3 - 1) / 3)
for i in range(4):
    hit(602.35 + i * 0.35, chime([69 + [0, 3, 7, 12][i]], 1.2), 0.04)
for i in range(9):   # the curriculum's nine steps
    hit(740.5 + i * 0.13, pop(300 + i * 55), 0.07, (i - 4) / 6)
hit(742.8, chime([72, 79, 84], 2), 0.05)
for i in range(4):
    hit(743.5 + i * 0.4, whoosh(0.8, 300, 5000, 0.5), 0.09, (i - 1.5) / 2.5)
hit(753, chime([76, 83, 88], 1.6), 0.05)
for i in range(3):   # Götaland, Svealand, Norrland
    for k in range(5):
        hit(759.4 + i * 0.75 + k * 0.1, thud(70 + i * 14 + k * 5, 0.25), 0.09, (k - 2) / 5)
hit(762.7, whoosh(1.3, 300, 6000, 0.7), 0.1)
hit(763.5, chime([69, 76, 81, 88], 2.4), 0.045)
hit(620.4, whoosh(1.6, 300, 5000, 0.6), 0.09)
for i in range(5):
    hit(622.3 + i * 0.85, whoosh(0.8, 300, 5000, 0.5), 0.1, (i - 2) / 3)
    hit(622.95 + i * 0.85, pop(440 + i * 70), 0.09, (i - 2) / 3)
    hit(627.35 + i * 0.22, chime([69 + [0, 3, 7, 10, 12][i]], 1.2), 0.035, (i - 2) / 3)
hit(630, whoosh(1.1, 300, 5000, 0.4), 0.1)
for a in (607.3, 631.9, 641.4, 642.5, 643.6, 644.7, 645.8):
    hit(a, pop(700), 0.1, 0.2)
hit(647.9, whoosh(1.6, 200, 4000, 0.6), 0.13)
for i in range(3):
    hit(649 + i * 0.3, pop(480 + i * 90), 0.08)
    hit(652 + i * 1.05, chime([69 + [0, 5, 9][i], 81 + [0, 5, 9][i]], 1.4), 0.045)
hit(655.2, whoosh(0.8, 200, 3000, 0.4), 0.08)
for i in range(4):   # the garage: four stacks land, layer by layer
    for k in range(3 if i < 3 else 2):
        hit(505.08 + i * 0.7 + k * 0.17, thud(74 - k * 8, 0.45), 0.13, (i - 1.5) / 3)
    hit(505.5 + i * 0.7, pop(460 + i * 80), 0.07, (i - 1.5) / 3)
hit(512.7, chime([76, 83], 1.8), 0.05)
for i in range(3):
    hit(513.95 + i * 0.42, thud(66 - i * 8, 0.8), 0.24)
hit(515.6, whoosh(0.8, 120, 1200, 0.6), 0.1)
hit(516.2, thud(44, 1), 0.2)
hit(520.1, whoosh(1.3, 90, 1200, 0.6), 0.14)
hit(520.9, whoosh(1.5, 500, 6000, 0.7), 0.1)
hit(522.4, chime([69, 76, 81], 2), 0.05)
hit(523.4, whoosh(1.9, 200, 4000, 0.6), 0.14)
for i in range(6):
    hit(524.6 + i * 0.16, pop(480 + i * 70), 0.06, (i - 2.5) / 4)
hit(527.7, whoosh(1, 300, 5000, 0.4), 0.1)
hit(529.3, pop(420), 0.13)
hit(530.5, pop(640), 0.13)
# What Sigurd is: the model gathers, seven nodes, three ways to see them, the change, down into the tablet
hit(900.2, whoosh(1.6, 300, 5000, 0.5), 0.09, 0.3)
hit(903.7, riser(1.0), 0.035)
for i in range(7):
    hit(904.3 + i * 0.38, pop(440 + i * 50), 0.08, (i - 3) / 6)
for a in (908.5, 910, 911.7, 913.3):
    hit(a, whoosh(0.8, 400, 6000, 0.5), 0.09, 0.3)
hit(914.1, chime([69, 74], 1.4), 0.05)
for i in range(4):
    hit(914.7 + i * 0.27, pop(520 + i * 70), 0.07, 0.4)
hit(915.7, pop(700), 0.09, 0.2)
hit(916.75, thud(90, 0.35), 0.1)
hit(918.1, whoosh(1.2, 5000, 300, 0.6), 0.12)
hit(919.1, chime([69, 76, 81], 1.8), 0.05)
hit(696.7, whoosh(1.2), 0.1, 0.3)
for a, n, pan in ((699.0, 480, -0.2), (699.35, 560, -0.4), (699.7, 640, -0.4)):   # the PDF, the PNG and the SVG land
    hit(a, whoosh(0.5, 500, 5000, 0.6), 0.06, pan)
    hit(a + 0.35, pop(n), 0.09, pan)
hit(701.4, riser(1.5), 0.045)
for i in range(6):
    hit(703.2 + i * 0.13, pop(440 + i * 60), 0.08, (i - 2.5) / 4)
hit(705.3, chime([76, 83, 88], 1.8), 0.05)
hit(706.2, whoosh(2.6, 700, 9000, 0.5), 0.11, 0.3)
for a in rng.uniform(706.6, 708.7, 50):
    hit(a, pop(rng.uniform(1100, 2600)), 0.012, rng.uniform(-0.8, 0.8))
hit(711.3, whoosh(1.6, 3000, 400, 0.6), 0.08)
hit(712.9, thud(90, 0.35), 0.1)
for i in range(3):
    hit(206.6 + i * 0.36, chime([76 + i * 2], 1.2), 0.05)
hit(207.7, thud(110, 0.35), 0.12)
for i in range(3):
    hit(208.7 + i * 0.32, pop(480 + i * 110), 0.12, (i - 1) * 0.4)
for i in range(24):
    k, s = i % 8, i // 8
    hit(209.82 + k * 0.09 + s * 0.13, chime([95 + rng.integers(0, 5)], 0.35), 0.016, (s - 1) * 0.5)
    if k:
        hit(211.75 + s * 0.75 + k * 0.055, chime([93 + k], 0.4), 0.022, (s - 1) * 0.5)
for i in range(3):
    hit(211.7 + i * 0.75, whoosh(0.8, 500, 5000), 0.05, (i - 1) * 0.4)
hit(213.6, chime([72, 79], 1.4), 0.045)
hit(214.7, chime([76, 83, 88], 2), 0.055)
hit(216.3, riser(1.3), 0.03)
hit(217.6, chime([69, 76, 83], 2.5), 0.04)
hit(222.55, chime([76, 80, 83, 88], 2.4), 0.06)
hit(260.05, whoosh(0.8, 500, 4000), 0.05)
hit(264.7, pop(520), 0.1)
hit(266.9, riser(1.3), 0.03)
hit(268.1, chime([72, 79, 84], 2), 0.045)
hit(64.4, whoosh(2.4, 90, 1500, 0.8), 0.24)
for a, f in ((66.8, 60), (67.2, 48), (67.9, 70), (69.6, 42)):
    hit(a, thud(f), 0.33)
hit(68, crackle(11), 0.09)
hit(68.4, band(rng.standard_normal(int(2.4 * SR)), 3000) * np.exp(-1.7 * times(2.4)), 0.03)   # water on the stones
hit(73.9, whoosh(1.3, 120, 900, 0.5), 0.16)
hit(75.3, chime([72, 79, 84], 2), 0.045)
for i in range(3):
    hit(90.2 + i * 0.55, whoosh(1.3, 500, 6000), 0.07, 0.4)
    hit(91.5 + i * 0.55, pop(760 + i * 120), 0.1, 0.6)
for i in range(2):
    hit(93.6 + i * 0.5, whoosh(1.3, 500, 6000), 0.07, 0.2)
    hit(94.9 + i * 0.5, pop(620 + i * 120), 0.1, 0)
for i in range(5):
    hit(101.45 + i * 0.72, pop(620 + i * 90), 0.08, 0.2)
    hit(107.4 + i * 0.16, pop(900 + i * 110), 0.06, 0.2)
    hit(109.4 + i * 0.14, pop(1100 + i * 110), 0.05, 0.2)
hit(104.6, whoosh(1.5, 120, 2200, 0.7), 0.14)
hit(106.6, riser(1.6), 0.04)
for a in (113.9, 125.6):
    hit(a, whoosh(2, 60, 700, 0.6), 0.32)
    for q in rng.uniform(0.1, 1.7, 34):
        hit(a + q, thud(rng.uniform(80, 170), 0.18), 0.035, rng.uniform(-0.8, 0.8))
hit(117.4, drop(), 0.13)
hit(119.45, whoosh(1.2, 900, 9000, 0.12), 0.2)
hit(119.45, thud(40, 1.4), 0.35)
for i in range(4):
    hit(124.3 + i * 0.62, pop(440), 0.12)
hit(126.6, riser(1.8), 0.035)
hit(128.5, chime([76, 81], 1.6), 0.05)
hit(770.2, whoosh(1.4, 300, 5000, 0.6), 0.11)   # preparedness: the articles, the marks, the needs
for i in range(8):
    hit(770.5 + i % 4 * 0.13 + i // 4 * 0.24, pop(440 + i * 45), 0.05, (i % 4 - 1.5) / 3)
hit(773.8, whoosh(1, 300, 4000, 0.4), 0.08)
hit(776.3, chime([72, 79], 1.4), 0.04)
for a, tones in ((779.75, [76, 83]), (780.95, [67, 72]), (787.05, [76, 83, 88])):
    hit(a, chime(tones, 1.6), 0.045)
for i in range(3):
    hit(777.7 + i * 0.15, pop(380 + i * 60), 0.05)
for i in range(5):
    hit(781.9 + i * 0.16, thud(58 + i * 12, 0.3), 0.12)
hit(139.2, whoosh(1.4, 300, 5000, 0.6), 0.12)
for i in range(8):   # the eight areas, and each step to the next angle
    hit(139.5 + i * 0.13, pop(420 + i * 50), 0.05, (i % 4 - 1.5) / 2)
    for a in (142.2, 143.9, 145.6):
        hit(a + i * 0.1, pop(620 + i * 60), 0.05, (i % 4 - 1.5) / 2)
hit(145.7, chime([64, 71, 76], 2.4), 0.045)
for i in range(5):
    hit(152.3 + i * 0.22, thud(60 + i * 12, 0.4), 0.18)
for a in (154.1, 155.3, 156.6):
    hit(a, thud(46, 0.3), 0.16)                    # the one that runs out first
    hit(a + 0.2, thud(42, 0.3), 0.11)
hit(159.7, whoosh(2.6, 200, 4000, 0.5), 0.15)
hit(161.6, chime([69, 72, 76, 81, 84], 2.4, 0.12), 0.035)
for i in range(5):
    hit(720.5 + i * 0.16, pop(420 + i * 60), 0.07, (i - 2) / 4)
hit(724.05, chime([76, 83, 88], 1.8), 0.05)
hit(728.5, whoosh(1.4, 300, 5000, 0.6), 0.12)
for i in range(8):
    hit(728.8 + i % 4 * 0.12 + i // 4 * 0.2, pop(480 + i * 45), 0.05, (i % 4 - 1.5) / 3)
for i in range(9):
    hit(166.6 + i * 0.13, whoosh(0.8, 500, 5000), 0.055, (i - 4) / 5)
for i in range(8):   # the question: the empty stones, then each idea drawn
    hit(431.3 + i * 0.09, pop(360 + i * 45), 0.05, (i - 3.5) / 4)
    if i < 7:
        hit(432.6 + i * 0.68, scratch(0.55), 0.035, (i - 3.5) / 4)
        hit(432.6 + i * 0.68, chime([69 + [0, 3, 7, 10, 12, 15, 19][i]], 1), 0.03, (i - 3.5) / 4)
hit(437.4, chime([69, 76, 81, 88], 2.4), 0.05)
hit(170.4, riser(2.3), 0.13)
hit(172.7, thud(36, 3), 0.75)
hit(172.7, whoosh(3, 300, 9000, 0.03), 0.28)
hit(172.8, chime([57, 64, 69, 76, 81, 88], 4, 0.05), 0.055)

# ---- a room around it all
t = times(2.8)
for bus, wet in ((music, 0.3), (fx, 0.35)):
    for c in range(2):
        ir = band(rng.standard_normal(len(t)), 250, 5200) * np.exp(-2.6 * t)
        bus[c] += wet * fftconvolve(bus[c], ir / np.sqrt((ir**2).sum()))[:N]
fade = np.minimum(np.arange(N) / SR / 1.5, 1) * np.clip((LEN - 0.05 - np.arange(N) / SR) / 2.2, 0, 1)
for name, bus in (("music", music), ("fx", fx)):
    x = np.tanh(bus * fade * 1.1)
    wavfile.write(OUT / f"{NAME}-{name}.wav", SR, (x.T * 32000).astype(np.int16))

video, voice, final = OUT / f"rmink-{NAME}-sv-16x9.mp4", OUT / f"{FILM or '3d-video'}-{VOICE}.wav", OUT / f"rmink-{NAME}-sv-16x9-{VOICE}.mp4"
seconds = [float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)])) for f in (video, voice)]
if max(abs(q - LEN) for q in seconds) > 0.5 or voice.stat().st_mtime < (HERE / "voice.json").stat().st_mtime:
    raise SystemExit(f"film {seconds[0]:.1f} s, voice {seconds[1]:.1f} s, timeline {LEN:.1f} s: render first, then speak, then mix")
graph = ("[1:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:LENGTH,loudnorm=I=-16:TP=-2:LRA=8,aresample=48000,asplit=3[v][k1][k2];"
         "[2:a]loudnorm=I=-24:TP=-4:LRA=14,aresample=48000[m];[m][k1]sidechaincompress=threshold=0.03:ratio=5:attack=60:release=500[md];"
         "[3:a]volume=0.9[f];[f][k2]sidechaincompress=threshold=0.05:ratio=2.5:attack=30:release=350[fd];"
         "[v][md][fd]amix=inputs=3:normalize=0,volume=2.4dB,alimiter=limit=0.8:level=false,atrim=0:LENGTH[a]").replace("LENGTH", f"{LEN:.3f}")  # fmt: skip
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(voice), "-i", str(OUT / f"{NAME}-music.wav"), "-i", str(OUT / f"{NAME}-fx.wav"),
                "-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-ar", "48000",
                "-t", f"{LEN:.3f}", "-movflags", "+faststart", str(final)], check=True)  # fmt: skip
print(final)
