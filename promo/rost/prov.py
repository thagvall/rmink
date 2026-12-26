"""Blind listening test for the cloned voice: the same lines, read in several ways.

Usage (from the repo root). Run the readers one at a time; two do not fit in 24 GB:
  P=promo/out/assets/voices/venv-klon3/bin/python
  $P promo/rost/prov.py las v2; $P promo/rost/prov.py las v3; $P promo/rost/prov.py las vc
  $P promo/rost/prov.py sida        → promo/out/rost/prov.html

v2 and v3 are Chatterbox Multilingual, which copies pronunciation from the first 6 s of the
recording and the sound of the voice mainly from the first 10 s. vc lets a Swedish voice (Piper)
read the line and then changes only the sound of the voice into the one in the recording.
A second test compares recordings instead of methods: every clip in voices/kandidater/ (from
klipp.py) with the method that won the first, and the clip that won as a hidden check:
  $P promo/rost/prov.py las klipp; $P promo/rost/prov.py sida klipp   → promo/out/rost/prov-klipp.html

Tried 2026-12-26: neither the speech recogniser nor the similarity of voice embeddings agrees
with Tommy's grades (the embeddings put v3 first, Tommy put it last), so a person has to choose.
Clips that exist are kept, so only what is missing is read. Nothing leaves this computer.
"""

import base64
import json
import random
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_klon import OUT, VOICES, likeness, read_wav, trim, words, write_wav  # noqa: E402

HERE = OUT / "rost"
RATE = 24000
TAKES = 3
PIPER = Path.home() / "ClaudeProjects/ai-doctor/video/maskering-film/rost/sv_SE-alma-medium.onnx"
SAY = {"rmink": "är-em-ink", "reMarkable": "remarkabel", "Hegwaldr": "Hehgvalder"}
LINES = [
    "Namnet Hegwaldr står i runor på en dopfunt på Gotland, från elvahundratalet.",
    "Nya frågor, nya svar. Nockhöjd och avstånd, besvarat för hand.",
    "Dina handskrivna anteckningar, som riktigt reMarkable-bläck.",
    "Svara med pennan. Isolerat, uppvärmt till fem grader, alternativ B. Och tio meter till tomtgränsen.",
    "Skriv för hand. rmink bokar. rmink, av Hegwaldr.",
]
# Other parts of the long recording to copy from: name → start and end in seconds.
CUTS = {"klipp1": (20.7, 35.5), "klipp2": (49.2, 60.9), "klipp3": (61.4, 73.9)}
# name → (reader, recording, cfg_weight, what it is)
VARIANTS = {
    "A": ("v2", "tommy", 0.5, "Som i dag"),
    "B0": ("v2", "tommy", 0.0, "v2, cfg 0,0"),
    "B3": ("v2", "tommy", 0.3, "v2, cfg 0,3"),
    "C1": ("v2", "klipp1", 0.5, "v2, annat klipp: Sju eller åtta cyklister"),
    "C2": ("v2", "klipp2", 0.5, "v2, annat klipp: Först gick jag igenom"),
    "C3": ("v2", "klipp3", 0.5, "v2, annat klipp: Till sist vill jag"),
    "D5": ("v3", "tommy", 0.5, "v3, cfg 0,5"),
    "D3": ("v3", "tommy", 0.3, "v3, cfg 0,3"),
    "D0": ("v3", "tommy", 0.0, "v3, cfg 0,0"),
    "E": ("vc", "tommy", None, "Röstbyte från svensk talsyntes"),
}
TEST = "klipp" if sys.argv[-1] == "klipp" else ""
if TEST:
    NEW = sorted((VOICES / "kandidater").glob("*.wav"))
    VARIANTS = {"C1": VARIANTS["C1"]} | {f"N{p.stem}": ("v2", f"kandidater/{p.stem}", 0.5, f"nya klippet {p.stem}") for p in NEW}
PICK = [0, 1, 3] if TEST else list(range(len(LINES)))  # the lines used in this test


def spoken(text: str) -> str:
    for k, v in SAY.items():
        text = text.replace(k, v)
    return text


def level(a: np.ndarray) -> np.ndarray:
    """Same loudness for every clip, so that a louder one does not seem better."""
    a = a * (0.08 / max(float(np.sqrt(np.mean(a**2))), 1e-6))
    return a * min(1.0, 0.95 / max(float(np.abs(a).max()), 1e-6))


def recording(name: str) -> Path:
    if name not in CUTS:
        return VOICES / f"{name}.wav"
    path = HERE / f"{name}.wav"
    full, rate = read_wav(VOICES / "tommy-full.wav")
    a, b = CUTS[name]
    tmp = HERE / f"{name}.{sys.argv[-1]}.tmp"
    write_wav(tmp, level(full[int(a * rate) : int(b * rate)]), rate)
    return tmp.replace(path)


def read_lines(reader: str) -> None:
    todo = [(n, i) for n, v in VARIANTS.items() if v[0] == reader for i in PICK if not (HERE / f"{n}-{i}.wav").exists()]
    if not todo:
        return
    import librosa
    import torch
    from faster_whisper import WhisperModel

    ears = WhisperModel("small", device="cpu", compute_type="int8")
    if reader == "vc":
        from chatterbox.vc import ChatterboxVC
        from piper import PiperVoice

        model, piper = ChatterboxVC.from_pretrained("mps"), PiperVoice.load(str(PIPER))
    else:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        model = ChatterboxMultilingualTTS.from_pretrained(device="mps", t3_model=reader)
    for name, i in todo:
        _, rec, cfg, _ = VARIANTS[name]
        text, ref, best = spoken(LINES[i]), str(recording(rec)), None
        for n in range(1 if reader == "vc" else TAKES):
            torch.manual_seed(1000 * i + n)
            if reader == "vc":
                src = HERE / f"kalla-{i}.wav"
                with wave.open(str(src), "wb") as w:
                    piper.synthesize_wav(text, w)
                wav = model.generate(str(src), target_voice_path=ref)
            else:
                wav = model.generate(text, language_id="sv", audio_prompt_path=ref, exaggeration=0.5, cfg_weight=cfg, temperature=0.7)
            torch.mps.empty_cache()  # without this one reader grows past 15 GB and the computer swaps
            audio = trim(wav.squeeze().cpu().numpy().astype(np.float32), RATE)
            heard = " ".join(s.text for s in ears.transcribe(librosa.resample(audio, orig_sr=RATE, target_sr=16000), language="sv")[0]).strip()
            secs, like = len(audio) / RATE, likeness(text, heard)
            # Much slower than speech means that the take has wandered off the text.
            score = like - max(0.0, secs / (len(words(text)) * 0.75) - 1)
            if best is None or score > best[0]:
                best = (score, like, secs, heard, audio)
            if score > 0.93:
                break
        _, like, secs, heard, audio = best
        (HERE / f"{name}-{i}.json").write_text(json.dumps({"likeness": round(like, 2), "secs": round(secs, 1), "heard": heard}, ensure_ascii=False))
        write_wav(HERE / f"{name}-{i}.wav", level(audio), RATE)
        print(f"{name:3} {i} {like:.2f} {secs:4.1f}s {heard}", flush=True)


def sound(path: Path) -> str:
    mp3 = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-b:a", "128k", "-f", "mp3", "-"], check=True, capture_output=True).stdout
    return "data:audio/mpeg;base64," + base64.b64encode(mp3).decode()


def page() -> None:
    names = [n for n in VARIANTS if all((HERE / f"{n}-{i}.wav").exists() for i in PICK)]
    left = sorted(set(VARIANTS) - set(names))
    if left:
        print("saknas:", *left)
    random.Random(26).shuffle(names)
    own = HERE / "original.wav"
    a, rate = read_wav(VOICES / "tommy.wav")
    write_wav(own, level(a), rate)
    data = {
        "original": sound(own),
        "lines": [LINES[i] for i in PICK],
        "cards": [[sound(HERE / f"{n}-{i}.wav") for i in PICK] for n in names],
        "key": base64.b64encode(json.dumps([f"{n}: {VARIANTS[n][3]}" for n in names]).encode()).decode(),
    }
    html = (Path(__file__).with_name("prov.html")).read_text().replace("/*DATA*/null", json.dumps(data, ensure_ascii=False))
    out = HERE / ("prov-klipp.html" if TEST else "prov.html")
    out.write_text(html)
    print(out)


if __name__ == "__main__":
    HERE.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:2] == ["las"]:
        read_lines("v2" if TEST else sys.argv[2])
    elif sys.argv[1:2] == ["sida"]:
        page()
    else:
        sys.exit(__doc__)
