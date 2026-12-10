# rmink: läxan

En tyst, textad animation på 60 s på svenska: Alva, 9 år, och hennes pappa gör
läxan vid köksbordet. Pappa beställer en arbetsbok i provläge av Claude på
datorn, Alva svarar för hand, Claude läser och rättar, nästa revision kommer
med tre rätt och ett fel, facitlagret visar hur man tänker och Alva rättar sitt
svar.

Illustrationerna och sidorna är ritade i `video.html`, en SVG-tidslinje med
`seek(t)`; personerna och sidorna är påhittade. Den följer det rmink gör:
Claude med rmink körs på datorn, ett prov har inga lösningar förrän det är
rättat, och nytt bläck i en besvarad ruta rättas igen.

```bash
python promo/laxa-video/render.py sv wide --stills 2,21,45,50   # granskningsark
python promo/laxa-video/render.py sv wide    # → promo/out/rmink-laxa-sv-16x9.mp4
python promo/laxa-video/render.py sv tall    # → promo/out/rmink-laxa-sv-4x5.mp4
python promo/laxa-video/render.py sv phone   # → promo/out/rmink-laxa-sv-9x16.mp4 (stående, telefon)
```

## Plattan

Plattan är ritad som en reMarkable 2: grått e-papper utan färg på skärmen, en
ljus ram med mörk metallrygg till vänster, och verktygsfältet längs skärmens
vänsterkant. Facit tänds med lagerknappen och ögat i lagerpanelen. Sidan följer
det rmink trycker: `Rätt 1/1 p`, den grå etiketten `Facit`, sidfoten. Namn och
poäng står bredvid plattan, eftersom de är dokumentets namn och Claudes rapport.
Ikonerna är ritade efter en beskrivning, inte kalkerade från en skärmbild av en
platta; jämför dem med ett riktigt verktygsfält.

## Varumärket

Videon bär Hegwaldrs identitet: nattblått för bordet, gult som accent, Barlow
Semi Condensed för kapitel och rubriker och Inter för texten. Logotypen står
stort de första två sekunderna med "rmink – av Hegwaldr", sedan längs
överkanten och på slutkortet. Filerna delas i `promo/brand/` (kopior från
hegwaldr-repot; typsnitten under SIL Open Font License). I de stående formaten
står namn och poäng till höger om logotypen. På plattan har sidan den lilla
sköld som rmink trycker i nedre vänstra hörnet på en arbetsbokssida efter
omslaget (16 pt hög, 42 pt in), med dokumentets namn till höger om den. Köket
och AI-scenen är som de var.

## Rösten

`voice.json` innehåller vad som sägs och när.

```bash
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/laxa-video/voice.json tommy   # → …-tommy.mp4
```

`voice_klon.py` läser replikerna med en klonad röst på den här datorn; se dess
docstring. Inspelningen av rösten stannar i `promo/out/`, utanför repot.
