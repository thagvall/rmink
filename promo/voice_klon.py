"""Read a promo video's voice.json in a cloned voice, on this computer.

Usage (from the repo root, with the voice environment, not the project venv):
  V=promo/out/assets/voices
  /opt/homebrew/bin/python3.13 -m venv $V/venv-klon && $V/venv-klon/bin/pip install chatterbox-tts faster-whisper
  $V/venv-klon/bin/python promo/voice_klon.py promo/kalender-video/voice.json tommy
      → promo/out/rmink-kalender-sv-*-tommy.mp4

The voice is Chatterbox Multilingual (Resemble AI, MIT), which speaks Swedish in the
voice of a short recording: promo/out/assets/voices/<name>.wav, 10 to 20 s of clean
speech, mono. Nothing is sent anywhere: the model runs here, and the recording stays
in promo/out/, which is not in the repository. Clone only a voice whose owner has
said yes.

Each line is read a few times; the take that a speech recogniser hears closest to
the text, and that fits its room in the video, is kept. Takes are saved in
promo/out/<video>-<name>/ and reused, so a changed line is the only one read again.
voice.json may hold "say_klon": spellings for this voice (else "say" is used).

promo/out/assets/voices/<name>.json may hold other settings for a voice: "model" ("v2" or
"v3"; v3 needs the environment venv-klon3, see promo/rost/prov.py), "cfg_weight",
"temperature" and "exaggeration". Which settings suit a voice is tried in promo/rost/.
"""

import argparse
import difflib
import gc
import hashlib
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

PROMO = Path(__file__).resolve().parent
OUT = PROMO / "out"
VOICES = OUT / "assets" / "voices"
TAKES = int(__import__("os").environ.get("TAKES", "3"))  # more tries for a line that will not sit
DEFAULTS = {"model": "v2", "cfg_weight": 0.5, "temperature": 0.7, "exaggeration": 0.5}
FASTEST = 1.18  # a line that does not fit is sped up, at most this much


def words(text: str) -> list[str]:
    return re.findall(r"[a-zåäö0-9]+", text.lower())


def likeness(said: str, heard: str) -> float:
    return difflib.SequenceMatcher(None, " ".join(words(said)), " ".join(words(heard))).ratio()


def trim(a: np.ndarray, rate: int, floor: float = 0.012) -> np.ndarray:
    loud = np.nonzero(np.abs(a) > floor)[0]
    return a[max(loud[0] - rate // 50, 0) : loud[-1] + rate // 10] if len(loud) else a


def write_wav(path: Path, audio: np.ndarray, rate: int) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767, w.getframerate()


def faster(path: Path, out: Path, factor: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-af", f"atempo={factor:.3f}", str(out)], check=True)  # fmt: skip


def seconds(path: Path) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]
    return float(subprocess.check_output(cmd))


def mux(video: Path, wav: Path, out: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-i", str(wav),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
        "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-shortest", "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    subprocess.run(cmd, check=True)


def settings(name: str) -> dict:
    path = VOICES / f"{name}.json"
    own = json.loads(path.read_text()) if path.exists() else {}
    if unknown := set(own) - set(DEFAULTS):
        sys.exit(f"unknown settings in {path}: {', '.join(sorted(unknown))}")
    return DEFAULTS | own


def take_key(spoken: str, ref: bytes, setup: dict, name: str) -> str:
    # The voice "tommy" keeps its first key, which saw only the file header of the recording,
    # so that the films made with it need not be read again.
    voice = ref.hex()[:64] if name == "tommy" and setup == DEFAULTS else hashlib.sha1(ref + json.dumps(setup, sort_keys=True).encode()).hexdigest()
    return hashlib.sha1((spoken + voice).encode()).hexdigest()[:10]


def is_voiced(stem: str) -> bool:
    """A film that already has a voice: its name ends with the name of a voice."""
    names = {"alma", "plain"} | {p.stem for p in VOICES.glob("*.wav")}
    return any(stem.endswith(f"-{n}") for n in names)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path, help="voice.json beside the video")
    ap.add_argument("name", help="the voice: promo/out/assets/voices/<name>.wav")
    ap.add_argument("--wav", action="store_true", help="only write the voice track")
    a = ap.parse_args()
    spec = json.loads(a.spec.read_text())
    ref = VOICES / f"{a.name}.wav"
    if not ref.exists():
        sys.exit(f"no recording at {ref}")
    videos = sorted(v for v in OUT.glob(spec["videos"]) if not is_voiced(v.stem))
    if not videos:
        sys.exit(f"no videos match {spec['videos']} in {OUT}")
    length = seconds(videos[0])
    setup, voice = settings(a.name), ref.read_bytes()
    say = {**spec.get("say", {}), **spec.get("say_klon", {})}
    lines = spec["lines"]
    takes = OUT / f"{a.spec.parent.name}-{a.name}"
    takes.mkdir(exist_ok=True)

    model = ears = None
    rate = 24000
    track = np.zeros(int(length * rate), np.float32)
    for i, (start, text) in enumerate(lines):
        spoken = text
        for k, v in say.items():
            spoken = spoken.replace(k, v)
        room = (lines[i + 1][0] if i + 1 < len(lines) else length) - start - 0.15
        key = take_key(spoken, voice, setup, a.name)
        best = takes / f"{i:02d}-{key}.wav"
        note = takes / f"{i:02d}-{key}.json"
        if not best.exists():
            if model is None:
                import librosa
                import torch
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                from faster_whisper import WhisperModel

                device = "mps" if torch.backends.mps.is_available() else "cpu"
                model = ChatterboxMultilingualTTS.from_pretrained(device=device, **({} if setup["model"] == "v2" else {"t3_model": setup["model"]}))
                rate = model.sr
                ears = WhisperModel("small", device="cpu", compute_type="int8")
            tried = []
            for n in range(TAKES + 6):
                torch.manual_seed(1000 * i + n)
                wav = model.generate(spoken, language_id="sv", audio_prompt_path=str(ref),
                                     exaggeration=setup["exaggeration"], cfg_weight=setup["cfg_weight"],
                                     temperature=setup["temperature"])  # fmt: skip
                if device == "mps":
                    # Else the graphics memory grows for every take. Some still leaks: after about
                    # fifty lines it may run out. Start again then; the lines already read are kept.
                    gc.collect()
                    torch.mps.empty_cache()
                audio = trim(wav.squeeze().cpu().numpy().astype(np.float32), rate)
                path = takes / f"{i:02d}-{key}-take{n}.wav"
                write_wav(path, audio, rate)
                at16k = librosa.resample(audio, orig_sr=rate, target_sr=16000)
                heard = " ".join(s.text for s in ears.transcribe(at16k, language="sv")[0]).strip()
                secs = len(audio) / rate
                like = likeness(spoken, heard)
                # A take that runs far past its room has usually wandered off the text.
                # One that is a little too long can be sped up, but a take that fits goes before it.
                score = like - max(0.0, secs / room - FASTEST) - 0.3 * max(0.0, secs / room - 1) - (0.3 if secs < len(words(spoken)) * 0.18 else 0)
                # "skiss" read with a sje sound or a long i is heard as "schysst" or "skisar".
                # The recogniser cannot tell a good "skissa" from "kissar", so only the sje sound counts against a take.
                hard_k = "skiss" not in text.lower() or not re.search(r"sch|sj|ch|sh", heard.lower())
                score -= 0 if hard_k else 0.5
                tried.append((score, like, secs, heard, path))
                print(f"   take {n}: {like:.2f}  {secs:4.1f}s  {heard}", flush=True)
                if like > 0.93 and secs <= room and hard_k:
                    break
                if n + 1 >= TAKES and (hard_k or n + 1 >= TAKES + 6):
                    break
            score, like, secs, heard, path = max(tried, key=lambda x: x[0])
            path.rename(best)
            note.write_text(json.dumps({"text": text, "spoken": spoken, "heard": heard, "likeness": round(like, 2)}, ensure_ascii=False))
            for *_, p in tried:
                p.unlink(missing_ok=True)
        audio, rate = read_wav(best)
        if len(track) != int(length * rate):
            track = np.zeros(int(length * rate), np.float32)
        secs, speed = len(audio) / rate, 1.0
        if secs > room:
            speed = min(secs / room * 1.02, FASTEST)
            quick = takes / "quick.wav"
            faster(best, quick, speed)
            audio, _ = read_wav(quick)
            quick.unlink()
            secs = len(audio) / rate
        heard = json.loads(note.read_text()) if note.exists() else {}
        flag = "  ← TOO LONG" if secs > room else ""
        flag += "  ← HEARD: " + heard.get("heard", "") if heard.get("likeness", 1) < 0.85 else ""
        print(f"{start:5.1f}s  {secs:4.1f}s of {room:4.1f}s  x{speed:.2f}  {text}{flag}", flush=True)
        at = int(start * rate)
        audio = audio[: len(track) - at]
        peak = np.abs(audio).max()
        track[at : at + len(audio)] += audio * (0.8 / peak if peak else 1)
    wav = OUT / f"{a.spec.parent.name}-{a.name}.wav"
    write_wav(wav, track, rate)
    print(wav)
    if not a.wav:
        for v in videos:
            out = v.with_name(f"{v.stem}-{a.name}.mp4")
            mux(v, wav, out)
            print(out)


if __name__ == "__main__":
    main()
