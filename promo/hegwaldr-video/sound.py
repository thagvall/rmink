"""The sound of the Hegwaldr film, all of it computed here: drums, drone, lyre, hammer, axe, fire and wind.

    .venv/bin/python promo/hegwaldr-video/sound.py       # out/hegwaldr-film-sv-16x9-tommy.mp4

After render.py and voice_klon.py --wav. 80 beats a minute; the blows of film.js fall on the beat.
"""
import os
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

HERE = Path(__file__).resolve().parent; OUT = HERE.parent / "out"; TMP = OUT / "hegwaldr"
SR, LEN, BEAT = 48000, 75.0, .75
FUNT, MORE = 24., 15.                     # the font scene, as in film.js. Times below are the film's without it; at() gives the real ones
at = lambda t: t if t < FUNT else t + MORE
N = int(SR * LEN); rng = np.random.default_rng(7); music, fx = np.zeros((2, N)), np.zeros((2, N))
T = lambda d: np.arange(int(d * SR)) / SR
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
noise = lambda d: rng.standard_normal(int(d * SR))


def band(x, lo=None, hi=None, o=2):
    if lo: x = sosfilt(butter(o, lo, "high", fs=SR, output="sos"), x)
    if hi: x = sosfilt(butter(o, hi, "low", fs=SR, output="sos"), x)
    return x


def put(bus, t, x, gain=1., pan=0.):
    i = int(t * SR)
    if i >= N or i < 0: return
    x = x[:N - i] * gain; bus[0, i:i + len(x)] += x * np.sqrt((1 - pan) / 2); bus[1, i:i + len(x)] += x * np.sqrt((1 + pan) / 2)


# ---- instruments
def drum(f=52, d=1.3, skin=.5):
    t = T(d); return np.tanh(1.5 * np.sin(2 * np.pi * (f * t + f * .055 * (1 - np.exp(-24 * t))))) * np.exp(-4.2 * t) + band(noise(d), 120, 1500) * np.exp(-32 * t) * skin


def bowed(n, d, bright=1500):              # a bowed lyre: slow bow, a little rough
    t = T(d); vib = 1 + .003 * np.sin(2 * np.pi * 4.7 * t + n) * np.minimum(t / 1.2, 1); ph = 2 * np.pi * np.cumsum(hz(n) * vib) / SR
    x = sum(np.sin(h * ph + h * h) / h ** 1.15 for h in range(1, 13)); env = np.minimum(t / .5, 1) * np.clip((d - t) / .7, 0, 1)
    return band(x * (1 + .16 * band(noise(d), None, 24) * 6), 110, bright) * env


def lyre(n, d=1.8):                        # a plucked string (Karplus and Strong)
    p = int(SR / hz(n)); b = band(rng.standard_normal(p), None, 5200); b -= b.mean(); out = np.zeros(int(d * SR)); 
    for i in range(0, len(out), p):
        k = min(p, len(out) - i); out[i:i + k] = b[:k]; b = .4985 * (b + np.roll(b, 1))
    return out * np.exp(-1.1 * T(d))[:len(out)]


def horn(n, d):
    t = T(d); s = np.minimum(t / .45, 1); ph = 2 * np.pi * np.cumsum(hz(n) * (1 - .03 * np.exp(-6 * t))) / SR; return band(np.tanh(2.2 * s * sum(np.sin(h * ph) / h for h in range(1, 8))), 70, 1150) * s * np.clip((d - t) / .9, 0, 1)


# ---- music, D minor without its third for long: (root, drone fifth, notes of the lyre)
BARS = [(38, 45, [62, 69, 74, 69, 65, 69]), (38, 45, [62, 69, 72, 69, 65, 64]), (34, 41, [58, 65, 70, 65, 62, 65]), (36, 43, [60, 67, 72, 67, 64, 67])]
def force(t): return float(np.interp(t, [0, 3, 6, 12, 18, 21, 21.2, 23.9, 24, 33, 33.2, 36, 36.7, 37.5, 41, 43.4, 43.5, 45, 47.2, 51, 55.4, 55.6, 60], [.1, .2, .4, .55, .75, .8, .3, .4, 1, 1, .45, .5, 1, .8, .9, 1, 1, .7, .5, .55, .6, .9, .4]))
for bar in range(25):                     # t0: the film's own clock, or None in the font scene; b0: where the bar lies
    b0, extra = bar * 3., 8 <= bar < 13; t0 = 18. if extra else b0 if bar < 8 else b0 - MORE; root, fifth, tune = BARS[(0, 1, 2, 2, 3)[bar - 8] if extra else int(t0 // 3) % 4]; e = (.3, .5, .6, .7, .62)[bar - 8] if extra else force(t0 + .1)
    for n, g, pan in ((root, .075, -.3), (fifth, .05, .3), (root + 12, .035, 0)): put(music, b0 - .3 if bar else 0, bowed(n, 3.9), g * (.5 + .6 * e), pan)
    if t0 >= 3:
        for k in range(8 if e > .5 else 4):
            step = BEAT / 2 if e > .5 else BEAT
            put(music, b0 + k * step, lyre(tune[k * (1 if k < 6 else -1) % 6]), .085 * (.6 + .5 * e), .45 * np.sin(k * 2.1 + bar))
    if (t0 >= 6 and t0 < 21) and bar not in (8, 12):
        for b, g in ((0, 1), (2.5, .55)): put(music, b0 + b * BEAT, drum(48), .20 * (.5 + e) * g)
    if 24 <= t0 < 33 or 39 <= t0 < 45:
        for b, f, g in ((0, 46, 1.2), (.75, 60, .5), (1.5, 60, .6), (2, 48, 1), (2.75, 66, .45), (3, 60, .7), (3.5, 66, .55)): put(music, b0 + b * BEAT, drum(f, 1.0), .25 * g, .25 * np.sin(b * 3))
    if t0 in (33., 36.):
        for b in (0, .5, 2, 2.5) if t0 == 33 else (0, .5): put(music, b0 + b * BEAT, drum(44, 1.2, .2), .17)      # a heartbeat while time runs slowly
    if 45 <= t0 < 54:
        for b in (0, 2): put(music, b0 + b * BEAT, drum(46), .17)
for t0, n, d, g in ((21.1, 50, 2.9, .06), (24, 45, 3, .075), (24, 38, 3, .08), (27, 50, 2.6, .04), (40.4, 45, 2.9, .05), (43.5, 50, 3.4, .08), (43.5, 38, 3.4, .08), (43.5, 57, 3.4, .04), (51, 50, 3.4, .04), (55.5, 50, 4.2, .055), (55.5, 57, 4.2, .04), (55.5, 38, 4.2, .06)): put(music, at(t0), horn(n, d), g)
for i, n in enumerate((62, 65, 69, 74, 77, 81)): put(music, 21.1 + i * .36, lyre(n, 2.6), .13, (i - 2.5) / 4)          # the light runs through the runes


# ---- effects
def chink(big=1.):                         # iron on iron, and the stone that gives way
    t = T(.7); f = rng.uniform(.985, 1.015); ring = sum(np.sin(2 * np.pi * h * f * t + h) * g * np.exp(-q * t) for h, g, q in ((2350, .5, 24), (3920, .42, 30), (6130, .25, 42), (1240, .3, 38)))
    return (ring + band(noise(.7), 900, 5200) * np.exp(-55 * t) * 1.3 + np.sin(2 * np.pi * 145 * t) * np.exp(-38 * t) * 1.2) * big


def grit(d=.6):
    x = np.zeros(int(d * SR))
    for a in rng.exponential(.12, 16):
        if a < d - .03: t = T(.02); i = int(a * SR); x[i:i + len(t)] += band(rng.standard_normal(len(t)), 1800, 9000) * np.exp(-260 * t) * rng.uniform(.2, 1)
    return x


def chop(big=1.):                          # an axe in wood
    t = T(.9); return (np.sin(2 * np.pi * (118 * t + 2.2 * (1 - np.exp(-40 * t)))) * np.exp(-15 * t) * 1.5 + band(noise(.9), 350, 3300) * np.exp(-34 * t) * 1.5 + np.sin(2 * np.pi * 415 * t) * np.exp(-30 * t) * .6 + sum(np.sin(2 * np.pi * h * t) * np.exp(-26 * t) for h in (1870, 2710)) * .12) * big


def shieldhit():
    t = T(1.); return np.sin(2 * np.pi * (82 * t + 2 * (1 - np.exp(-30 * t)))) * np.exp(-9 * t) * 1.5 + band(noise(1.), 180, 1900) * np.exp(-24 * t) + sum(np.sin(2 * np.pi * h * t) * np.exp(-9 * t) for h in (812, 1333, 2087)) * .10


def swish(d=.4, lo=500, hi=4200, peak=.7):
    f = T(d) / d; return band(noise(d), lo, hi) * np.where(f < peak, (f / peak) ** 2.5, ((1 - f) / (1 - peak)) ** 1.5)


blows = [k * BEAT for k in range(5, 29)]
for b in blows:
    near = 1.25 if 9 <= b < 12 or 15.75 <= b < 18.75 else .8; near *= .55 if b < 5.2 else 1; near *= 1.5 if b == 21 else 1
    put(fx, b, chink(near), .17, .15); put(fx, b + .03, grit(), .10 * near, .3); put(fx, b - .16, swish(.2, 300, 1800), .05 * near, -.2)
put(fx, 5.25, drum(38, 2.4), .55); put(fx, 5.25, swish(2.2, 200, 5200, .12), .26); put(fx, 21, drum(40, 2.2), .5)
cuts = [k * BEAT for k in range(36, 47)]                                           # the font: big flakes, then fine work
for b in cuts:
    near = 1. if b < 33 else 1.15; put(fx, b, chink(near), .17, .1); put(fx, b + .03, grit(.9 if b < 33 else .5), .17 if b < 33 else .10, .25); put(fx, b - .16, swish(.2, 300, 1800), .04, -.2)
    if b < 33: put(fx, b + .22, drum(74, .4, .2), .09, .3)
for a, d in ((24.1, .55), (24.6, .45), (25.0, .6), (25.5, .4)): put(fx, a, swish(d, 1800, 7500, .5), .05, .1)   # the pen on the paper
put(fx, 26.6, swish(1.7, 300, 6000, .4), .15); put(fx, 36, drum(42, 2.), .30)
for i, n in enumerate((62, 65, 69, 74)): put(music, 36.1 + i * .36, lyre(n, 2.6), .11, (i - 1.5) / 3)
put(fx, 37.6, swish(1.42, 300, 7000, .97), .22)                                     # into the sunrise
for h, g, late in ((24, 1.5, 0), (28.5, 1.1, 0), (30, 1.1, 0), (36.75, 1.7, 0), (43.5, 2., 0)):
    put(fx, at(h), chop(g), .30, .1); put(fx, at(h) - .30, swish(.36), .20, -.3); put(fx, at(h) + .05, grit(.7), .10)
put(fx, at(24), drum(36, 2.6), .6); put(fx, at(36.75), drum(38, 2), .5); put(fx, at(43.5), drum(34, 3), .7)
put(fx, at(35.45), swish(1.35, 90, 1400, .93), .30)
for h in (31.5, 40.5): put(fx, at(h), shieldhit(), .40, .2); put(fx, at(h) - .32, swish(.4, 150, 1500), .22)
x = noise(.5) * np.exp(-9 * T(.5)); put(fx, at(43.53), band(x, 700, 5200), .16, .3)          # the post cracks
put(fx, at(44.2), drum(70, .5), .28, .5); put(fx, at(44.42), drum(84, .3), .12, .55)              # and its top lands
for a in (26.0, 27.2, 29.1, 30.7, 32.3, 37.9, 42.0, 45.0): put(fx, at(a), swish(.5, 250, 1400, .5), .045, rng.uniform(-.3, .3))
for a in (25.4, 30.8, 31.35, 39.95, 40.35, 42.7, 43.4): put(fx, at(a), band(noise(.22), 120, 1300) * np.exp(-20 * T(.22)), .10, rng.uniform(-.2, .2))   # feet
for a in (47.25, 49.1): put(fx, at(a), drum(44, 1.4), .32)
put(fx, at(53.2), swish(1.9, 300, 6000, .4), .16)
# the place itself
def bed(a, b, x, g):
    n = len(x); k = np.minimum(np.arange(n) / SR / .8, 1) * np.clip((n / SR - np.arange(n) / SR) / .5, 0, 1)
    for c in (0, 1): i = int(a * SR); fx[c, i:i + n] += np.roll(x, c * 3111) * k * g
def fire(d):
    x = band(noise(d), 60, 480) * .5 * (1 + .5 * band(noise(d), None, 3) * 18)
    for a in rng.uniform(0, d - .05, int(d * 13)): t = T(.014); i = int(a * SR); x[i:i + len(t)] += rng.standard_normal(len(t)) * np.exp(-380 * t) * rng.uniform(.3, 2.2)
    return band(x, 60, 9000)
def wind(d): t = T(d); return band(noise(d), 160, 850) * (.55 + .3 * np.sin(2 * np.pi * .13 * t) + .15 * np.sin(2 * np.pi * .31 * t + 1))
for a, b in ((5.3, 24), (26.8, 39), (62.25, 64.1), (66, 69.6)): bed(a, b, fire(b - a), .055)
for a, b in ((5.3, 24), (26.8, 39), (39, 62.25), (64.1, 66), (66, 69.6)): bed(a, b, wind(b - a), .035)
for a in (25.1, 27.4, 32.6, 34.1, 38.6, 46.0):                                           # a bird or two at dawn
    for i in range(3): t = T(.11); put(fx, at(a) + i * .15, np.sin(2 * np.pi * (3100 * t + (900 - 500 * i) * t ** 2 * 4)) * np.sin(np.pi * t / .11) ** 2, .010, .7)

t = T(3.0)
for bus, wet in ((music, .34), (fx, .26)):
    for c in range(2): ir = band(rng.standard_normal(len(t)), 220, 4800) * np.exp(-2.3 * t); bus[c] += wet * fftconvolve(bus[c], ir / np.sqrt((ir ** 2).sum()))[:N]
fade = np.minimum(np.arange(N) / SR / .8, 1) * np.clip((LEN - .04 - np.arange(N) / SR) / 1.6, 0, 1)
for name, bus in (("music", music), ("fx", fx)): wavfile.write(TMP / f"{name}.wav", SR, (np.tanh(bus * fade * 1.1).T * 32000).astype(np.int16))
VOICE = os.environ.get("VOICE", "tommy")  # the voice from voice_klon.py
video, voice, final = OUT / "hegwaldr-film-sv-16x9.mp4", OUT / f"hegwaldr-video-{VOICE}.wav", OUT / f"hegwaldr-film-sv-16x9-{VOICE}.mp4"
for f in (video, voice):
    s = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))
    if abs(s - LEN) > .2: raise SystemExit(f"{f.name} is {s:.2f} s, not {LEN:.0f}")
if voice.stat().st_mtime < (HERE / "voice.json").stat().st_mtime: raise SystemExit("voice.json is newer than the voice: run voice_klon.py again")
graph = ("[1:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:75,loudnorm=I=-16:TP=-2:LRA=8,aresample=48000,asplit=3[v][k1][k2];[2:a]loudnorm=I=-20:TP=-3:LRA=16,aresample=48000[m];[m][k1]sidechaincompress=threshold=0.03:ratio=4:attack=60:release=450[md];"
         "[3:a]volume=1.0[f];[f][k2]sidechaincompress=threshold=0.05:ratio=2.2:attack=30:release=300[fd];[v][md][fd]amix=inputs=3:normalize=0,volume=1.5dB,alimiter=limit=0.8:level=false,atrim=0:75[a]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(voice), "-i", str(TMP / "music.wav"), "-i", str(TMP / "fx.wav"), "-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "224k", "-ar", "48000", "-t", "75", "-movflags", "+faststart", str(final)], check=True)
print(final)
