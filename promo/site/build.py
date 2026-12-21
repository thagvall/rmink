"""Build the public site pages into deploy/vercel/public: the home page, /skola
/bygg and /filmer, in Swedish. Run from the repo root:

    python promo/site/build.py            # pages
    python promo/site/build.py --images   # also the pictures, from promo/out
    python promo/site/build.py --films    # also the films of /filmer and their posters

site.css and site.js in deploy/vercel/public are hand-written. Pictures need
Pillow and the local promo/out, which is why they are a separate step.
"""

from __future__ import annotations

import html
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "deploy" / "vercel" / "public"
OUT = ROOT / "promo" / "out"
SITE = "https://rmink.vercel.app"
GITHUB = "https://github.com/thagvall/rmink"
SUPPORT = "https://buy.stripe.com/7sY4gy4b1aQo0iI0SB1sQ00"
RMAPI = "https://github.com/ddvk/rmapi"
CONNECT = "https://my.remarkable.com/device/browser/connect"
MCP_ADD = "claude mcp add rmink -- uvx --from 'rmink[mcp]' rmink mcp"
USB_USE = "uvx rmink transport use usb"
PLUGIN_DOCS = f"{GITHUB}/blob/main/docs/plugins.md"
PLUGIN_EXAMPLE = f"{GITHUB}/tree/main/examples/rmink-plugin-exempel"

# Hegwaldr's type, served from the site itself (see fonts() and site.css); no request to Google.
FONT_FILES = [
    "barlow-semi-condensed-latin-700-normal.woff2", "barlow-semi-condensed-latin-800-normal.woff2",
    "inter-latin-500-normal.woff2", "inter-latin-600-normal.woff2", "inter-latin-700-normal.woff2",
]  # fmt: skip
FONTS = """<meta name="theme-color" content="#0B1F3A">
<link rel="preload" href="/fonts/barlow-semi-condensed-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/inter-latin-500-normal.woff2" as="font" type="font/woff2" crossorigin>"""
ICON = """<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230B1F3A'/%3E%3Cpath d='M7 22c4-9 7-12 9-6s5 3 9-6' stroke='%23FFD633' stroke-width='2.5' fill='none' stroke-linecap='round'/%3E%3C/svg%3E">"""

TEXT = {
    "sv": {
        "file": "home-sv.html", "path": "/",
        "home": "/", "sketch": "/ritning", "skola": "/skola", "bygg": "/bygg",
        "title": "rmink för reMarkable: skriv för hand, rmink gör resten",
        "desc": "Gratis och öppen källkod. Foton blir riktiga reMarkable-pennstreck, handritningar blir digitala "
                "ritningar och arbetsböcker rättas, direkt på din platta.",
        "image_alt": "rmink på en reMarkable",
        "nav": ("Förmågor", "rmink för", "Film"),
        "open_tool": "Öppna verktyget", "copy": "Kopiera", "copied": "Kopierat", "close": "Stäng",
        "h1": ("Skriv för hand.", "rmink gör resten."),
        "hero_eyebrow": "För din reMarkable",
        "lede": "Foton och PDF:er blir riktigt digitalt bläck på din reMarkable, inte en bild bakom anteckningarna. "
                "Sudda, flytta och färga om strecken, precis som din egen handstil.",
        "try": "Prova gratis", "watch": "Se filmen",
        "free_note": "Gratis och öppen källkod. Inget konto behövs.",
        "photo": "ett foto", "ink": "riktigt, redigerbart bläck på plattan",
        "abilities_eyebrow": "Förmågor",
        "abilities_h": "Tre saker pennan kan göra med rmink",
        "abilities_lede": "Den första fungerar i webbläsaren direkt. De andra två körs i din egen Claude.",
        "open_tag": "Öppet i webbläsaren", "claude_tag": "Med din Claude",
        "cards": [
            ("Bild till bläck", "Anteckningar, handritningar, logotyper och PDF:er blir streck du kan sudda, lassa, "
             "flytta och färga om, precis som din egen handstil.", "open", "/app", "Öppna verktyget", "note-ink-sv.png"),
            ("Handritning till ritning", "Rita på plattan och få tillbaka en digital ritning med mått, symboler och "
             "ritningshuvud. Markera med pennan så kommer nästa revision.",
             "claude", "/bygg", "Läs om rmink bygg", "bygg-r08.png"),
            ("Arbetsböcker", "Claude skriver en länkad arbetsbok. Du svarar för hand, handstilen blir text och "
             "svaren rättas, med facit i ett dolt lager.", "claude", "/skola", "Läs om rmink skola", "skola-marked.png"),
        ],
        "also": ["Fem gråtonsstilar", "PDF och SVG som vektorer", "Skicka direkt till din reMarkable",
                 "Ta fotot med mobilen", "Flera filer i en anteckningsbok"],
        "for_eyebrow": "rmink för",
        "for_h": "Gjort för ett visst jobb",
        "for_lede": "Samma penna, riktad mot en publik och ett behov.",
        "audience": [
            ("skola", "/skola", "För lärare, föräldrar och elever", "Öva för hand, utan skärmar att klicka i.",
             "8 grupper · 65 moment · åk 1–9", "Läs om rmink skola", "skola-answers.png"),
            ("bygg", "/bygg", "För dig som bygger, ritar eller granskar småhus",
             "Från handritning till ritning, i revisionsvarv.",
             "33 ritsymboler · 53 granskningsregler · 43 varuslag", "Läs om rmink bygg", "bygg-r00.png"),
        ],
        "how_eyebrow": "Bild till bläck",
        "how_h": "Från foto till platta",
        "how": [
            ("Släpp in ett foto", "Ett foto av anteckningar, en handritning, en logotyp eller en PDF. I mobilen tar du fotot direkt."),
            ("Se bläcket", "Välj platta och stil. Förhandsvisningen visar precis vad du får."),
            ("Lägg det på plattan", "Skicka direkt till reMarkable, eller ladda ner anteckningsboken och lägg över den."),
        ],
        "claude_h": "rmink i din egen Claude",
        "claude_p": "Handritningar, ritningar och arbetsböcker körs i din egen Claude, på ditt eget Claude-konto. "
                    "Lägg till rmink som MCP-server i Claude Code eller Claude Desktop och fråga på.",
        "claude_note": "För att nå plattan behöver du rmapi och en reMarkable-prenumeration, eller bara "
                       "USB-kabeln. Du kör några kommandon i en terminal.",
        "open_eyebrow": "Öppet åt båda håll",
        "usb_h": "Ingen prenumeration? Ta kabeln",
        "usb_p": "Handritningar, ritningar och arbetsböcker ska till plattan och tillbaka. Det går genom "
                 "reMarkable Cloud, eller över USB-kabeln: sätt i plattan, slå på dess USB-gränssnitt och "
                 "säg till rmink en gång.",
        "usb_note": "Över kabeln kan rmink inte skapa eller flytta mappar på plattan. Dem gör du där, och "
                    "rmink säger vilken som behövs. Det här gäller rmink i din Claude och på "
                    "kommandoraden; verktyget i webbläsaren skickar via molnet eller ger dig en fil.",
        "plugin_h": "Ta med egna delar",
        "plugin_p": "Andra paket kan bygga ut rmink: ett annat sätt att nå plattan, filformat in och ut, "
                    "kommandon och verktyg för Claude. Innehållspaket lägger till symboler, varuslag, regler "
                    "och moment för arbetsböcker som vanliga textfiler, utan kod.",
        "plugin_docs": "Så skriver du ett plugin", "plugin_example": "Se exemplet",
        "foot_open": "Utan molnet, och plugin",
        "free_h": "Gratis, och det förblir så",
        "free_p": "rmink är öppen källkod under AGPL-3.0. Om det sparar dig tid får du gärna stötta med 100 kr.",
        "source": "Källkod", "support": "Stöd rmink · 100 kr",
        "foot_tools": "Verktyg", "foot_for": "rmink för", "foot_about": "Om",
        "foot_image": "Bild till bläck", "foot_sketch": "Handritning till ritning", "foot_video": "Se filmen",
        "films": "Filmer", "more_films": "Fler filmer",
        "devices": "Testat på reMarkable 2. Paper Pro, Paper Pure och Move är i beta.",
        "legal": "rmink är fri programvara (AGPL-3.0). Fristående från reMarkable AS.",
        "video": "/promo/rmink-promo-sv.mp4", "poster": "/promo/poster-sv.jpg",
    },
}


def e(text: str) -> str:
    return html.escape(text, quote=True)


def head(t: dict, *, title: str, desc: str, path: str, image: str) -> str:
    return f"""<!doctype html>
<html lang="sv">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website">
<meta property="og:locale" content="sv_SE">
<meta property="og:site_name" content="rmink">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}{image}">
<meta property="og:image:secure_url" content="{SITE}{image}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="627">
<meta property="og:image:alt" content="{e(t["image_alt"])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE}{image}">
{ICON}
{FONTS}
<link rel="stylesheet" href="/site.css">
"""


def bar(t: dict) -> str:
    return f"""<header class="bar"><div class="wrap">
  <a class="brand" href="{t["home"]}">rmink</a>
  <nav>
    <a href="{t["home"]}#abilities">{t["nav"][0]}</a>
    <a href="{t["home"]}#for">{t["nav"][1]}</a>
    <button type="button" data-video="default">{t["nav"][2]}</button>
  </nav>
  <a class="btn primary small" href="/app">{t["open_tool"]}</a>
</div></header>
"""


def hegwaldr() -> str:
    """The line that signs the site: Hegwaldr's colour logo for dark ground, on the night-blue footer."""
    svg = (ROOT / "promo" / "brand" / "hegwaldr-lockup-color-dark.svg").read_text().replace("<svg ", '<svg role="img" aria-label="Hegwaldr" ', 1)
    return f'<p class="by"><span>rmink av</span>{svg}</p>'


def footer(t: dict) -> str:
    return f"""<footer><div class="wrap">
  <div class="cols">
    <div><b>{t["foot_tools"]}</b><ul>
      <li><a href="/app">{t["foot_image"]}</a></li>
      <li><a href="{t["sketch"]}">{t["foot_sketch"]}</a></li>
      <li><a href="{t["home"]}#claude">{t["claude_h"]}</a></li>
      <li><a href="{t["home"]}#open">{t["foot_open"]}</a></li>
    </ul></div>
    <div><b>{t["foot_for"]}</b><ul>
      <li><a href="/skola">rmink skola</a></li>
      <li><a href="/bygg">rmink bygg</a></li>
    </ul></div>
    <div><b>{t["foot_about"]}</b><ul>
      <li><a href="{GITHUB}" rel="noopener">{t["source"]}</a></li>
      <li><a href="{SUPPORT}" rel="noopener">{t["support"]}</a></li>
      <li><a href="/filmer">{t["films"]}</a></li>
    </ul></div>
  </div>
  <p>{t["devices"]}</p>
  <p>{t["legal"]}</p>
  {hegwaldr()}
</div></footer>
"""


def dialog(t: dict) -> str:
    return f"""<dialog id="video-dialog" aria-label="{t["nav"][2]}">
  <button type="button" class="close" aria-label="{t["close"]}">×</button>
  <video controls playsinline preload="none"></video>
</dialog>
<script src="/site.js" defer></script>
"""


def cmd(t: dict, command: str) -> str:
    return (
        f'<div class="cmd"><code>{e(command)}</code>'
        f'<button type="button" data-copy="{e(command)}" data-done="{t["copied"]}">{t["copy"]}</button></div>'
    )


def home() -> str:
    t = TEXT["sv"]
    cards = "\n".join(
        f"""    <article class="card">
      <div class="sheet"><img src="/home/{img}" alt="" loading="lazy" width="800" height="1067"></div>
      <span class="tag{" open" if tag == "open" else ""}">{t["open_tag"] if tag == "open" else t["claude_tag"]}</span>
      <h3>{name}</h3>
      <p>{text}</p>
      <a class="more" href="{href}">{link} →</a>
    </article>"""
        for name, text, tag, href, link, img in t["cards"]
    )
    audience = "\n".join(
        f"""    <article class="card audience">
      <div class="body">
        <p class="who">{who}</p>
        <h3>rmink {key}</h3>
        <p class="need">{need}</p>
        <p class="facts">{facts}</p>
        <a class="more" href="{href}">{link} →</a>
      </div>
      <div class="sheet"><img src="/home/{img}" alt="" loading="lazy" width="800" height="1067"></div>
    </article>"""
        for key, href, who, need, facts, link, img in t["audience"]
    )
    also = "".join(f"<li>{x}</li>" for x in t["also"])
    how = "\n".join(f"    <li><h3>{a}</h3><p>{b}</p></li>" for a, b in t["how"])
    return (
        head(t, title=t["title"], desc=t["desc"], path=t["path"], image="/og.jpg")
        + f"""</head>
<body data-video="{t["video"]}" data-poster="{t["poster"]}">
{bar(t)}
<main>
<section class="hero"><div class="wrap">
  <div class="text">
    <span class="eyebrow">{t["hero_eyebrow"]}</span>
    <h1><span>{t["h1"][0]}</span><span class="stroke">{t["h1"][1]}</span></h1>
    <p class="lede">{t["lede"]}</p>
    <div class="actions">
      <a class="btn primary" href="/app">{t["try"]}</a>
      <button type="button" class="btn" data-video="default"><span class="play" aria-hidden="true">▶</span> {t["watch"]}</button>
    </div>
    <p class="note">{t["free_note"]} <a href="/filmer">{t["more_films"]} →</a></p>
  </div>
  <figure class="stack">
    <img class="photo" src="/home/note-photo-sv.jpg" alt="{t["photo"]}" width="480" height="600">
    <div class="tablet"><img src="/home/note-ink-sv.png" alt="{t["ink"]}" width="800" height="1067"></div>
  </figure>
</div></section>

<section id="abilities"><div class="wrap">
  <div class="head">
    <span class="eyebrow">{t["abilities_eyebrow"]}</span>
    <h2>{t["abilities_h"]}</h2>
    <p class="lede">{t["abilities_lede"]}</p>
  </div>
  <div class="grid">
{cards}
  </div>
  <ul class="also">{also}</ul>
</div></section>

<section id="for"><div class="wrap">
  <div class="head">
    <span class="eyebrow">{t["for_eyebrow"]}</span>
    <h2>{t["for_h"]}</h2>
    <p class="lede">{t["for_lede"]}</p>
  </div>
  <div class="grid two">
{audience}
  </div>
</div></section>

<section id="how"><div class="wrap">
  <div class="head">
    <span class="eyebrow">{t["how_eyebrow"]}</span>
    <h2>{t["how_h"]}</h2>
  </div>
  <ol class="steps">
{how}
  </ol>
</div></section>

<section id="open"><div class="wrap split">
  <div class="prose">
    <span class="eyebrow">{t["open_eyebrow"]}</span>
    <h2>{t["usb_h"]}</h2>
    <p>{t["usb_p"]}</p>
    {cmd(t, USB_USE)}
    <p class="note">{t["usb_note"]}</p>
  </div>
  <div class="prose">
    <span class="eyebrow">&nbsp;</span>
    <h2>{t["plugin_h"]}</h2>
    <p>{t["plugin_p"]}</p>
    <div class="actions">
      <a class="btn small" href="{PLUGIN_DOCS}" rel="noopener">{t["plugin_docs"]}</a>
      <a class="btn small" href="{PLUGIN_EXAMPLE}" rel="noopener">{t["plugin_example"]}</a>
    </div>
  </div>
</div></section>

<section id="claude"><div class="wrap split">
  <div class="prose">
    <h2>{t["claude_h"]}</h2>
    <p>{t["claude_p"]}</p>
    {cmd(t, MCP_ADD)}
    <p class="note">{t["claude_note"]}</p>
  </div>
  <div class="prose">
    <h2>{t["free_h"]}</h2>
    <p>{t["free_p"]}</p>
    <div class="actions">
      <a class="btn small" href="{GITHUB}" rel="noopener">{t["source"]}</a>
      <a class="btn small" href="{SUPPORT}" rel="noopener">{t["support"]}</a>
    </div>
  </div>
</div></section>
</main>
{footer(t)}{dialog(t)}</body>
</html>
"""
    )


def get_started(t: dict, prompt: str, example: str, usb: str) -> str:
    return f"""<section id="kom-igang"><div class="wrap split">
  <div class="prose">
    <span class="eyebrow">{t["claude_tag"]}</span>
    <h2>Kom igång</h2>
    <p>Det här körs i din egen Claude, på ditt eget Claude-konto. Hos rmink är det gratis. Du behöver kunna
    köra några kommandon i en terminal, och <a href="https://docs.astral.sh/uv/" rel="noopener">uv</a> installerat.</p>
    <p class="warn">Testat på reMarkable 2. Övriga plattor är i beta, och koordinaterna i arbetsböcker är bara
    verifierade på rm2.</p>
  </div>
  <ol class="steps" style="grid-template-columns:minmax(0,1fr)">
    <li><h3>Lägg till rmink i Claude</h3>{cmd(t, MCP_ADD)}</li>
    <li><h3>Installera rmapi</h3><p>Med <a href="{RMAPI}" rel="noopener">rmapi</a> kommer rmink åt din platta
    via reMarkable Cloud.</p></li>
    <li><h3>Koppla plattan</h3><p>Hämta en engångskod på
    <a href="{CONNECT}" rel="noopener">my.remarkable.com</a> och ge den till Claude.</p></li>
    <li><h3>{prompt}</h3>{cmd(t, example)}</li>
    <li class="alt"><h3>Ingen prenumeration? Ta kabeln</h3><p>Hoppa över steg 2 och 3. Sätt i plattan med
    USB-kabeln, slå på USB-gränssnittet under Inställningar → Lagring och kör:</p>{cmd(t, USB_USE)}
    <p class="note">{usb}</p></li>
  </ol>
</div></section>
"""


def vertical(*, path: str, title: str, desc: str, eyebrow: str, h1: tuple[str, str], lede: str,
             folder: str, video: str, watch: str, steps: str, steps_h: str, body: str, image: str) -> str:  # fmt: skip
    t = dict(TEXT["sv"])
    return (
        head(t, title=title, desc=desc, path=path, image=image)
        + f"""</head>
<body data-video="/promo/{folder}/{video}.mp4" data-poster="/promo/{folder}/poster.jpg">
{bar(t)}
<main>
<section class="hero"><div class="wrap">
  <div class="text">
    <span class="eyebrow">{eyebrow}</span>
    <h1><span>{h1[0]}</span><span class="stroke">{h1[1]}</span></h1>
    <p class="lede">{lede}</p>
    <div class="actions">
      <a class="btn primary" href="#kom-igang">Kom igång</a>
      <button type="button" class="btn" data-video="default"><span class="play" aria-hidden="true">▶</span> {watch}</button>
    </div>
    <span class="tag">{t["claude_tag"]}</span>
  </div>
  <button type="button" class="poster" data-video="default" aria-label="{watch}">
    <img src="/promo/{folder}/poster.jpg" alt="" width="864" height="1080"><span>▶ {watch}</span>
  </button>
</div></section>

<section><div class="wrap">
  <div class="head"><span class="eyebrow">Riktiga sidor, inte en mockup</span><h2>{steps_h}</h2></div>
  <ol class="steps four">
{steps}
  </ol>
</div></section>
{body}</main>
{footer(t)}{dialog(t)}</body>
</html>
"""
    )


def step(img: str, h: str, p: str) -> str:
    return (
        f'    <li><div class="tablet"><img src="/home/{img}" alt="" loading="lazy" width="800" height="1067"></div>'
        f"<h3>{h}</h3><p>{p}</p></li>"
    )


def skola() -> str:
    catalog = tomllib.loads((ROOT / "src/rmink/workbook/data/skola.toml").read_text(encoding="utf-8"))
    groups = catalog["group"]
    subjects: dict[str, list[str]] = {}
    for g in groups:
        subjects.setdefault(g.get("folder", ""), []).append(g["title"])
    rows = "".join(
        f"<div><b>{subject}</b><span>{', '.join(names)}</span></div>" for subject, names in subjects.items()
    )
    topics = sum(len(g["topic"]) for g in groups)
    steps = "\n".join([
        step("skola-cover.png", "Claude skriver", "En arbetsbok med innehåll, länkar och svarsrutor landar i rätt ämnesmapp."),
        step("skola-answers.png", "Eleven svarar", "Med pennan, som på papper. Skriv i rutan och kryssa i flerval."),
        step("skola-marked.png", "rmink rättar", "Handstilen blir text och varje svar får poäng och kommentar."),
        step("skola-facit.png", "Tänd facit", "Facit ligger i ett dolt lager: rätt svar och hur man tänker."),
    ])  # fmt: skip
    body = (
        f"""<section><div class="wrap">
  <div class="head"><span class="eyebrow">Det här ingår</span>
    <h2>{len(groups)} grupper och {topics} moment, årskurs 1–9</h2>
    <p class="lede">Eller be om något eget: Claude skriver en arbetsbok om vilket ämne som helst och lägger den i en egen mapp.</p>
  </div>
  <div class="facts-list">{rows}</div>
</div></section>
"""
        + get_started(
            TEXT["sv"], "Be om en arbetsbok", "Gör en arbetsbok i Plus och minus för årskurs 3",
            "Över kabeln kan rmink inte skapa mappar: du gör arbetsbokens mapp på plattan, och rmink säger "
            "vilken som saknas. Ritningar har gått hela varv den vägen på reMarkable 2; arbetsböcker går "
            "samma väg men är inte provade över kabeln än.",
        )
    )
    return vertical(
        path="/skola",
        title="rmink skola: skriv för hand, rmink rättar",
        desc="Arbetsböcker på din reMarkable. Claude skriver dem, eleven svarar för hand och rmink rättar. "
             "Matematik, svenska och engelska för årskurs 1–9.",
        eyebrow="rmink skola", h1=("Skriv för hand.", "rmink rättar."),
        lede="Arbetsböcker på din reMarkable. Claude skriver dem, eleven svarar för hand, och svaren rättas "
             "direkt på plattan. Inga tangentbord, inga skärmar att klicka i.",
        folder="skola", video="rmink-skola-real-sv-4x5", watch="Se filmen (71 s)",
        steps=steps, steps_h="Ett varv i en arbetsbok", body=body, image="/promo/skola/og.jpg",
    )  # fmt: skip


def bygg() -> str:
    steps = "\n".join([
        step("bygg-r00.png", "Du ritar", "För hand på plattan: mått, text och frågor."),
        step("bygg-r01.png", "rmink ritar digitalt", "Raka linjer, måttlinjer och ritningshuvud. Svara med pennan på SVAR-raderna."),
        step("bygg-alt.png", "Välj alternativ", "Upp till fyra lösningar med lager, U-värde, vikt och kostnadsnivå."),
        step("bygg-r08.png", "Nästa revision", "Äldre revisioner flyttas till Tidigare. Garaget här är revision 8."),
    ])  # fmt: skip
    body = (
        """<section><div class="wrap">
  <div class="head"><span class="eyebrow">Det här ingår</span>
    <h2>Mer än raka streck</h2>
    <p class="lede">Claude slår upp, och rmink räknar i kod i stället för att gissa.</p>
  </div>
  <div class="facts-list">
    <div><b>Mått och mängder</b><span>Längder, areor, vinklar, taklutning, mängder och vikt.</span></div>
    <div><b>Kunskapsbas</b><span>160 termer, 43 varuslag, 12 typkonstruktioner och 53 granskningsregler med källa (BFS, PBL, PBF, ElSL).</span></div>
    <div><b>33 ritsymboler</b><span>Även handritade varianter känns igen.</span></div>
  </div>
  <p class="warn" style="margin-top:28px">Ritningarna är ett underlag, inte konstruktionshandlingar. Konstruktör och kommun har sista ordet.</p>
  <p style="margin-top:20px"><a href="/ritning">Prova den interaktiva demon →</a></p>
</div></section>
"""
        + get_started(
            TEXT["sv"], "Rita digitalt en handritning", "Rita ritningen Garage digitalt i mappen rmink på min reMarkable",
            "Över kabeln kan rmink inte skapa eller flytta mappar: gör en mapp för ritningen i rmink på "
            "plattan och lägg handritningen där. Revisionerna hamnar bredvid varandra i stället för i Tidigare. "
            "Provat i fyra varv på reMarkable 2.",
        )
    )
    return vertical(
        path="/bygg",
        title="rmink bygg: rita du, rmink ritar digitalt",
        desc="Rita på din reMarkable och få tillbaka en digital ritning med mått och symboler. Markera med "
             "pennan och nästa revision kommer. För småhus, altaner och garage.",
        eyebrow="rmink bygg", h1=("Rita du.", "rmink ritar digitalt."),
        lede="Från handritning till ritning, i revisionsvarv, för småhus, altaner och garage. Du markerar med "
             "pennan på plattan, och nästa revision kommer tillbaka dit.",
        folder="bygg", video="rmink-bygg-real-sv-4x5", watch="Se filmen (60 s)",
        steps=steps, steps_h="Ett garage, från handritning till revision 8", body=body, image="/promo/bygg/og.jpg",
    )  # fmt: skip


# The films of /filmer: id (the address /filmer?film=<id>), title, what it shows,
# seconds, width:height, the file under public/promo, the source in promo/out
# (None: the file is already on the site, put there by its own page), and the
# second its poster is taken from.
FILMS = [
    ("laxan", "Läxan", "Alva gör läxan vid köksbordet: pappa beställer en arbetsbok, hon svarar för hand, "
     "och rmink rättar och visar facit.", 60, (9, 16), "laxa/rmink-laxa-sv-9x16.mp4",
     "rmink-laxa-sv-9x16-tommy.mp4", 20),
    ("kalendern", "Kalendern", "Boka med pennan på fyra sätt, läs av från mobilen och få tillbaka veckan med "
     "Google Kalenders möten bredvid dina egna.", 86, (9, 16), "kalender/rmink-kalender-sv-9x16.mp4",
     "rmink-kalender-sv-9x16-tommy.mp4", 26.4),
    ("skolan", "Skolan", "Arbetsböcker i matte, svenska och engelska: enval, flerval, skrivna svar och "
     "kartfrågor, rättade direkt på plattan.", 71, (4, 5), "skola/rmink-skola-real-sv-4x5.mp4", None, 16),
    ("arbetsboken", "En riktig arbetsbok", "Plus och minus på en riktig platta: elevens egen handstil, den "
     "rättade revisionen, facit och resultatsidan.", 52, (4, 5), "skola/rmink-arbetsbok-sv-4x5.mp4",
     "rmink-skola-real-sv-4x5-tommy.mp4", 21),
    ("bygg", "Bygg: garaget", "Ett garage från handritning till revision 8: digital ritning, frågor på "
     "SVAR-rader och ett nytt varv för varje svar.", 60, (4, 5), "bygg/rmink-bygg-real-sv-4x5.mp4", None, 12),
    ("garaget", "Garaget och alternativen", "Hur tjock ska plattan vara? rmink visar alternativen A–D med för- "
     "och nackdelar, och svaret skrivs med pennan.", 60, (4, 5), "garage/rmink-garage-sv-4x5.mp4",
     "rmink-garage-sv-4x5-tommy.mp4", 30),
    ("bastun", "Bastun", "Kim ritar en bastu i stugan, svarar på frågorna och tar ritningen till snickaren, "
     "som ringar in dörren.", 60, (4, 5), "bastu/rmink-bastu-sv-4x5.mp4", "rmink-bastu-sv-4x5-tommy.mp4", 30),
    ("ritning", "Från handritning till digital ritning", "Hela tanken i ett svep: rita, få en digital ritning, "
     "markera och få nästa revision. Med varianter, detaljer och export.", 161, (4, 5),
     "sketch/rmink-sketch-sv-4x5.mp4", None, 12),
    ("bastun-ops", "Bastun till Open PDF Studio", "Samma bastu som PDF i skala på A3, öppnad i Open PDF Studio "
     "med lager att släcka och mått att ta.", 60, (9, 16), "bastu-ops/rmink-bastu-ops-sv-9x16.mp4",
     "rmink-bastu-ops-sv-9x16-tommy.mp4", 30),
    ("ops", "Ritningen på bygget", "Ett A3-ark läggs på plattan, pennan skriver på det, och bläcket kommer "
     "tillbaka in i PDF:en som ett eget lager.", 60, (9, 16), "ops/rmink-ops-sv-9x16.mp4",
     "rmink-ops-sv-9x16-tommy.mp4", 30),
    ("rmink", "rmink i korthet", "Ett foto av en lapp blir riktiga pennstreck som går att sudda, flytta och "
     "färga om. Porträtt, logotyper och skuggning.", 84, (9, 16), "rmink-promo-sv-9x16.mp4",
     "rmink-promo-sv-9x16-tommy.mp4", 33.5),
]  # fmt: skip


def filmer() -> str:
    t = dict(TEXT["sv"])
    title = "rmink: filmer"
    desc = "Korta filmer om rmink på reMarkable: läxan, kalendern, skolan, bygg och ritningar. Gjorda för mobilen."
    cards = "\n".join(
        f"""    <article class="film" id="{key}">
      <button type="button" class="poster" data-video="/promo/{file}" data-poster="/promo/filmer/{key}.jpg"
        data-ratio="{w}/{h}" data-film="{key}" aria-label="Spela {e(name)}">
        <img src="/promo/filmer/{key}.jpg" alt="" loading="lazy" width="540" height="675"><span>▶ {secs} s</span>
      </button>
      <h3>{e(name)}</h3>
      <p>{e(text)}</p>
      <p class="links"><a href="/filmer?film={key}">Länk till filmen</a> · <a href="/promo/{file}">Bara videon</a></p>
    </article>"""
        for key, name, text, secs, (w, h), file, _, _ in FILMS
    )
    first = FILMS[0]
    return (
        head(t, title=title, desc=desc, path="/filmer", image="/og.jpg")
        + f"""</head>
<body data-video="/promo/{first[5]}" data-poster="/promo/filmer/{first[0]}.jpg" data-ratio="{first[4][0]}/{first[4][1]}">
{bar(t)}
<main>
<section><div class="wrap">
  <div class="head">
    <span class="eyebrow">{t["films"]}</span>
    <h1 class="plain">Se rmink i arbete</h1>
    <p class="lede">Korta filmer med berättarröst, gjorda för mobilen. Tryck på en bild för att spela, eller
    skicka länken under den.</p>
  </div>
  <div class="films">
{cards}
  </div>
</div></section>
</main>
{footer(t)}{dialog(t)}</body>
</html>
"""
    )


def films() -> None:
    """Copy the films of /filmer from promo/out and take a poster from each. A film
    that its own page already put on the site is left where it is."""
    import subprocess

    posters = PUBLIC / "promo" / "filmer"
    posters.mkdir(parents=True, exist_ok=True)
    for key, _, _, secs, _, file, source, at in FILMS:
        dest = PUBLIC / "promo" / file
        if source:
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Copied with the index first, so it starts to play before it has all arrived.
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(OUT / source), "-c", "copy", "-movflags", "+faststart", str(dest)],
                check=True,
            )  # fmt: skip
        length = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dest)],
            check=True, capture_output=True, text=True,
        ).stdout)  # fmt: skip
        if round(length) != secs:
            raise SystemExit(f"{key}: the film is {length:.0f} s, the page says {secs} s")
        # The top of the frame, 4:5: the caption and the tablet, also from a 9:16 film.
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(dest), "-frames:v", "1",
             "-vf", "crop=iw:iw*5/4:0:0,scale=540:675", "-q:v", "4", str(posters / f"{key}.jpg")],
            check=True,
        )  # fmt: skip
        print(key, dest.relative_to(PUBLIC), f"{dest.stat().st_size / 1e6:.1f} MB")


def images() -> None:
    """Scale the real output in promo/out for the web. Pages are cropped to the
    tablet's shape so the cards and frames line up."""
    from PIL import Image

    dest = PUBLIC / "home"
    dest.mkdir(exist_ok=True)

    def page(src: Path, name: str, width: int = 800) -> None:
        im = Image.open(src).convert("RGB")
        im = im.crop((0, 0, im.width, min(im.height, round(im.width * 4 / 3))))
        im = im.resize((width, round(width * 4 / 3)), Image.LANCZOS)
        # A few greys are enough for black ink on white, and far smaller.
        im.quantize(32).save(dest / name, optimize=True)

    page(OUT / "note-sv-preview.png", "note-ink-sv.png")
    photo = Image.open(OUT / "note-sv.jpg").convert("RGB")
    photo.thumbnail((480, 600))
    photo.save(dest / "note-photo-sv.jpg", quality=82, optimize=True)
    for src, name in {
        "bygg/r00-p01.png": "bygg-r00.png",
        "bygg/r01-p01.png": "bygg-r01.png",
        "bygg/r01-p02.png": "bygg-alt.png",
        "bygg/r08-p01.png": "bygg-r08.png",
        "real/r01-p01.png": "skola-cover.png",
        "real/r01-p02.png": "skola-answers.png",
        "real/r02-p02.png": "skola-marked.png",
        "real/r02-p02-facit.png": "skola-facit.png",
    }.items():
        page(OUT / src, name)


def fonts() -> None:
    """Copy Hegwaldr's fonts (promo/brand, SIL Open Font License) to where site.css reads them."""
    import shutil

    out = PUBLIC / "fonts"
    out.mkdir(exist_ok=True)
    brand = ROOT / "promo" / "brand"
    for name in [*FONT_FILES, "LICENSE-barlow-semi-condensed.txt", "LICENSE-inter.txt"]:
        shutil.copyfile(brand / name, out / name)


def main() -> None:
    fonts()
    if "--images" in sys.argv:
        images()
    if "--films" in sys.argv:
        films()
    pages = {
        "home-sv.html": home(),
        "skola.html": skola(),
        "bygg.html": bygg(),
        "filmer.html": filmer(),
    }
    for name, content in pages.items():
        (PUBLIC / name).write_text(content, encoding="utf-8")
        print(name, len(content))
    # The rewrites these pages need, for a quick look when something 404s.
    print(json.dumps(sorted(pages)))


if __name__ == "__main__":
    main()
