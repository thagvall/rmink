# rmink bygg-video: bastun i 3D

En textad film (181 s, 16:9, svenska) om varven före 3D-modellen: handritning, r01 med tre frågor,
svaren med pennan, r02 med en ny fråga (ytterväggen, A–D), valet med pennan, r03 med väggens skikt,
först därefter 3D, och till sist modellens delar och väggens sju skikt. Rösten är `tommy2`.

Det här är riktigt: handritningen är ägarens egna streck ur Bastu r00, uppspelade i sidans ordning
uppifrån (inte i den ordning de skrevs). r01, frågesidorna, sidan med alternativen, r02 och r03 är gjorda av rmink.
Modellens mått är de som `rmink 3d` gav ur r03: väggar, öppningar, lavar och aggregat.

Delarna, deras namn och materialen är de som `rmink 3d` skrev.

Det här är arrangerat: trädet, muspekaren och rutan med egenskaper är filmens egna, inte en skärmbild av 3D Builds, och grupperna
(stomme, öppningar, inredning) finns bara i filmen. Skikten och deras mått är vägg B i rmink, men avstånden mellan dem, och att bara en vägg tas isär, är filmens. Svaren (120 cm, 80 cm, invändigt och B) är exempel, skrivna med filmens handstil. tolkningen av r00 gjordes av Claude i en chatt, inte av `rmink round`. Glasdörrens
karm, ljuset, färgerna och de genomskinliga väggarna är filmens. "Jämför: 800 mm" är en jämförelse, inget krav.
`rmink 3d` är inte släppt än; slutkortet säger att 3D är på väg.

```bash
# från repots rot, med projektets venv
python promo/bastu-3d-video/pages.py HANDRITNING.rmdoc tolkning.json   # r00, r01 → promo/out/bastu-3d/
python promo/bastu-3d-video/svar.py tolkning.json                      # r02 med svaren, r03 med vägg B
cp promo/out/assets/three/node_modules/three/build/three.{module,core}.js promo/out/assets/
python promo/bastu-3d-video/render.py --stills 7,37,53,65,78,87,100,111,125,143,158,170
python promo/bastu-3d-video/render.py        # promo/out/rmink-bastu-3d-sv-16x9.mp4
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/bastu-3d-video/voice.json tommy2
```

`HANDRITNING.rmdoc` och `tolkning.json` är det som `rmink 3d` läste och skrev. Allt på bilden är en
funktion av `t`; tiderna i `voice.json` följer `T` och `BEATS` i `video.html`.
