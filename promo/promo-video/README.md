# rmink: promovideon (ny)

Huvudpromon, 84 sekunder, i samma form som läxvideon: Hegwaldrs mörka utseende,
ett kapitel och en rubrik bredvid plattan, en stegrad längs nederkanten och
Tommys röst. Bara på svenska. Den ersätter `promo/timeline.html` (den gamla,
ljusa videon), som lämnas som den är.

```bash
# från repots rot, med projektets venv (+ playwright)
python promo/make_face.py PORTRAIT.jpg                 # en gång: promo/out/face.jpg
python promo/make_shade.py                             # en gång: porträttet i varje skuggningsstil
python promo/promo-video/pages.py                      # riktigt bläck → promo/out/promo/
rmink web --port 8792 --no-open &                      # verktyget, för skärmbilderna
python promo/promo-video/web.py                        # riktiga webbsidan → promo/out/promo/web-*.png
python promo/promo-video/render.py sv wide --stills 3.5,10,16,21,27,33,38,47,51,54,62,69,72,78
python promo/promo-video/render.py sv phone            # → promo/out/rmink-promo-sv-9x16.mp4
python promo/promo-video/render.py sv tall             # → …-4x5.mp4
python promo/promo-video/render.py sv wide             # → …-16x9.mp4
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/promo-video/voice.json tommy
```

Rendera ett format i taget. Sista raden läser `voice.json` med Tommys klonade
röst, på den här datorn, och skriver `…-tommy.mp4` bredvid varje video.

## Det som är riktigt

`pages.py` kör själva omvandlaren (`rmink.api.render`, Paper Pro) och sparar
dess streck i `promo/out/promo/data.json`. Allt på plattan är det resultatet,
streck för streck:

- den handskrivna lappen (fotot kommer från `promo/make_note.py`), 168 streck,
  märkta efter vad de är så att en rad kan suddas och ritningen flyttas och färgas om
- porträttet, 1 676 streck, märkta ansikte och skjorta
- "Hej!" och "rmink" i handstil, och Hegwaldrs logotyp från dess SVG
- skuggningsstilarna: omvandlarens egna förhandsbilder (`make_shade.py`)

Webbappen i datorn är den riktiga: `web.py` öppnar verktyget (`rmink web`), släpper in
lappen, väljer Paper Pro och laddar ner, och sparar en skärmbild av hela sidan i varje
läge. Videon visar dem som fönstret skulle, lutar sig in mot förhandsvisningen och rullar
ner till knappen som sidan gjorde. Ritat för videon: plattan och dess verktygsfält (som i
läxvideon), datorn runt webbsidan, handen som släpper fotot och pekar,
Claude-fönstret, glasögonen och markeringsramarna. Omvandlat bläck är
användarens eget innehåll, så ingen sida bär Hegwaldr-skölden.

## Ord och röst

De svenska orden följer besluten från 2026-12-09: rita och ritning, aldrig
"skiss". Ingen replik är ett ensamt ord; den klonade rösten kan inte säga ett
ensamt ord. I `voice.json` läses "reMarkable" som "remarkabel", stavningen
Tommy valde på gehör.

## Varumärket

Hegwaldrs mörka tema från `promo/brand/`: logotypen stort de första två
sekunderna, sedan i hörnet; slutkortet är ljust och signerat "rmink – av" med
logotypen.
