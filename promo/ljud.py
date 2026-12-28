"""The sound of every film: Tommy's voice first, at the same loudness everywhere, and all else under it.

    .venv/bin/python promo/ljud.py tommy2                    # mix every film again with this voice
    .venv/bin/python promo/ljud.py tommy2 laxa-video 3d-video

`voice_klon.py` and the films' `sound.py` use `mix()`, so the levels below hold for all films.
The picture is copied as it is. Loudness is measured as in ITU-R BS.1770 (LUFS).
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import lfilter

PROMO = Path(__file__).resolve().parent
OUT = PROMO / "out"
SR = 48000
VOICE = -12.5                                # LUFS, chosen by ear; YouTube plays at -14 and turns louder films down, but never quiet ones up
UNDER = {"music": (23.5, 13.5), "fx": (18.5, 10.5)}   # LU below the voice: while it speaks, and in the pauses
CEILING = (15.5, 9.5)                         # LU below the voice that no single second of music or effects comes above
BEDS = {"3d-video": ("3d-music.wav", "3d-fx.wav"), "sigurd": ("3d-sigurd-music.wav", "3d-sigurd-fx.wav"),
        "hegwaldr-video": ("hegwaldr/music.wav", "hegwaldr/fx.wav")}  # fmt: skip
# Evens out the voice, so that weak words are heard as well as strong ones, but gently. Pressed hard (4:1, back in 120 ms,
# then up to -11 LUFS) the breaths came 9 dB nearer the words, and the voice sounded out of breath and anxious.
# With the gate they stay within about 3 dB of the recording; it is too mild to cut the ends of words.
EVEN = ("highpass=f=70,agate=threshold=0.02:ratio=2:range=0.5:attack=5:release=200:knee=6:detection=rms,"
        "acompressor=threshold=-24dB:ratio=2:attack=15:release=250:knee=8dB")  # fmt: skip


def load(path: Path, n: int, chain: str = "anull") -> np.ndarray:
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a", "-af", chain, "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"])
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).T.astype(np.float64)
    return np.pad(x, ((0, 0), (0, max(0, n - x.shape[1]))))[:, :n]


def power(x: np.ndarray, step: float = .1, size: float = .4) -> np.ndarray:
    """K-weighted power of each 400 ms block, ten blocks a second."""
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x)
    y = lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y)
    c = np.concatenate([[0], np.cumsum((y ** 2).sum(0))])
    a = np.arange(0, max(1, x.shape[1] - int(size * SR) + 1), int(step * SR))
    return (c[np.minimum(a + int(size * SR), x.shape[1])] - c[a]) / int(size * SR)


def loudness(p: np.ndarray) -> float:
    """Integrated loudness of blocks, with the standard's two gates."""
    lufs = lambda q: -.691 + 10 * np.log10(np.mean(q) + 1e-12)  # noqa: E731
    p = p[p > 10 ** ((-70 + .691) / 10)]
    return lufs(p[p > np.mean(p) / 10]) if len(p) else -70.0


def speech(voice: np.ndarray) -> np.ndarray:
    """1 while the voice speaks, 0 in the pauses, with soft edges; short breaths count as speech."""
    level = np.sqrt(np.maximum(uniform_filter1d((voice ** 2).mean(0), int(.05 * SR)), 0))[:: SR // 100]
    on = maximum_filter1d((level > level.max() * 10 ** (-32 / 20)).astype(float), 90)      # 0.45 s before and after
    soft = uniform_filter1d(uniform_filter1d(on, 35), 35)
    return np.interp(np.arange(voice.shape[1]) / SR, np.arange(len(soft)) / 100, soft)


def limit(x: np.ndarray, n: int) -> np.ndarray:
    """Peaks held under -1.5 dBTP, looked for at four times the rate."""
    with tempfile.TemporaryDirectory() as d:
        wavfile.write(f"{d}/x.wav", SR, x.T.astype(np.float32))
        return load(Path(f"{d}/x.wav"), n, "aresample=192000,alimiter=limit=0.80:attack=4:release=60:level=false:latency=true,aresample=48000")


def master(v: np.ndarray, target: float = VOICE) -> np.ndarray:
    """The evened voice at its loudness. The limiter takes a little, so aim again, but always from the
    voice before the limiter: limited over and over, it sounds strained."""
    gain, y = target - loudness(power(v)), v
    for _ in range(3):
        y = limit(v * 10 ** (gain / 20), v.shape[1])
        gain += target - loudness(power(y))
    return y


def mix(video: Path, voice: Path, out: Path, beds: tuple[Path, ...] = ()) -> None:
    probe = ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", str(video)]
    n = round(float(subprocess.check_output(probe, text=True).strip().strip(",")) * SR)
    v = master(load(voice, n, EVEN))
    total, under, says = v.copy(), np.zeros_like(v), speech(v)
    mark = np.interp((np.arange(len(power(v))) * .1 + .2) * SR, np.arange(n), says)
    for path, kind in zip(beds, UNDER, strict=False):
        b = load(path, n)
        p = power(b)
        during, pause = (10 ** ((VOICE - lu - loudness(p[where])) / 20) for lu, where in zip(UNDER[kind], (mark > .9, mark < .1), strict=True))
        during = min(during, pause)
        under += b * np.exp(np.log(pause) + (np.log(during) - np.log(pause)) * says)
    if beds:
        second = np.sqrt(uniform_filter1d(power(under), 7))
        most = 10 ** ((VOICE + .691 - CEILING[1] - (CEILING[0] - CEILING[1]) * mark) / 20)
        turn = uniform_filter1d(minimum_filter1d(np.minimum(1, most / (second + 1e-9)), 9), 5)
        under *= np.interp(np.arange(n) / SR, np.arange(len(turn)) * .1 + .2, turn)
        total += under
    total = limit(total, n) if beds else v
    with tempfile.TemporaryDirectory() as d:
        wavfile.write(f"{d}/x.wav", SR, total.T.astype(np.float32))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", f"{d}/x.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)  # fmt: skip
    print(f"{out.name}: voice {loudness(power(v)):.1f}, film {loudness(power(total)):.1f} LUFS", flush=True)


def films(name: str, only: list[str]) -> list[tuple]:
    todo = []
    for spec in [*sorted(PROMO.glob("*/voice.json")), PROMO / "3d-video/sigurd/voice.json", *sorted(PROMO.glob("instagram/*/voice.json"))]:
        key = spec.parent.name
        voice = OUT / f"{key}-{name}.wav"
        if (only and key not in only) or not voice.exists():
            continue
        for video in sorted(OUT.glob(json.loads(spec.read_text())["videos"])):
            if video.stem.count("-tommy") == 0 and not video.stem.endswith(("-alma", "-plain")):
                todo.append((video, voice, video.with_name(f"{video.stem}-{name}.mp4"), tuple(OUT / b for b in BEDS.get(key, ()))))
    return todo


if __name__ == "__main__":
    for job in films(sys.argv[1], sys.argv[2:]):
        mix(*job)
