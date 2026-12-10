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

`promo/site/build.py` skapar startsidan, `/skola` och `/bygg` i
`deploy/vercel/public/`; lägg till `--images` för att skala om bilderna från `out/`.
`promo/site/og.py <adress>` tar delningsbilderna från en körande kopia av
webbplatsen. En ny målgrupp är en post i `audience` i `build.py` plus en sida.
