"""Everything the YouTube channel needs, made from the films' own pages and voice tracks.

    .venv/bin/python promo/youtube/bygg.py            # all, into output/youtube/
    .venv/bin/python promo/youtube/bygg.py bilder     # only the pictures (or: undertexter, filmer, texter)
    .venv/bin/python promo/youtube/bygg.py bilder hegwaldr    # only this film

Pictures: the profile picture, the banner and a thumbnail per film, 3840 x 2160, drawn anew from
the film's page. Captions: voice.json's words, with the ends measured in the voice track.
A film that is on YouTube already ("uppe" in texter.py) is left as it is, unless it is in BYTS. Nothing is uploaded.
"""

import functools
import html
import http.server
import json
import re
import subprocess
import sys
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright
from texter import BYTS, FILMER, FOT, KANAL, KAPITEL, LISTOR, VAL

PROMO = Path(__file__).resolve().parents[1]
OUT = PROMO.parent / "output" / "youtube"
ONLY = {a for a in sys.argv[1:] if a in FILMER}


def todo(key: str) -> bool:
    """Is this film to be prepared: not on YouTube yet, or up and about to be replaced."""
    return ("uppe" not in FILMER[key] or key in BYTS) and (not ONLY or key in ONLY)


FONT = "".join(f'@font-face{{font-family:"{f}";src:url("/brand/{n}-latin-{w}-normal.woff2");font-weight:{w}}}' for f, n, w in [
    ("Barlow Semi Condensed", "barlow-semi-condensed", 700), ("Barlow Semi Condensed", "barlow-semi-condensed", 800),
    ("Inter", "inter", 500), ("Inter", "inter", 600)])  # fmt: skip
DISP = 'font-family:"Barlow Semi Condensed";font-weight:800;text-transform:uppercase'

# ---------------------------------------------------------------- pictures
HIDE = "#cap,#capBack,#cards,#rail,#corner,#tag,#beats,#scrim,#stones,#credit,.cap,.name,.lbl{display:none!important}"
MINI = """#yt{position:absolute;inset:0;z-index:99;color:#fff}
#yt:before{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#0B1F3A 0%,rgb(11 31 58/.9) 34%,rgb(11 31 58/0) 50%)}
#yt>*{position:absolute;left:84px}#yt .o{top:96px;font:800 62px "Barlow Semi Condensed";text-transform:uppercase;color:#FFD633;letter-spacing:.03em}
#yt h1{top:196px;margin:0;font:800 var(--s)/1.06 "Barlow Semi Condensed";text-transform:uppercase;letter-spacing:.002em;white-space:nowrap}
#yt h1 b{display:block;font-weight:800;color:#FFD633}#yt img{bottom:76px;width:400px}
#yt .lager{bottom:232px;display:flex;gap:26px}#yt .lager div{width:150px}
#yt .lager p{margin:0 0 12px;font:800 58px/1 "Barlow Semi Condensed";text-align:center}#yt .lager i{display:block}"""


def lager() -> str:
    grey, stone = "#A3ABB0", "#8A8274"
    alt = [("A", [(100, grey), (300, "#F3EFE2"), (150, stone)]), ("B", [(150, grey), (300, "#F3EFE2"), (150, stone)]),
           ("C", [(100, grey), (300, "#8CC4F0"), (150, stone)]), ("D", [(100, grey), (400, "#5F7469")])]  # fmt: skip
    return '<div class="lager" style="align-items:flex-end">' + "".join(
        f"<div><p>{n}</p>" + "".join(f'<i style="height:{h * .68}px;background:{c}"></i>' for h, c in ls) + "</div>" for n, ls in alt) + "</div>"  # fmt: skip


MINIATYR = {  # film: time, eyebrow, heading, its size, more, what moves the picture
    "lang": ("3d-video", 35.8, "rmink", "En penna.<b>Nio<br>världar.</b>", 192, "", ""),
    "laxan": ("laxa-video", 17.4, "rmink för skola", "Läxan<b>på<br>plattan.</b>", 192, "", "#s{transform-origin:48% 26%;transform:scale(1.25)}"),
    "garaget": ("garage-video", 12.6, "rmink för bygg", "Hur tjock?", 160, lager(), "#s{transform-origin:48% 22%;transform:scale(1.25)}"),
    "bastun": ("bastu-video", 13.3, "rmink för bygg", "Rita<b>din<br>bastu.</b>", 192, "", "#s{transform-origin:48% 20%;transform:scale(1.25)}"),
    "kalendern": ("kalender-video", 30.88, "rmink för kalender", "Boka<b>med<br>pennan.</b>", 180, "", ""),
    "skolan": ("school-video", 16.5, "rmink för skola", "Skriv<b>för<br>hand.</b>", 192, "", ""),
    "arbetsboken": ("real-video", 40, "rmink för skola", "En riktig<b>arbets-<br>bok.</b>", 176, "", ""),
    "bygg": ("bygg-video", 54, "rmink för bygg", "Garaget,<b>varv<br>för varv.</b>", 176, "", ""),
    "ritning": ("sketch-video", 11.2, "rmink för bygg", "Rita du.<b>Få en<br>ritning.</b>", 176, "", ""),
    "bastun-ops": ("bastu-ops-video", 10.6, "rmink för bygg", "Från hand<b>till PDF<br>i skala.</b>", 168, "", ""),
    "bastun-3d": ("bastu-3d-video", 126.7, "rmink för bygg", "Bastun<b>blir<br>3D.</b>", 192, "", ""),
    "ops": ("ops-video", 29.2, "rmink för bygg", "Ritning<b>ut på<br>bygget.</b>", 160, "", ""),
    "rmink": ("promo-video", 52, "rmink i korthet", "Papper<b>blir<br>bläck.</b>", 192, "", ""),
    "hegwaldr": ("hegwaldr-video", 85.5, "Hegwaldr", "Namnet<b>i<br>sten.</b>", 192, "", ".bar,.beat,#intro,#end{display:none!important}#c{transform:translateX(5%)}"),
}  # fmt: skip


def namn(f: dict) -> str:
    """The film's name: its folder without the number."""
    return f["mapp"].split(" ", 1)[1]


def page_of(body: str, css: str) -> str:
    return f"<!doctype html><meta charset=utf-8><style>{FONT}*{{box-sizing:border-box}}body{{margin:0;overflow:hidden}}{css}</style>{body}"


def omslag(guide: bool) -> str:
    """2560 x 1440. Every screen shows the middle 1546 x 423; a computer the whole strip of 423."""
    left, right = ["kalender", "skola"], ["bygg", "ink"]
    row = lambda ks: "".join(f'<img class="st" src="/out/3d/sten-{k}.png">' for k in ks)  # noqa: E731
    mark = '<div style="position:absolute;left:507px;top:508px;width:1546px;height:423px;outline:4px dashed red"></div>' if guide else ""
    return page_of(
        f'<div class="r">{row(left)}<div class="m"><img src="/brand/hegwaldr-lockup-color-dark.svg"><p>Gjort för hand. Kvar i generationer.</p>'
        f"<small>Penna och papper möter det digitala</small></div>{row(right)}</div>{mark}",
        "body{width:2560px;height:1440px;background:radial-gradient(ellipse 70% 60% at 50% 50%,#1F4E8C,#0B1F3A)}"
        ".r{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:30px}"
        ".m{width:1540px;text-align:center;color:#fff}.m img{width:820px}"
        f".m p{{margin:18px 0 10px;{DISP};font-size:78px;line-height:1;color:#FFD633}}"
        '.m small{font:500 36px Inter;color:#C9D8EC}.st{height:286px;width:auto;flex:none;border-radius:14px}')  # fmt: skip


def kanalbild() -> str:
    return page_of('<img src="/brand/hegwaldr-mark-color.svg">', "body{width:800px;height:800px;display:grid;place-items:center;"
                   "background:radial-gradient(circle,#24456E,#0B1F3A)}img{height:500px;margin-top:14px}")  # fmt: skip


def bilder() -> None:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    class Server(http.server.ThreadingHTTPServer):
        request_queue_size = 64

    srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(PROMO)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"])

        def still(doc: str, w: int, h: int, path: Path, scale: float = 1) -> None:
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
            pg.route("**/yt.html", lambda r: r.fulfill(body=doc, content_type="text/html; charset=utf-8"))
            pg.goto(f"{base}/yt.html")
            pg.evaluate("document.fonts.ready")
            path.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=path)
            pg.close()

        still(kanalbild(), 800, 800, OUT / "Kanalen" / "kanalbild.png", 2)
        still(omslag(False), 2560, 1440, OUT / "Kanalen" / "omslag.png")
        still(omslag(True), 2560, 1440, OUT / "arbete" / "omslag-ytor.png")
        for key, (folder, t, over, head, size, more, css) in MINIATYR.items():
            if not todo(key) or not (PROMO / folder).exists():  # the sauna in 3D has its page in the branch 3d
                continue
            pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
            pg.goto(f"{base}/{folder}/video.html?lang=sv&w=1920&h=1080")
            pg.wait_for_function("window.ready === true", timeout=240000)
            pg.add_style_tag(content=FONT + HIDE + MINI + css)
            pg.evaluate("t => window.seek(t)", t)
            pg.evaluate("h => document.body.insertAdjacentHTML('beforeend', h)", f'<div id="yt" style="--s:{size}px"><div class="o">{over}</div><h1>{head}</h1>{more}'
                        '<img src="/brand/hegwaldr-lockup-color-dark.svg"></div>')  # fmt: skip
            pg.evaluate("document.fonts.ready")
            path = OUT / FILMER[key]["mapp"] / "miniatyr.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=path, type="jpeg", quality=92)
            pg.close()
        b.close()


# ---------------------------------------------------------------- captions
SKRIV = {"rmink punkt Hegwaldr punkt e u": "rmink.hegwaldr.eu", "A tre, i skala ett till": "A3, i skala 1:", "1: tjugofem": "1:25", "1: tjugo": "1:20",
         "skala ett till fem": "skala 1:5", "två tusen en millimeter": "2 001 millimeter", "Två tusen sexhundrasju millimeter": "2 607 millimeter"}  # fmt: skip


def parts(text: str, most: int = 80) -> list[str]:
    """The line in captions of at most two rows, broken after a sentence, else after a comma or a word."""
    out: list[str] = []
    for s in re.split(r"(?<=[.!?])\s+", text):
        while len(s) > most:
            cut = s.rfind(", ", 20, most) + 1 or s.rfind(" ", 0, most)
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if out and len(out[-1]) + len(s) < 60 and out[-1][-1] in ".!?":
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def rows(s: str) -> str:
    if len(s) <= 42:
        return s
    cut = min((i for i, c in enumerate(s) if c == " "), key=lambda i: abs(i - len(s) / 2))
    return s[:cut] + "\n" + s[cut + 1 :]


def clock(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def undertexter() -> None:
    for key, f in FILMER.items():
        spec = PROMO / f["voice"] / "voice.json"
        if not todo(key) or not spec.exists():
            continue
        lines = json.loads(spec.read_text())["lines"]
        with wave.open(str(PROMO / "out" / f"{f['voice']}-{f.get('rost', 'tommy2')}.wav")) as w:
            rate = w.getframerate()
            loud = np.abs(np.frombuffer(w.readframes(w.getnframes()), np.int16)) > 400
        cues = []
        for i, (at, text) in enumerate(lines):
            for said, written in SKRIV.items():
                text = text.replace(said, written)
            stop = lines[i + 1][0] if i + 1 < len(lines) else len(loud) / rate
            heard = np.nonzero(loud[int(at * rate) : int(stop * rate)])[0]
            if not len(heard):
                raise SystemExit(f"{f['voice']}: silent at {at} s: {text}")
            a, z = at + heard[0] / rate, at + heard[-1] / rate
            ps = parts(text)
            t = a
            for j, p in enumerate(ps):
                e = t + (z - a) * len(p) / sum(map(len, ps))
                cues.append([t, min(e + 0.5, stop - 0.04) if j == len(ps) - 1 else e - 0.04, p])
                t = e
        d = OUT / f["mapp"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "undertexter.srt").write_text("".join(f"{n}\n{clock(a)} --> {clock(e)}\n{rows(p)}\n\n" for n, (a, e, p) in enumerate(cues, 1)))
        print(f["mapp"], len(cues), "undertexter, snabbast", round(max(len(p) / (e - a) for a, e, p in cues), 1), "tecken/s, kortast", round(min(e - a for a, e, _ in cues), 2), "s")  # fmt: skip


# ---------------------------------------------------------------- texts and films
def kapitel() -> str:
    t, starts = 0.0, {}
    for s in json.loads((PROMO / "3d-video" / "timeline.json").read_text()):
        starts[s["name"]] = t
        t += (s["to"] - s["from"]) / s["rate"]
    times = [int(starts[k] + 0.5) for k, _ in KAPITEL] + [int(t)]
    if min(b - a for a, b in zip(times, times[1:])) < 10:
        raise SystemExit("a chapter is shorter than 10 s")
    return "".join(f"{s // 60}:{s % 60:02} {n}\n" for s, (_, n) in zip(times, KAPITEL)) + "\n"


def film(src: Path, dest: Path) -> None:
    """Copy the film, or squeeze it to just under 10 MB: Claude in Chrome uploads no larger file."""
    if src.stat().st_size < 9.8e6 or src.name.startswith(("rmink-3d", "hegwaldr", "rmink-bastu-3d")):  # these three are dropped in by hand, whole
        subprocess.run(["cp", "-c", src, dest], check=True)
        return
    for crf in (19.5, 20.5, 21.5, 22.5, 23.5, 24.5):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "libx264", "-preset", "veryslow", "-crf", str(crf),
                        "-c:a", "copy", "-movflags", "+faststart", dest], check=True)  # fmt: skip
        if dest.stat().st_size < 9.8e6:
            print(dest.name, "crf", crf)
            return
    raise SystemExit(f"too large: {src}")


def filmer() -> None:
    jobs = []
    for key, f in FILMER.items():
        d = OUT / f["mapp"]
        d.mkdir(parents=True, exist_ok=True)
        jobs += [(PROMO / "out" / src, d / f"{namn(f)} ({kind.lower()}).mp4") for src, kind in f["filmer"]] if todo(key) else []
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda j: film(*j), jobs))


def texter() -> None:
    def ruta(name: str, text: str) -> str:
        return f'<div class="f"><h4>{html.escape(name)}</h4><button>Kopiera</button><pre>{html.escape(text)}</pre></div>'

    kan = "".join(ruta(k, v) for k, v in KANAL.items())
    lis = "".join(f'<section class="k">{ruta("Namn", n)}{ruta("Beskrivning", b)}<p>Innehåller nu: {", ".join(namn(FILMER[x]) for x in f)}</p></section>' for n, b, f in LISTOR)
    fil = ""
    for key, f in FILMER.items():
        desc = f["text"] + (kapitel() if key == "lang" else "") + f["efter"] + f.get("fot", FOT)
        if len(f["titel"]) > 100 or len(desc) > 5000 or len(f["taggar"]) > 500 or "<" in desc:
            raise SystemExit(f"too long: {key}")
        short = ruta("Titel för Short", f["short"]) if "short" in f else ""
        pic = f'<img src="{html.escape(f["mapp"])}/miniatyr.jpg">' if key in MINIATYR else ""  # a Short alone has none
        names = ", ".join(f"{namn(f)} ({k.lower()}).mp4" for _, k in f["filmer"])
        fil += (f'<section><h2>{html.escape(f["mapp"])}</h2>{pic}<p><b>Mapp:</b> {f["mapp"]}<br><b>Filer:</b> {names}{", miniatyr.jpg" if pic else ""}, undertexter.srt'
                f'<br><b>På YouTube:</b> {f.get("uppe", "nej, inte uppladdad")}{" (byts ut mot filen här)" if "uppe" in f and key in BYTS else ""}<br><b>Spellista:</b> {f["lista"]}<br><b>Kategori:</b> {f["kategori"]}</p>{ruta("Titel", f["titel"])}{short}{ruta("Beskrivning", desc)}{ruta("Taggar", f["taggar"])}</section>')  # fmt: skip
    val = "".join(f"<tr><th>{a}</th><td>{b}</td></tr>" for a, b in VAL)
    css = """body{font:16px/1.5 Inter,sans-serif;font-weight:500;background:#F5F7FA;color:#0F2240;max-width:900px;margin:0 auto;padding:40px 24px 90px}
h1,h2,h3{font-family:"Barlow Semi Condensed";font-weight:800;text-transform:uppercase;line-height:1.1}h1{font-size:44px;margin:0 0 8px}h2{font-size:30px;margin:0 0 16px}
section{background:#fff;border:1px solid #D5DDE8;border-radius:8px;padding:24px;margin:24px 0}section.k{padding:16px 24px;margin:12px 0}section>img{width:100%;border-radius:6px;display:block}
.f{position:relative;margin:14px 0}.f h4{margin:0 0 4px;font-size:14px;color:#4A5A72}.f pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;margin:0;padding:12px 14px;background:#F5F7FA;border-radius:6px}
button{position:absolute;right:0;top:-6px;font:600 13px Inter;background:#1F4E8C;color:#fff;border:0;border-radius:5px;padding:5px 12px;cursor:pointer}th{text-align:left;vertical-align:top;padding:6px 20px 6px 0;white-space:nowrap}td{padding:6px 0}.runt{width:130px;border-radius:50%;float:right;margin-left:20px}"""
    css = FONT.replace("/brand/", "../../promo/brand/") + css
    js = "document.querySelectorAll('button').forEach(b=>b.onclick=()=>{const p=b.nextElementSibling,s=getSelection(),r=document.createRange();r.selectNodeContents(p);s.removeAllRanges();s.addRange(r);document.execCommand('copy');s.removeAllRanges();b.textContent='Kopierat';setTimeout(()=>b.textContent='Kopiera',1400)})"
    (OUT / "YouTube.html").write_text(f"""<!doctype html><html lang="sv"><meta charset="utf-8"><title>Hegwaldr på YouTube</title><style>{css}</style>
<h1>Hegwaldr på YouTube</h1><p>Allt till kanalen och filmerna. Filerna ligger i samma mapp som den här sidan.</p>
<section><h2>Ordning</h2><ol><li>Skapa spellistan om den inte finns.</li><li>Ladda upp filmen som olistad, med miniatyr och undertexter.</li><li>Titta igenom den och ändra till Offentlig.</li></ol></section>
<section><h2>Samma val för alla filmer</h2><table>{val}</table></section>
<section><h2>Kanalen</h2><img class="runt" style="width:130px" src="Kanalen/kanalbild.png"><p><b>Mapp:</b> Kanalen<br><b>Filer:</b> kanalbild.png, omslag.png</p><img src="Kanalen/omslag.png" style="clear:both">{kan}</section>
<h2>Spellistor</h2>{lis}{fil}<script>{js}</script></html>""")


if __name__ == "__main__":
    steps = {"bilder": bilder, "undertexter": undertexter, "filmer": filmer, "texter": texter}
    for step in [a for a in sys.argv[1:] if a not in FILMER] or steps:
        steps[step]()
