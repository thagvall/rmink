# rmink bygg-video: bastun

En tyst, textad video (60 s, svenska). Stefan ritar en bastu inomhus i stugan,
Claude ritar den digitalt och ställer två frågor, Stefan svarar på SVAR-raderna,
och r02 går till ett möte med snickaren. Snickaren ringar in bastudörren och
skriver "utåt", och r03 vänder den, innan firman bygger efter r03.
16:9 och 4:5.

Stefan, firman, handritningen och handstilen är påhittade. Sidorna är inte foton
av en platta, men de är rminks egna: `pages.py` skriver ritningen som JSON, som
Claude skulle göra, och bygger r01–r03 med `build_revision`. Inget skickas eller
sparas i ritningsmappen. Plattan är reMarkable 2 från `promo/laxa-video/`;
ikonerna i verktygsfältet är ritade efter en beskrivning.

```bash
# från repots rot, med projektets venv
python promo/bastu-video/pages.py promo/out/bastu
python promo/bastu-video/render.py sv wide --stills 9,25,31,47,52   # granskningsark
python promo/bastu-video/render.py sv wide    # promo/out/rmink-bastu-sv-16x9.mp4
python promo/bastu-video/render.py sv tall    # promo/out/rmink-bastu-sv-4x5.mp4
```

Lägen på sidan anges i rm2:s skärmpixlar (1404 x 1872).

## Varumärket

Videon bär Hegwaldrs identitet, på samma sätt som `promo/kalender-video/`:
nattblått för bordet och textfälten, gult som accent, Barlow Semi Condensed
för kapitel, rubriker, stegrad och etikett, Inter för texten. Logotypen fyller
de första två sekunderna med "rmink – av Hegwaldr", ligger sedan längs
överkanten och avslutar det ljusa slutkortet. Typsnitt och logotyper finns i
`promo/brand/` (kopior från hegwaldr-repot). Stugan, människorna, plattan och
Claudes fönster behåller sina egna färger.

På plattan är sidorna byggda på nytt med rmink 2.30, så namnrutan bär
"RMINK AV" och Hegwaldr-logotypen som rmink trycker den, och ritningen ligger
fri från verktygsfältet. Bläcket som läggs över sidorna (svaren, ringen och
"utåt") är placerat för just de här sidorna: kör `pages.py` igen och
kontrollera dem om rminks layout ändras.
