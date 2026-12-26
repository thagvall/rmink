"""Cut one long recording of inspelning.md into a clip per paragraph.

Usage (from the repo root):
  promo/out/assets/voices/venv-klon3/bin/python promo/rost/klipp.py <recording.m4a>
      → promo/out/assets/voices/kandidater/01.wav … 12.wav (24 kHz, mono)

The recording is cut at silences of 1.5 s or more. A speech recogniser tells which paragraph
each piece is; when a paragraph was read more than once, the reading closest to the text is
kept, and the later one if they are equal. Warns about noise, clipping and short clips.
"""

import difflib
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_klon import VOICES, trim, words, write_wav  # noqa: E402

RATE = 24000
STEP = RATE // 50  # 20 ms


def load(path: Path, rate: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def likeness(said: str, heard: str) -> float:
    # autojunk makes difflib drop common letters in texts over 200 characters.
    return difflib.SequenceMatcher(None, " ".join(words(said)), " ".join(words(heard)), autojunk=False).ratio()


def db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-6))


def pieces(a: np.ndarray, gap: float = 1.5) -> tuple[list[tuple[int, int]], float, float]:
    """Start and end of each stretch of speech, and the levels of the room and the speech in dB."""
    n = len(a) // STEP
    rms = np.sqrt(np.mean(a[: n * STEP].reshape(n, STEP) ** 2, axis=1))
    room, speech = np.percentile(rms, 5), np.percentile(rms, 75)
    loud = np.nonzero(rms > max(speech * 0.08, room * 2.5))[0]
    if not len(loud):
        return [], db(room), db(speech)
    cuts = np.nonzero(np.diff(loud) > gap * 50)[0]
    starts, ends = np.r_[loud[0], loud[cuts + 1]], np.r_[loud[cuts], loud[-1]]
    found = [(max(int(s) - 5, 0) * STEP, min(int(e) + 10, n) * STEP) for s, e in zip(starts, ends, strict=True) if e - s > 150]
    return found, db(room), db(speech)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    a = load(Path(sys.argv[1]), RATE)
    texts = re.findall(r"^## \d+\n\n(.+)$", Path(__file__).with_name("inspelning.md").read_text(), re.M)
    found, room, speech = pieces(a)
    print(f"{len(a) / RATE:.0f} s, {len(found)} delar, tal {speech:.0f} dB, rum {room:.0f} dB")
    if speech - room < 35:
        print("  VARNING: brus i rummet hörs i rösten. Prova ett tystare rum.")
    if np.mean(np.abs(a) > 0.99) > 1e-5:
        print("  VARNING: ljudet slår i taket. Sitt längre från mikrofonen.")
    import librosa
    from faster_whisper import WhisperModel

    ears = WhisperModel("small", device="cpu", compute_type="int8")
    best: dict[int, tuple[float, str, np.ndarray]] = {}
    for s, e in found:
        clip = a[s:e]
        heard = " ".join(x.text for x in ears.transcribe(librosa.resample(clip, orig_sr=RATE, target_sr=16000), language="sv")[0]).strip()
        n = max(range(len(texts)), key=lambda i: likeness(texts[i], heard))
        like = likeness(texts[n], heard)
        print(f"  {s / RATE:6.1f} s  {len(clip) / RATE:4.1f} s  stycke {n + 1:2}  {like:.2f}  {heard[:60]}", flush=True)
        if like > 0.6 and (n not in best or like >= best[n][0] - 0.01):
            best[n] = (like, heard, clip)
    out = VOICES / "kandidater"
    out.mkdir(exist_ok=True)
    for n, (_, _, clip) in sorted(best.items()):
        clip = trim(clip, RATE, floor=float(np.abs(clip).max()) * 0.03)
        clip = clip * (0.08 / np.sqrt(np.mean(clip**2)))
        write_wav(out / f"{n + 1:02d}.wav", clip * min(1.0, 0.95 / np.abs(clip).max()), RATE)
        if len(clip) < 10 * RATE:
            print(f"  VARNING: stycke {n + 1} är kortare än 10 s")
    gone = [str(i + 1) for i in range(len(texts)) if i not in best]
    print(f"{len(best)} klipp i {out}" + (f", saknas: {', '.join(gone)}" if gone else ""))


if __name__ == "__main__":
    main()
