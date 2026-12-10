# rmink: bastun, från handritning till Open PDF Studio

En textad video på 60 s på svenska, byggd på användarens egen basturitning
(rmink/Bygg/Bastu på plattan): den första handritningen, den digitala r01 med fyra
frågor, svaren skrivna med pennan, r06 och r10, ritningen som PDF i skala på A3,
och Open PDF Studio med lagren släckta och tända och gaveln uppmätt.
16:9, 4:5 och 9:16.

Det här är riktigt: handritningens streck (Bastu r00 skiss), sidorna r01, r05, r06
och r10, de handskrivna svaren på sida 2 i r05, PDF:en och skärmbilderna från
Open PDF Studio (2026.45.0; alla lager tända, sedan Matt, Text och Symboler släckta,
och ett avstånd längs gaveln: 2001 mm i 1:20). Det här är det inte: stugan, händerna
och chatten är illustrationer, och PDF:en är gjord av r10 skriven på nytt i
`pages.py`, eftersom ritningens JSON ligger i webbläsarens lagring för /rounds och
inte på disk. Den högra panelen i Open PDF Studio är bortskuren: den visar
filens sökväg och användarnamnet.

```bash
# anteckningsböckerna, från plattan: rmink cloud get "rmink/Bygg/Bastu/…" -o promo/out/bastu-real/rNN.rmdoc
R=promo/out/bastu-real
python promo/bygg-video/pages.py $R r01=$R/r01.rmdoc r05=$R/r05.rmdoc r06=$R/r06.rmdoc r10=$R/r10.rmdoc
python promo/bastu-ops-video/pages.py promo/out/bastu-ops $R/r00.rmdoc
# + promo/out/bastu-ops/ops-all.png, ops-1.png, ops-2.png, ops-3.png, ops-measure.png
#   (OPS-fönstret i 1470 x 825, fångat i 2x)
python promo/bastu-ops-video/render.py sv wide --stills 8,23,28,34.5,39.8,46.5,53   # granskningsark
python promo/bastu-ops-video/render.py sv wide    # → promo/out/rmink-bastu-ops-sv-16x9.mp4
python promo/bastu-ops-video/render.py sv tall    # → promo/out/rmink-bastu-ops-sv-4x5.mp4
python promo/bastu-ops-video/render.py sv phone   # → promo/out/rmink-bastu-ops-sv-9x16.mp4
python promo/bastu-ops-video/pages.py --brand promo/out/bastu-ops   # brand-ink.json: märket i pennstreck
```

## Varumärket

Videon bär Hegwaldrs identitet, som promo/kalender-video: nattblått, havsblått
och gult, Barlow Semi Condensed och Inter (filerna i `promo/brand/`, kopior från
hegwaldr-repot). Logotypen står stort på ett nattblått omslag de första två
sekunderna med "rmink – av Hegwaldr", sedan längs överkanten, och avslutar
slutkortet. Stugan, plattan och dess sidor och skärmbilderna från Open PDF Studio
lämnas som de är.

På plattan är märket det som rmink 2.30 ritar i pennstreck: "RMINK AV", skölden
och "HEGWALDR" som avslutar namnrutan på r06 och r10, och den lilla skölden i
hörnet på svarssidan. Anteckningsböckerna är från före 2.30, så strecken kommer
från rminks egna funktioner (`pages.py --brand`) och läggs över sidbilderna;
sidan visas ner till den raden. A3-arket och skärmbilderna av det bär inget
märke: de visas som de fångades.

Rösten läggs på efteråt från `voice.json` (se promo/voice_klon.py).
