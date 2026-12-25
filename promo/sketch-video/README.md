# Videon om handritning till digital ritning

En textad video (cirka 2 min 40 s) som presenterar idén: problemet,
kretsloppet, sedan ett kapitel per scenario (digital ritning, granskningsvarv,
varianter, detaljvy, pappersritning, export) och vad som är byggt.
På svenska, i 16:9 (1920×1080) och 4:5 (1080×1350).

`video.html` är en tidslinje som styrs av `window.seek(t)`; `render.py` tar
skärmbilder av den bildruta för bildruta med Playwright och Chrome och kodar
med ffmpeg, som promovideon i `promo/`. Alla streck kommer från demodatan, så
bygg den först (se `promo/sketch-demo/README.md`).

```bash
# från repots rot, med projektets venv (+ playwright)
python promo/sketch-video/render.py sv wide --stills 4,22,40,58,90,122   # granskningsark
python promo/sketch-video/render.py sv wide    # → promo/out/rmink-sketch-sv-16x9.mp4
python promo/sketch-video/render.py sv tall    # → promo/out/rmink-sketch-sv-4x5.mp4
```

Texterna ligger i tabellen `TX` överst i `video.html`.
Handstilstypsnittet är `promo/out/assets/Caveat.ttf`, som för promovideon.

## Utseendet

Videon har samma stil som `promo/laxa-video`: Hegwaldrs mörka scen (nattblått,
gult för kapitlet och steget i stegraden; Barlow Semi Condensed och Inter),
logotypen stort i de första sekunderna, i övre vänstra hörnet hela vägen och på
det ljusa slutkortet, signerat "rmink – av Hegwaldr". Varumärkesfilerna delas i
`promo/brand/`.

Plattan är läxvideons ritade reMarkable: ljusgrå ram, ryggen längs vänsterkanten
och verktygsfältet längs skärmens vänsterkant, med anteckningsbokens namn under.
Det skärmen visar är rminks egna streck från demodatan (`promo/sketch-demo`,
gjord med `rmink.drawing`): handritningen, de digitala ritningarna med sina
namnrutor och "RMINK AV HEGWALDR", revisionerna. Det pennan skriver (den första
ritningen, markeringarna, kryssen och bockarna) skrivs streck för streck under
en pennhand, och plattan kommer nära medan den markeras. De gula ramarna med
nummer pekar ut grupperna rmink hittar och finns inte på e-pappret.
Pennfärgerna är plattans egna (Paper Pro).

## På webbplatsen

`make_site.py` publicerar demon och videorna som en egen ingång på
rmink.hegwaldr.eu, utan att röra appens startsida:

```bash
python promo/sketch-video/make_site.py         # sidor och stillbilden till delningsbilden (en bildruta
                                               # ur videon) i deploy/vercel/public
python promo/sketch-video/make_site.py --shots # delningsbilder (1200 × 627) från de byggda sidorna
```

| URL | Sida |
|---|---|
| `/ritning` (också de äldre `/sketch`, `/sketch/sv`, `/skiss`) | interaktiv demo med "Se videon" |
| `/ritning?demo` | samma sida med videon öppen, från YouTube |
| `/ritning/video` (också de äldre `/sketch/video`, `/sketch/video/sv`) | delningslänk för LinkedIn: förhandstaggar, sedan sidan med videon öppen |

Webbplatsen finns bara på svenska. Adresserna är omskrivningar i
`deploy/vercel/vercel.json`; de äldre svenska adresserna visar samma sidor, och
de borttagna engelska filerna leds om. LinkedIn cachar länkförhandsvisningar;
delningsbildernas namn bär en hash av innehållet, och Post Inspector
(linkedin.com/post-inspector) uppdaterar ett cachat kort.

## Rösten

`voice.json` innehåller vad som sägs och när.

```bash
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/sketch-video/voice.json tommy   # → …-tommy.mp4
```
