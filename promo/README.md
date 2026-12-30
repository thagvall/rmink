# rmink: promovideon

En video på 98 sekunder i 1080×1350 (4:5) på svenska (den första promon; `promo/promo-video`
är den som ligger på webbplatsen nu). Den renderas bildruta för bildruta ur `timeline.html`
med Playwright och Chrome och kodas sedan med ffmpeg.

```bash
# från repots rot, med projektets venv (+ playwright, segno)
python promo/make_note.py sv promo/out/note-sv.jpg   # lappen som "fotas" i demon
python promo/make_face.py ~/Downloads/Tommy_porträtt_Linkedln_220531.jpg  # porträttscenen
python promo/make_shade.py                           # porträttet i varje skuggningsstil
python promo/build_data.py                           # omvandla med rmink → strokes.json
rmink web --port 8771 &                              # appen som den ser ut nu, för appscenen
python promo/capture_desktop.py sv
python promo/render.py sv --stills 3,15,24,28,36,50,64,80        # snabbt granskningsark
python promo/render.py sv                            # → promo/out/rmink-promo-sv.mp4
python promo/render.py sv --cover 3.2
python promo/make_share.py    # → deploy/vercel/public: sidan /video, med video och stillbild
                              #   från promo/promo-video (rmink-promo-sv-4x5-tommy.mp4)
```

`make_note.py` och `build_data.py` behöver typsnittet Caveat i
`promo/out/assets/Caveat.ttf` (OFL, från github.com/google/fonts). Texterna ligger
i `i18n.json`. QR-koderna på slutkortet görs med `segno`.
Inläggstexterna finns i `post-texts.md`.

## Varumärket

Videon bär Hegwaldrs ljusa tema (`promo/brand/`, kopior från hegwaldr-repot):
Barlow Semi Condensed i rubriker, Inter i text, havsblått och lite gult, nattblått
i den mörka scenen. Logotypen ligger längs överkanten och slutkortet är signerat
"rmink – av" (`by` i `i18n.json`) med den. Appen, plattan och chattfönstret visas
som de är; omvandlat bläck är användarens eget innehåll och bär ingen logotyp.

## Den publika webbplatsen

`promo/site/build.py` skapar startsidan, `/skola`, `/bygg` och `/filmer` i
`deploy/vercel/public/`; lägg till `--images` för att hämta sidbilderna från `out/`
och ur exemplens PDF:er. `promo/site/og.py` tar delningsbilderna: sidornas
övre del så som den ser ut. Bilden till `/video` görs av `make_share.py --shots`.

Människorna och tingen är ritade och kommer ur `promo/site/scenes.py`, som bär
filmernas former. Det finns två sorter:

- **Vid bordet** (`bord`): plattan uppifrån med en riktig sida, handen med pennan
  i sammanhangets ärmfärg och ett föremål bredvid. Du anger vilken punkt på sidan
  som ska ligga mitt i bilden (`focus`) och var pennspetsen står (`tip`), båda som
  delar av sidan räknat från dess övre vänstra hörn.
- **Scenen** (`SCENES`): människorna vid sitt bord, framifrån, en SVG per sammanhang
  i `deploy/vercel/public/scenes/`.

Ett nytt sammanhang under "rmink för" är tre saker:

1. en post i `CONTEXTS` i `build.py` (namn, vem det är för, behovet på en rad,
   bildtext, sidbild, ärmfärg, föremål),
2. en scen i `scenes.py`, tillagd i `SCENES` under samma nyckel,
3. en sidbild i `images()`, om sidan inte redan finns i `public/home/`.

Har posten `href` står det **Finns nu** och hela rutan leder dit. Utan `href` står
det **På väg**, utan länk och utan löfte: sajten lovar inte det en besökare inte
kan göra själv. Bara påhittade exempel visas, aldrig en kunds material, och en
kartbild behöver sin källrad (`credit`).

Händerna är inte ritade. De är bilder av MakeHuman-händer (CC0) som ställs i rätt
grepp och renderas i Blender av `promo/hander/gor.py`, till `promo/out/hander/`.
`build.py --hands` gör små kopior av dem till `/hander/` på sajten; vilken hand som
hör till vilken ärmfärg står i `HANDS` i `scenes.py`. Filmerna läser samma bilder
genom `promo/hander.js` (penna, finger, hand om telefonen och om plattan). En ny
ärmfärg läggs till i `HANDS` i `gor.py`, i `scenes.py` och i `WHO` i `hander.js`.

Filmerna har samma personer. Bygget skriver `promo/shapes.js` ur `scenes.py`, och
en film läser in den med `<script src="../shapes.js">` och `RminkShapes(group)`,
och därefter `../hander.js` och `RminkHands(group)`. Ändra formerna i `scenes.py`,
kör bygget och rendera om filmen; ändra aldrig i `shapes.js`.

Byts en hand eller en scen på sajten ska även dessa göras om: områdesbilderna i den
långa filmen och Sigurd (`promo/3d-video/stenar.py`, sedan hela filmerna), filmernas
bilder på `/filmer` (`build.py --posters`), delningsbilderna (`promo/site/og.py`) och
YouTube-miniatyrerna (`promo/youtube/bygg.py bilder`).

Samma körning skriver det som verktyget `/app` behöver för att se ut som resten:
typsnitten, bilden i den tomma förhandsvisningen (`hand.svg`) och Hegwaldrs
logotyp, alla i `src/rmink/web/static/`. Verktyget ligger i paketet, så dess
utseende går ut först med en ny version.

## The voice

`voice_klon.py` reads a film's `voice.json` in a cloned voice, on this computer; how to run it is
at the top of the file. A voice is a short recording, `out/assets/voices/<name>.wav`, and, if it
needs them, its own settings in `<name>.json`.

`rost/` is for making the voice better:

- `prov.py` reads the same five lines in several ways and builds a blind listening test.
- `inspelning.md` is the text to read when recording, twelve paragraphs in about five minutes.
- `klipp.py` cuts that recording into one clip per paragraph.

`ljud.py` sets the levels for every film: the voice at about -12.5 LUFS, music and effects well under it. Not louder:
YouTube plays at -14 anyway, and pressed up to -11 the breaths came forward so that the voice sounded out of breath.
`.venv/bin/python promo/ljud.py tommy2` mixes all films again without reading or rendering anything.

`VOICE=<name>` chooses the voice when `3d-video/sound.py` and `hegwaldr-video/sound.py` mix a film.
