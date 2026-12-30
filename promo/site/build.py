"""Build the public site pages into deploy/vercel/public: the home page, /skola
/bygg and /filmer, in Swedish. Run from the repo root:

    python promo/site/build.py            # pages
    python promo/site/build.py --images   # also the pictures, from promo/out
    python promo/site/build.py --films    # also the films of /filmer and their posters
    python promo/site/build.py --posters  # also the posters alone, from the films in promo/out
    python promo/site/build.py --hands    # also the hands of the tables, from promo/hander/gor.py

site.css and site.js in deploy/vercel/public are hand-written. Pictures need
Pillow and the local promo/out, which is why they are a separate step.

The drawn pictures come from scenes.py: the table from above with the tablet, the
hand and the pen, and one scene with people for each context in CONTEXTS. A new
context is one entry there and one scene in scenes.py.
"""

from __future__ import annotations

import html
import json
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenes  # noqa: E402
from scenes import bord, thing  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "deploy" / "vercel" / "public"
OUT = ROOT / "promo" / "out"
SITE = "https://rmink.hegwaldr.eu"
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
                "Sudda, flytta och förstora strecken, precis som din egen handstil.",
        "try": "Prova gratis", "watch": "Se filmen",
        "free_note": "Gratis och öppen källkod. Inget konto behövs.",
        "photo": "ett foto", "ink": "riktigt, redigerbart bläck på plattan",
        "abilities_eyebrow": "Förmågor",
        "abilities_h": "Tre saker pennan kan göra med rmink",
        "abilities_lede": "Den första fungerar i webbläsaren direkt. De andra två körs i din egen Claude.",
        "open_tag": "Öppet i webbläsaren", "claude_tag": "Med din Claude",
        "cards": [
            ("Bild till bläck", "Foton, anteckningar, handritningar, logotyper och PDF:er blir streck du kan sudda, lassa, "
             "flytta och förstora, precis som din egen handstil.", "open", "/app", "Öppna verktyget", "note"),
            ("Handritning till ritning", "Rita på plattan och få tillbaka en digital ritning med mått, symboler och "
             "ritningshuvud. Markera med pennan så kommer nästa revision.",
             "claude", "/bygg", "Läs om rmink bygg", "ritning"),
            ("Arbetsböcker", "Claude skriver en länkad arbetsbok. Du svarar för hand, handstilen blir text och "
             "svaren rättas, med facit i ett dolt lager.", "claude", "/skola", "Läs om rmink skola", "arbetsbok"),
        ],
        "also": ["Fem gråtonsstilar", "PDF och SVG som vektorer", "Skicka direkt till din reMarkable",
                 "Ta fotot med mobilen", "Flera filer i en anteckningsbok"],
        "for_eyebrow": "rmink för",
        "for_h": "Samma penna, olika jobb",
        "for_lede": "Åtta sammanhang där pennan gör jobbet. Sex finns nu, två är på väg.",
        "live": "Finns nu", "soon": "På väg",
        "map_credit": "Kartdata © OpenStreetMap-bidragsgivare.",
        "how_eyebrow": "Bild till bläck",
        "how_h": "Från foto till platta",
        "how": [
            ("Släpp in ett foto", "Ett porträtt, dina anteckningar, en handritning, en logotyp eller en PDF. I mobilen tar du fotot direkt."),
            ("Se bläcket", "Välj platta och stil. Förhandsvisningen visar precis vad du får."),
            ("Lägg det på plattan", "Skicka direkt till reMarkable, eller ladda ner anteckningsboken. Sudda, ändra storlek och rita vidare med pennan."),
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
        "video": "https://youtu.be/aEcMzswccX0", "ratio": "16/9",
    },
}


# The carpenter's ring round the sauna door on r02, as the sauna film draws it (page pixels).
RING = ("M750 404 C819 400 865 457 862 513 C858 580 810 619 741 618 C677 616 641 566 644 503 "
        "C648 448 686 402 761 406")  # fmt: skip

# The contexts of "rmink för", in the order the page shows them. scenes.SCENES has the scene
# of each. On the table under the scene lies `page` (a file in public/home, see images()):
# `focus` is the page point in the middle of the picture, `tip` the one the pen touches, both
# in parts of the page from its top left. `things` are scenes.thing() arguments. A context
# with `href` is one a visitor can use today; without it the page says "På väg" and
# promises nothing.
CONTEXTS = [
    {"key": "skola", "short": "Skola", "name": "rmink skola", "who": "För lärare, föräldrar och elever",
     "need": "Öva för hand. Svaren rättas direkt på plattan.",
     "alt": "Alva gör läxan vid köksbordet, med pappa bredvid.",
     "page": "skola-laxa.png", "focus": (.5, .36), "tip": (.13, .4), "hand": "red",
     "href": "/skola", "link": "Läs om rmink skola"},
    {"key": "bygg", "short": "Bygg", "name": "rmink bygg", "who": "För dig som bygger, ritar eller granskar",
     "need": "Rita för hand. Få en digital ritning tillbaka, varv för varv.",
     "alt": "Stefan och snickaren går igenom ritningen i stugan.",
     "page": "bygg-bastu-r02.png", "focus": (.5, .27), "tip": (.542, .217), "hand": "orange", "ink": RING,
     "things": [("rule", 76, 34, 28, 82)],
     "href": "/bygg", "link": "Läs om rmink bygg"},
    {"key": "kalender", "short": "Kalender", "name": "rmink kalender", "who": "För dig som planerar med penna",
     "need": "Boka och bocka av med pennan. Kalendern i mobilen följer med.",
     "alt": "Veckan planeras vid skrivbordet, med mobilen bredvid plattan.",
     "page": "kalender-dag.png", "focus": (.47, .42), "tip": (.745, .527), "hand": "blue",
     "things": [("phone", 86.5, 10, 10.5)],
     "href": "/filmer?film=kalendern", "link": "Se filmen Kalendern"},
    {"key": "konsult", "short": "Konsult", "name": "rmink konsult", "who": "För konsulter och deras kunder",
     "need": "Sätt ett kryss på skalan. Märkets plats blir ett tal.",
     "alt": "En konsult och en kund i ett möte, med en radar på tavlan bakom dem.",
     "page": "konsult-radar.png", "focus": (.53, .5), "tip": (.71, .467), "hand": "grey",
     "href": f"{GITHUB}/blob/main/docs/forms.md", "link": "Läs om formulären"},
    {"key": "karta", "short": "Karta", "name": "rmink karta", "who": "För dig som leder, letar eller planerar",
     "need": "Märk ut på kartan. Få avstånd, väg och det som ligger nära.",
     "alt": "En person vid en väggkarta med en väg och platser utmärkta.",
     "page": "karta-nara.png", "focus": (.5, .4), "tip": (.755, .443), "hand": "forest",
     "things": [("compass", 86, 12, 12)], "credit": True,
     "href": f"{GITHUB}/blob/main/docs/karta.md", "link": "Läs om kartan"},
    {"key": "konst", "short": "Konst", "name": "rmink konst", "who": "För dig som tecknar",
     "need": "Huvud, kropp och rörelser från många vinklar, som streck att rita vidare på.",
     "alt": "En tecknare i ateljén, med ett huvud på staffliet.",
     "page": "konst-huvud.png", "focus": (.47, .38), "tip": (.62, .43), "hand": "dark",
     "things": [("pencil", 71, 44, 30, 78)],
     "href": f"{GITHUB}/blob/main/docs/konst.md", "link": "Läs om rmink konst"},
    {"key": "beredskap", "short": "Beredskap", "name": "rmink beredskap", "who": "För samordnaren på en trygghetspunkt",
     "need": "Hushåll, behov och förråd i en pärm att kryssa i.",
     "alt": "Samordnaren och en granne framför trygghetspunktens förråd, med en lykta på bordet.",
     "page": "beredskap-laget.png", "focus": (.47, .3), "tip": (.62, .452), "hand": "olive",
     "things": [("torch", 76, 38, 28, -82)]},
    {"key": "sigurd", "short": "Sigurd", "name": "rmink för Sigurd", "who": "För verksamhetsarkitekter",
     "need": "En arkitekturmodell som en länkad pärm att bläddra i.",
     "alt": "En arkitekt framför en skärm med en modell av rutor och relationer.",
     "page": "sigurd-vy.png", "focus": (.45, .36), "tip": (.56, .46), "hand": "navy"},
]  # fmt: skip
CONTEXT = {c["key"]: c for c in CONTEXTS}


def e(text: str) -> str:
    return html.escape(text, quote=True)


def picture(c: dict, *, lazy: bool = True) -> str:
    """A context's picture: the scene with its people, and under it their table with a real page."""
    loading = ' loading="lazy"' if lazy else ""
    return (
        f'<img class="scen" src="/scenes/{c["key"]}.svg" alt="{e(c["alt"])}" width="1100" height="825"{loading}>'
        + bord(c["page"], aspect=16 / 9, zoom=c.get("zoom", .84), focus=c["focus"], at=c.get("at", (.44, .5)),
               tip=c["tip"], hand=c["hand"], size=.62, ink=c.get("ink", ""), lazy=lazy,
               things="".join(thing(*args) for args in c.get("things", [])))
    )  # fmt: skip


def stone(t: dict, c: dict) -> str:
    """One context under "rmink för": its picture with the rune stone's rounded top, then the words."""
    live = "href" in c
    rel = ' rel="noopener"' if live and c["href"].startswith("http") else ""
    more = f'\n      <a class="more" href="{c["href"]}"{rel}>{c["link"]}&nbsp;→</a>' if live else ""
    credit = f'\n      <p class="credit">{t["map_credit"]}</p>' if c.get("credit") else ""
    return f"""    <article class="sten" id="for-{c["key"]}">
      <div class="bild">{picture(c)}</div>
      <span class="lage {"nu" if live else "snart"}">{t["live"] if live else t["soon"]}</span>
      <h3>{c["name"]}</h3>
      <p class="who">{c["who"]}</p>
      <p class="need">{c["need"]}</p>{credit}{more}
    </article>"""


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
  <iframe hidden title="{t["nav"][2]}" allow="autoplay; encrypted-media; fullscreen; picture-in-picture"
    referrerpolicy="strict-origin-when-cross-origin"></iframe>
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
    photo = '<img class="foto" src="/home/face-photo.jpg" alt="{}" width="480" height="600"{}>'
    # The top: the portrait as ink on the tablet, the photo it came from, and the hand that has drawn the glasses.
    top = bord("face-ink.png", aspect=.92, zoom=.64, at=(.63, .5), tip=(.848, .398), cls="fri", alt=t["ink"], lazy=False,
               extra=photo.format(t["photo"], ""))  # fmt: skip
    close_ups = {
        "note": bord("face-ink.png", aspect=4 / 3, zoom=.8, focus=(.5, .45), at=(.6, .5), tip=(.848, .398), size=.8,
                     extra=photo.format("", ' loading="lazy"')),
        "ritning": bord("bygg-r01.png", aspect=4 / 3, zoom=1.0, focus=(.5, .74), tip=(.8, .845), hand="green", size=.8),
        "arbetsbok": bord("skola-marked.png", aspect=4 / 3, zoom=1.0, focus=(.5, .57), tip=(.4, .4), hand="red", size=.8),
    }  # fmt: skip
    cards = "\n".join(
        f"""    <article class="card">
      {close_ups[pic]}
      <span class="tag{" open" if tag == "open" else ""}">{t["open_tag"] if tag == "open" else t["claude_tag"]}</span>
      <h3>{name}</h3>
      <p>{text}</p>
      <a class="more" href="{href}">{link}&nbsp;→</a>
    </article>"""
        for name, text, tag, href, link, pic in t["cards"]
    )
    chapters = "".join(f'<a href="#for-{c["key"]}">{c["short"]}</a>' for c in CONTEXTS)
    stones = "\n".join(stone(t, c) for c in CONTEXTS)
    also = "".join(f"<li>{x}</li>" for x in t["also"])
    # From photo to tablet: the portrait beside the phone, its ink in three styles, and on the tablet with the
    # shirt erased, the head made smaller and glasses drawn on.
    portrait = photo.format("", ' loading="lazy"')
    sheets = "".join(f'<img class="blad {place}" src="/home/face-{n}.png" alt="{alt}" width="600" height="800" loading="lazy">'
                     for n, place, alt in (("raster", "bak v", "Raster"), ("blyerts", "bak h", "Blyerts"), ("kontur", "", "Kontur")))  # fmt: skip
    figures = [
        scenes.tabletop(portrait + thing("phone", 62, 10, 15, 10), aspect=1.6, cls="foto-mitt"),
        scenes.tabletop(sheets, aspect=1.6),
        bord("face-edit.png", aspect=1.6, zoom=.86, focus=(.5, .43), tip=(.745, .418)),
    ]
    how = "\n".join(f"    <li>{fig}<h3>{a}</h3><p>{b}</p></li>" for (a, b), fig in zip(t["how"], figures, strict=True))
    return (
        head(t, title=t["title"], desc=t["desc"], path=t["path"], image="/og.jpg")
        + f"""</head>
<body data-video="{t["video"]}" data-ratio="{t["ratio"]}">
{bar(t)}{scenes.SPRITE}<main>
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
  <figure>{top}</figure>
</div></section>
<nav class="kapitel" aria-label="{t["for_eyebrow"]}"><div class="wrap"><span>{t["for_eyebrow"]}</span>{chapters}</div></nav>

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
  <div class="stenar">
{stones}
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
             folder: str, film: str, watch: str, steps: str, steps_h: str, body: str, image: str,
             steps_eyebrow: str = "Riktiga sidor, inte en mockup", scene: dict | None = None,
             steps_more: str = "", scene_film: tuple[str, str] | None = None) -> str:  # fmt: skip
    """`scene_film` (a film's id on /filmer, the button's words) lets the picture play
    another film than the page's own (`film`, also an id): the one the picture is taken from."""
    t = dict(TEXT["sv"])
    scene = picture(CONTEXT[folder] | (scene or {}), lazy=False)
    play = f'data-video="default"><span>▶ {watch}</span>'
    if scene_film:
        play = f"{film_data(scene_film[0])}><span>▶ {scene_film[1]}</span>"
    return (
        head(t, title=title, desc=desc, path=path, image=image)
        + f"""</head>
<body {film_data(film)}>
{bar(t)}{scenes.SPRITE}<main>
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
  <div class="bild stor">{scene}<button type="button" class="spela" {play}</button></div>
</div></section>

<section><div class="wrap">
  <div class="head"><span class="eyebrow">{steps_eyebrow}</span><h2>{steps_h}</h2></div>
  <ol class="steps four">
{steps}
  </ol>{steps_more}
</div></section>
{body}</main>
{footer(t)}{dialog(t)}</body>
</html>
"""
    )


def step(img: str, h: str, p: str, *, zoom: float = 1.08, focus: tuple[float, float] = (.5, .5),
         tip: tuple[float, float] | None = None, hand: str = "blue", ink: str = "") -> str:  # fmt: skip
    """One step of a round: the page on the tablet, near enough to read what the step is about,
    and the hand where the pen is at work."""
    return f"    <li>{bord(img, aspect=1, zoom=zoom, focus=focus, tip=tip, hand=hand, size=.7 / zoom, ink=ink)}<h3>{h}</h3><p>{p}</p></li>"


def film_data(key: str) -> str:
    """What site.js needs to play one film of /filmer, by its id there. A film on YouTube
    brings its own picture, so only a file on the site gets a poster."""
    _, _, _, _, (w, h), file, _, _ = next(f for f in FILMS if f[0] == key)
    if file.startswith(YOUTUBE):
        return f'data-video="{file}" data-ratio="{w}/{h}"'
    return f'data-video="/promo/{file}" data-poster="/promo/filmer/{key}.jpg" data-ratio="{w}/{h}"'


def film_button(key: str, words: str) -> str:
    """A button that plays one film of /filmer, by its id there."""
    return (f'<p class="mer-film"><button type="button" class="btn" {film_data(key)}>'
            f'<span class="play" aria-hidden="true">▶</span> {words}</button></p>')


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
        step("skola-cover.png", "Claude skriver", "En arbetsbok med innehåll, länkar och svarsrutor landar i rätt ämnesmapp.",
             focus=(.5, .42)),
        step("skola-answers.png", "Eleven svarar", "Med pennan, som på papper. Skriv i rutan och kryssa i flerval.",
             tip=(.7, .41), hand="red"),
        step("skola-marked.png", "rmink rättar", "Handstilen blir text och varje svar får poäng och kommentar."),
        step("skola-facit.png", "Tänd facit", "Facit ligger i ett dolt lager: rätt svar och hur man tänker.",
             focus=(.5, .58)),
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
        folder="skola", film="skolan", watch="Se filmen (71 s)",
        scene_film=("laxan", "Se filmen Läxan (60 s)"),
        steps=steps, steps_h="Ett varv i en arbetsbok", body=body, image="/promo/skola/og.jpg",
    )  # fmt: skip


def bygg() -> str:
    steps = "\n".join([
        step("bygg-r00.png", "Rita för hand", "För hand på plattan: mått, text och frågor.", focus=(.5, .45),
             tip=(.675, .605), hand="green"),
        step("bygg-r01.png", "rmink ritar digitalt", "Raka linjer, måttlinjer och ritningshuvud. Svara med pennan på SVAR-raderna.",
             focus=(.5, .6), tip=(.8, .845), hand="green"),
        step("bygg-alt.png", "Välj alternativ", "Upp till fyra lösningar med lager, U-värde, vikt och kostnadsnivå.",
             focus=(.5, .42)),
        step("bygg-r08.png", "Nästa revision", "Äldre revisioner flyttas till Tidigare. Garaget här är revision 8.",
             focus=(.5, .42)),
    ])  # fmt: skip
    bastu = "\n".join([
        step("bygg-bastu-r01.png", "Två frågor på ritningen", "Kamin med ved eller el? Hur långt är det till tomtgränsen? "
             "Stefan svarar på SVAR-raderna.", focus=(.5, .58)),
        step("bygg-bastu-r02.png", "Mötet med snickaren", "Snickaren ringar in bastudörren med pennan: den ska öppnas utåt.",
             focus=(.5, .36), tip=(.542, .217), hand="orange", ink=RING),
        step("bygg-bastu-r03.png", "Nästa revision", "I revision 3 är dörren vänd, och ändringen står i listan under ritningen.",
             focus=(.5, .36)),
    ])  # fmt: skip
    body = (
        f"""<section id="bastun"><div class="wrap">
  <div class="head"><span class="eyebrow">Exempel 2 · Bastun</span>
    <h2>En bastu, från stugan till snickaren</h2>
    <p class="lede">Stefan ritar en bastu för hand, svarar på frågorna och tar ritningen till ett möte.</p>
  </div>
  <ol class="steps">
{bastu}
  </ol>
  {film_button("bastun", "Se filmen Bastun (60 s)")}
</div></section>
"""
        + """<section><div class="wrap">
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
        folder="bygg", film="garaget", watch="Se filmen (60 s)",
        steps=steps, steps_h="Ett garage, från handritning i varv med frågor och alternativ", body=body,
        image="/promo/bygg/og.jpg",
        # The page is about the garage, so its picture shows the garage: the answer on r01
        steps_eyebrow="Exempel 1 · Garaget", steps_more="\n  " + film_button("garaget", "Se filmen Garaget (60 s)"),
        scene={"page": "bygg-r01.png", "focus": (.5, .74), "tip": (.8, .845), "hand": "green", "ink": ""},
    )  # fmt: skip


# The films of /filmer: id (the address /filmer?film=<id>), title, what it shows,
# seconds, width:height, the film's YouTube address or its file under public/promo,
# the source in promo/out (None: the file is already on the site, put there by its
# own page), and the second its poster is taken from.
YOUTUBE = "https://youtu.be/"
FILMS = [
    ("laxan", "Läxan", "Alva gör läxan vid köksbordet: pappa beställer en arbetsbok, hon svarar för hand, "
     "och rmink rättar och visar facit.", 62, (9, 16), YOUTUBE + "1cJ8XTAt5Ws",
     "rmink-laxa-sv-9x16-tommy2.mp4", 20),
    ("kalendern", "Kalendern", "Boka med pennan på fyra sätt, läs av från mobilen och få tillbaka veckan med "
     "Google Kalenders möten bredvid dina egna.", 86, (9, 16), YOUTUBE + "fAP2CeLdsiw",
     "rmink-kalender-sv-9x16-tommy2.mp4", 26.4),
    ("skolan", "Skolan", "Arbetsböcker i matte, svenska och engelska: enval, flerval, skrivna svar och "
     "kartfrågor, rättade direkt på plattan.", 73, (16, 9), YOUTUBE + "slCw0-NGGcE",
     "rmink-skola-sv-4x5-tommy2.mp4", 16),
    ("arbetsboken", "En riktig arbetsbok", "Plus och minus på en riktig platta: elevens egen handstil, den "
     "rättade revisionen, facit och resultatsidan.", 54, (16, 9), YOUTUBE + "VZG7mAFSwUQ",
     "rmink-skola-real-sv-4x5-tommy2.mp4", 21),
    ("bygg", "Bygg: garaget", "Ett garage från handritning till revision 8: digital ritning, frågor på "
     "SVAR-rader och ett nytt varv för varje svar.", 62, (16, 9), YOUTUBE + "Ac33--YBU_U",
     "rmink-bygg-real-sv-4x5-tommy2.mp4", 12),
    ("garaget", "Garaget och alternativen", "Hur tjock ska plattan vara? rmink visar alternativen A–D med för- "
     "och nackdelar, och svaret skrivs med pennan.", 62, (16, 9), YOUTUBE + "3LoW-Rwm7Po",
     "rmink-garage-sv-4x5-tommy2.mp4", 30),
    ("bastun", "Bastun", "Stefan ritar en bastu i stugan, svarar på frågorna och tar ritningen till snickaren, "
     "som ringar in dörren.", 62, (16, 9), YOUTUBE + "FadBBC24tlw", "rmink-bastu-sv-4x5-tommy2.mp4", 30),
    ("ritning", "Från handritning till digital ritning", "Hela tanken i ett svep: rita, få en digital ritning, "
     "markera och få nästa revision. Med varianter, detaljer och export.", 161, (16, 9),
     YOUTUBE + "b9jVbzC_mJU", "rmink-sketch-sv-4x5-tommy2.mp4", 12),
    ("bastun-ops", "Bastun till Open PDF Studio", "Samma bastu som PDF i skala på A3, öppnad i Open PDF Studio "
     "med lager att släcka och mått att ta.", 60, (16, 9), YOUTUBE + "L6uS0fCMr5s",
     "rmink-bastu-ops-sv-9x16-tommy2.mp4", 30),
    ("bastun-3d", "Bastun i 3D", "En handritad bastu blir digital ritning, frågorna besvaras med pennan, och "
     "väggens skikt väljs på plattan. Sedan växer den upp i 3D.", 181, (16, 9), YOUTUBE + "FZacisnuJiI",
     "rmink-bastu-3d-sv-16x9-tommy2.mp4", 125.8),
    ("ops", "Ritningen på bygget", "Ett A3-ark läggs på plattan, pennan skriver på det, och bläcket kommer "
     "tillbaka in i PDF:en som ett eget lager.", 60, (16, 9), YOUTUBE + "uneGCFnjAsg",
     "rmink-ops-sv-9x16-tommy2.mp4", 30),
    ("kartan", "Kartan", "Vattnet är slut i trappuppgången. Maria märker ut behovet på kartan, och rmink "
     "svarar med närmaste mat, vatten och skyddsrum.", 60, (9, 16), YOUTUBE + "qkbjXwRe7B8",
     "rmink-karta-sv-9x16-tommy2.mp4", 23.3),
    ("rmink", "rmink i korthet", "Ett foto av en lapp blir riktiga pennstreck som går att sudda och flytta. "
     "Porträtt, logotyper och skuggning.", 84, (16, 9), YOUTUBE + "xWFpd2KtCGo",
     "rmink-promo-sv-9x16-tommy2.mp4", 33.5),
    ("hegwaldr", "Hegwaldr", "Stenhuggaren ristar en runsten och hugger en dopfunt, vikingen tränar med yxa och "
     "sköld. I dag har de pennan och rösten. En fri berättelse om namnet bakom rmink.", 94, (16, 9), YOUTUBE + "l6pbXUNzgTg",
     "hegwaldr-film-sv-16x9-tommy2.mp4", 14),
]  # fmt: skip


# The context each film of /filmer belongs to; the one about the tool itself has none, nor
# has the one about the name Hegwaldr.
FILM_CONTEXT = {
    "laxan": "skola", "skolan": "skola", "arbetsboken": "skola", "kalendern": "kalender", "bygg": "bygg",
    "garaget": "bygg", "bastun": "bygg", "ritning": "bygg", "bastun-ops": "bygg", "ops": "bygg",
    "bastun-3d": "bygg",
    "kartan": "karta",
}  # fmt: skip


def filmer() -> str:
    t = dict(TEXT["sv"])
    own = {"rmink": t["foot_image"], "hegwaldr": "Hegwaldr"}
    label = lambda key: CONTEXT[FILM_CONTEXT[key]]["short"] if key in FILM_CONTEXT else own[key]  # noqa: E731
    alone = lambda file: (f'<a href="{file}">Se på YouTube</a>' if file.startswith(YOUTUBE)  # noqa: E731
                          else f'<a href="/promo/{file}">Bara videon</a>')
    title = "rmink: filmer"
    desc = "Korta filmer om rmink på reMarkable: läxan, kalendern, skolan, bygg, ritningar och kartan."
    cards = "\n".join(
        f"""    <article class="film" id="{key}">
      <button type="button" class="poster" {film_data(key)}
        data-film="{key}" aria-label="Spela {e(name)}">
        <img src="/promo/filmer/{key}.jpg" alt="" loading="lazy" width="540" height="675"><span>▶ {secs} s</span>
      </button>
      <span class="lage">{label(key)}</span>
      <h3>{e(name)}</h3>
      <p>{e(text)}</p>
      <p class="links"><a href="/filmer?film={key}">Länk till filmen</a> · {alone(file)}</p>
    </article>"""
        for key, name, text, secs, _, file, _, _ in FILMS
    )
    return (
        head(t, title=title, desc=desc, path="/filmer", image="/og.jpg")
        + f"""</head>
<body {film_data(FILMS[0][0])}>
{bar(t)}
<main>
<section><div class="wrap">
  <div class="head">
    <span class="eyebrow">{t["films"]}</span>
    <h1 class="plain">Se rmink i arbete</h1>
    <p class="lede">Korta filmer med berättarröst. Tryck på en bild för att spela, eller skicka länken
    under den.</p>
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


def poster(key: str, film: Path, at: float) -> None:
    """The film's picture on /filmer: the top of the frame, 4:5, with the caption and the tablet,
    also from a 9:16 film. The film Hegwaldr has only 16:9: the stonemason, between the black
    bars; and Bastun i 3D the model beside the words."""
    import subprocess

    dest = PUBLIC / "promo" / "filmer" / f"{key}.jpg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    crop = {"hegwaldr": "crop=746:932:587:74", "bastun-3d": "crop=760:950:915:30"}.get(key, "crop=iw:iw*5/4:0:0")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(film), "-frames:v", "1",
         "-vf", f"{crop},scale=540:675", "-q:v", "4", str(dest)],
        check=True,
    )  # fmt: skip


def films() -> None:
    """Copy the films of /filmer from promo/out and take a poster from each. A film
    that its own page already put on the site is left where it is."""
    import subprocess

    for key, _, _, secs, _, file, source, at in FILMS:
        # A film on YouTube has only its poster here, taken from the film that was uploaded.
        dest = OUT / source if file.startswith(YOUTUBE) else PUBLIC / "promo" / file
        if source and dest.parent != OUT:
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
        poster(key, dest, at)
        print(key, dest.relative_to(ROOT), f"{dest.stat().st_size / 1e6:.1f} MB")


def hand_drawing():
    """The garage as the owner would draw it by hand: the page of the film Garaget och
    alternativen (promo/garage-video), with the same lines and words. The real r00 was
    typed, so the hand drawing is arranged; the pages after it are the real ones."""
    from PIL import Image, ImageDraw, ImageFont

    k = 2
    im = Image.new("RGB", (1404 * k, 1872 * k), "white")
    d = ImageDraw.Draw(im)
    ink = (26, 26, 24)

    def curve(p0, p1, p2, p3):
        pts = []
        for i in range(61):
            t, u = i / 60, 1 - i / 60
            pts.append(tuple(k * (u**3 * a + 3 * u * u * t * b + 3 * u * t * t * c + t**3 * e)
                             for a, b, c, e in zip(p0, p1, p2, p3, strict=True)))
        d.line(pts, fill=ink, width=5 * k, joint="curve")

    curve((302, 402), (520, 394), (860, 408), (1100, 400))
    curve((1100, 400), (1106, 560), (1096, 800), (1102, 1000))
    curve((1102, 1000), (860, 1006), (520, 994), (298, 1000))
    curve((298, 1000), (294, 800), (306, 600), (302, 402))
    for text, x, y, size in [("6000", 630, 378, 76), ("4500", 1122, 722, 76), ("Garage", 590, 712, 98),
                             ("Bottenplatta - hur tjock?", 245, 1160, 76), ("Alternativ?", 245, 1240, 76)]:
        font = ImageFont.truetype(str(OUT / "assets" / "Caveat.ttf"), size * k)
        font.set_variation_by_axes([700])
        d.text((x * k, y * k), text, font=font, fill=ink, anchor="ls")
    return im


def stamped(page: str) -> str:
    """Give each film and poster address a mark made from the file, so a browser that has
    kept an older film under the same name fetches the new one."""
    import hashlib
    import re

    def mark(m):
        file = PUBLIC / m[2].lstrip("/")
        if not file.is_file():
            return m[0]
        return f'{m[1]}="{m[2]}?v={hashlib.sha1(file.read_bytes()).hexdigest()[:8]}"'

    return re.sub(r'(data-video|data-poster)="(/promo/[^"?]+)"', mark, page)


def garage_r01():
    """The answered r01 of the garage, with UTKAST and "handritningen" on the sheet
    (promo/garage-video/utkast.py wrote the page without the pen): the real pen strokes
    are laid on that page."""
    from PIL import Image, ImageChops

    answered, blank, page = (Image.open(OUT / "bygg" / f"r01-p01{n}.png").convert("RGB") for n in ("", "-blank", "-blank-u"))
    pen = ImageChops.difference(answered, blank).convert("L").point(lambda v: 255 if v > 8 else 0)
    return Image.composite(answered, page, pen)


def images() -> None:
    """Scale the real output in promo/out for the web. Pages are cropped to the
    tablet's shape so the cards and frames line up."""
    from PIL import Image

    dest = PUBLIC / "home"
    dest.mkdir(exist_ok=True)

    def page(src: Path | Image.Image, name: str, width: int = 800) -> None:
        im = (src if isinstance(src, Image.Image) else Image.open(src)).convert("RGB")
        im = im.crop((0, 0, im.width, min(im.height, round(im.width * 4 / 3))))
        im = im.resize((width, round(width * 4 / 3)), Image.LANCZOS)
        # A few greys are enough for black ink on white, and far smaller.
        im.quantize(32).save(dest / name, optimize=True)

    page(OUT / "note-sv-preview.png", "note-ink-sv.png")
    photo = Image.open(OUT / "note-sv.jpg").convert("RGB")
    photo.thumbnail((480, 600))
    photo.save(dest / "note-photo-sv.jpg", quality=82, optimize=True)
    for src, name in {
        "bygg/r01-p02.png": "bygg-alt.png",
        "bygg/r08-p01-s-u.png": "bygg-r08.png",  # with UTKAST (promo/youtube/ord.py)
        "real/r01-p01.png": "skola-cover.png",
        "real/r01-p02.png": "skola-answers.png",
        "real/r02-p02.png": "skola-marked.png",
        "real/r02-p02-facit.png": "skola-facit.png",
        "bastu/r01-p01.png": "bygg-bastu-r01.png",
        "bastu/r02-p01.png": "bygg-bastu-r02.png",
        "bastu/r03-p01.png": "bygg-bastu-r03.png",
        "kalender/r02-2026-12-14.png": "kalender-dag.png",
    }.items():
        page(OUT / src, name)
    page(hand_drawing(), "bygg-r00.png")
    page(garage_r01(), "bygg-r01.png")
    face(dest)
    # Alva's answered page, as the film Läxan shows it: a frame of the film, cut to the page.
    import io
    import subprocess

    frame = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", "25.5", "-i", str(OUT / "rmink-laxa-sv-9x16-tommy2.mp4"),
         "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    page(Image.open(io.BytesIO(frame)).crop((211, 572, 930, 1531)), "skola-laxa.png")

    # One telling page of each context that has no pictures in promo/out: a page of a
    # made-up example, straight from the PDF rmink wrote. The files are only read.
    import pymupdf

    def pdf_page(doc: pymupdf.Document, index: int, name: str) -> None:
        pm = doc[index].get_pixmap(matrix=pymupdf.Matrix(3, 3))
        page(Image.frombytes("RGB", (pm.width, pm.height), pm.samples), name)

    from rmink.devices import get_device
    from rmink.forms import catalog
    from rmink.forms.build import build_pdf

    methods = pymupdf.open(stream=build_pdf(catalog.catalogue(), get_device("rm2")))
    radar = next(i for i, p in enumerate(methods) if p.get_text().startswith("Radar"))
    pdf_page(methods, radar, "konsult-radar.png")
    for src, index, name in [
        (ROOT / "output" / "Bjorkbacken-r01.pdf", 0, "beredskap-laget.png"),
        (ROOT / "output" / "Kommun-demo r01.pdf", 13, "sigurd-vy.png"),
        # The worktrees of the branches karta and konst.
        (ROOT.parent / "rmink-karta" / "output" / "Läget Kungsholmen 01.pdf", 2, "karta-nara.png"),
        (ROOT.parent / "rmink-konst" / "output" / "Huvudet r01.pdf", 13, "konst-huvud.png"),
    ]:
        pdf_page(pymupdf.open(src), index, name)


def face(dest: Path) -> None:
    """The portrait (promo/make_face.py) as rmink draws it, and what the pen then does with it.

    face-ink has glasses drawn on; in face-edit the shirt is erased and the head made smaller first, as in the 3D film.
    """
    import math

    from PIL import Image, ImageDraw

    from rmink.api import style_previews
    from rmink.options import ConvertOptions, Shading

    src = OUT / "face.jpg"
    Image.open(src).convert("RGB").resize((480, 600), Image.LANCZOS).save(dest / "face-photo.jpg", quality=82, optimize=True)
    names = {Shading.none: "kontur", Shading.halftone: "raster", Shading.pencil: "blyerts"}
    got = {p.style: p.image.convert("RGB") for p in style_previews(src, ConvertOptions(device="rm2"), list(names))}
    for style, name in names.items():
        got[style].resize((600, 800), Image.LANCZOS).quantize(16).save(dest / f"face-{name}.png", optimize=True)

    def glasses(im: Image.Image, k: float, left: float, top: float, width: int) -> None:
        """Round the eyes of a portrait whose corner is at (left, top) and scale k."""
        d, pen = ImageDraw.Draw(im), {"fill": "#16181c", "width": width, "joint": "curve"}
        (ax, ay), (bx, by), ear = ((left + x * k, top + y * k) for x, y in ((355, 505), (620, 465), (800, 440)))
        r = 103 * k
        for x, y in ((ax, ay), (bx, by)):
            turn = [i / 60 * 6.45 - .3 for i in range(61)]
            d.line([(x + math.cos(a) * (r + a), y + math.sin(a) * (r + a) * .86) for a in turn], **pen)
        d.line([(ax + r, ay - 12 * k), ((ax + bx) / 2, (ay + by) / 2 - 28 * k), (bx - r, by + 7 * k)], **pen)
        d.line([(bx + r, by - 8 * k), ear], **pen)

    im = got[Shading.none].copy()
    w, h = im.size
    head = im.copy()
    for x, y, dx, dy in ((0, 1445, w, 430), (1100, 1370, 304, 90), (860, 90, 544, 66), (0, 90, 420, 80)):
        head.paste("white", (x, y, min(w, x + dx), min(h, y + dy)))
    glasses(im, 1.44, 38, 112, 13)     # the portrait's place and size on the page
    im.resize((800, 1067), Image.LANCZOS).quantize(32).save(dest / "face-ink.png", optimize=True)
    small, at = .62, (372 - 140 * .62, 350 - 100 * .62)
    edit = Image.new("RGB", (w, h), "white")
    edit.paste(head.resize((round(w * small), round(h * small)), Image.LANCZOS), (round(at[0]), round(at[1])))
    glasses(edit, 1.44 * small, at[0] + 38 * small, at[1] + 112 * small, 10)
    edit.resize((800, 1067), Image.LANCZOS).quantize(32).save(dest / "face-edit.png", optimize=True)


def fonts() -> None:
    """Copy Hegwaldr's fonts (promo/brand, SIL Open Font License) to where site.css reads them."""
    import shutil

    out = PUBLIC / "fonts"
    out.mkdir(exist_ok=True)
    brand = ROOT / "promo" / "brand"
    for name in [*FONT_FILES, "LICENSE-barlow-semi-condensed.txt", "LICENSE-inter.txt"]:
        shutil.copyfile(brand / name, out / name)


def hands() -> None:
    """The hands of the tables (/hander) and of the tool's empty preview, small enough for the web."""
    from PIL import Image

    dest = PUBLIC / "hander"
    dest.mkdir(exist_ok=True)

    def small(name: str, width: int, path: Path) -> None:
        who, sleeve = scenes.HANDS[name]
        im = Image.open(OUT / "hander" / f"{who}-penna-{sleeve}.png").resize((width, width), Image.LANCZOS)
        im.save(path, quality=82, alpha_quality=80, method=6)
        print(path.relative_to(ROOT), f"{path.stat().st_size / 1000:.0f} kB")

    for name in scenes.HANDS:
        small(name, 1120, dest / f"{name}.webp")
    small("blue", 760, Path(scenes.__file__).with_name("hand.webp"))


def write_scenes() -> None:
    """One SVG for each context's scene, where the pages read them."""
    out = PUBLIC / "scenes"
    out.mkdir(exist_ok=True)
    for key, draw in scenes.SCENES.items():
        (out / f"{key}.svg").write_text(draw(), encoding="utf-8")


def tool_assets() -> None:
    """What the web tool (/app, served from the package) needs to look like the site: the fonts,
    the picture of its empty preview and Hegwaldr's logo for its night-blue foot."""
    import shutil

    static = ROOT / "src" / "rmink" / "web" / "static"
    brand = ROOT / "promo" / "brand"
    (static / "fonts").mkdir(exist_ok=True)
    # The licence travels with the fonts (SIL Open Font License).
    for name in [*FONT_FILES, "LICENSE-barlow-semi-condensed.txt", "LICENSE-inter.txt"]:
        shutil.copyfile(brand / name, static / "fonts" / name)
    (static / "hand.svg").write_text(scenes.preview(), encoding="utf-8")
    logo = (brand / "hegwaldr-lockup-color-dark.svg").read_text().replace("<svg ", '<svg role="img" aria-label="Hegwaldr" ', 1)
    (static / "hegwaldr.svg").write_text(logo, encoding="utf-8")


def main() -> None:
    fonts()
    if "--hands" in sys.argv:
        hands()
    write_scenes()
    # The films draw the same hands and people (promo/<film>/video.html loads the file).
    (ROOT / "promo" / "shapes.js").write_text(scenes.film_shapes(), encoding="utf-8")
    tool_assets()
    if "--images" in sys.argv:
        images()
    if "--films" in sys.argv:
        films()
    elif "--posters" in sys.argv:
        for key, *_, source, at in FILMS:
            poster(key, OUT / source, at)
    pages = {
        "home-sv.html": home(),
        "skola.html": skola(),
        "bygg.html": bygg(),
        "filmer.html": filmer(),
    }
    for name, content in pages.items():
        (PUBLIC / name).write_text(stamped(content), encoding="utf-8")
        print(name, len(content))
    # The rewrites these pages need, for a quick look when something 404s.
    print(json.dumps(sorted(pages)))


if __name__ == "__main__":
    main()
