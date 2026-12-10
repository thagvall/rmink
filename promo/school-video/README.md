# rmink skola-video

En tyst, textad video (cirka 71 s) om rmink skola: ämnena (matte, svenska,
engelska, årskurs 1–9) med sidor som ser olika ut, en kartfråga där bild och
fråga hör ihop, att skapa ett prov på `/rounds`, de tre frågetyperna besvarade
med pennan (enval, flerval, skrivet svar), inlämning med *Kör nästa varv*, den
rättade revisionen, resultatsidan, ett fel svar med sin kommentar och det dolda
facitlagret. De första exemplen är alla rätt; felet kommer senare i ett eget
kapitel. På svenska, i 16:9 (1920×1080) och 4:5 (1080×1350).

`video.html` är en tidslinje som styrs av `window.seek(t)`; `render.py` tar
skärmbilder av den bildruta för bildruta med Playwright och Chrome och kodar
med ffmpeg, som de andra promovideorna.

Allt på plattan är rminks eget. `pages.py` bygger arbetsböckerna med
`rmink.workbook`: ett stavningsprov med de tre frågetyperna (ett val, alla som
stämmer, skrivna svar) som r01 och som den rättade r02, samma prov med ett fel
svar, en geografiarbetsbok med rminks egna Sverigekartor bredvid en kryssfråga
och ovanför ett skrivet svar, och en sida var i matte och engelska. Den
renderar sidorna i grått till `promo/out/skola/`, med det dolda lagret "Facit"
påritat där en sida har ett, och skriver `pages.json`.
Videon lägger elevens handstil och kryss över de sidorna i de riktiga rutorna
(lästa ur `pages.json`), och gula ramar som pekar ut saker. En arbetsbok har
inga bilder och inga ämnesfärger, så videon har inga. Telefonen följer
`web/static/rounds.html`: dess texter, layout och färger.
Fortfarande ritat: plattans ram och verktygsfält, dess lagermeny, pennan och
telefonens ram. Sidorna är på svenska, som produkten.

```bash
# från repots rot, med projektets venv (+ playwright)
python promo/school-video/pages.py             # arbetsbokens sidor → promo/out/skola/
python promo/school-video/render.py sv wide --stills 3,10,19,27,35,42,48,55,60   # granskningsark
python promo/school-video/render.py sv wide    # → promo/out/rmink-skola-sv-16x9.mp4
python promo/school-video/render.py sv tall    # → promo/out/rmink-skola-sv-4x5.mp4
```

Öppna `video.html?t=27` genom en lokal server (`python -m http.server -d promo`)
för att titta på ett ögonblick i en webbläsare.

## Varumärket

Videon bär Hegwaldrs identitet, som `promo/kalender-video`: en nattblå scen,
bildtexter i Barlow Semi Condensed (versaler) och Inter, gult för kapitlet och
steget i stegraden, och logotypen stort de första två sekunderna, sedan uppe
till vänster och på det ljusa slutkortet under "rmink – av". Typsnitten och
färglogotyperna finns i `promo/brand/` (kopior från hegwaldr-repot).

Sidorna och appen är rminks egna och lämnas som de är; märket på sidorna är det
rmink trycker självt. `mark.svg` och `lockup.svg` här används inte längre av
videon.
