# rmink bygg-video: bastun i 3D

En textad film (134 s, 16:9, svenska) om varven före 3D-modellen: handritning, r01 med tre frågor,
svaren med pennan, r02 utan frågor, och först därefter 3D, och till sist modellens delar. Rösten är `tommy2`.

Det här är riktigt: handritningen är ägarens egna streck ur Bastu r00, uppspelade i sidans ordning
uppifrån (inte i den ordning de skrevs). r01, sidan med de tre frågorna och r02 är gjorda av rmink.
Modellens mått är de som `rmink 3d` gav ur r02: väggar, öppningar, lavar och aggregat.

Delarna, deras namn och materialen är de som `rmink 3d` skrev.

Det här är arrangerat: trädet, muspekaren och rutan med egenskaper är filmens egna, inte en skärmbild av 3D Builds, och grupperna
(stomme, öppningar, inredning) finns bara i filmen. Väggens tre skikt är frågetecken: modellen har en enda volym per vägg. svaren (120 cm, 80 cm, invändigt) är exempel, skrivna med filmens handstil. tolkningen av r00 gjordes av Claude i en chatt, inte av `rmink round`. Glasdörrens
karm, ljuset, färgerna och de genomskinliga väggarna är filmens. "Jämför: 800 mm" är en jämförelse, inget krav.
`rmink 3d` är inte släppt än; slutkortet säger att 3D är på väg.

```bash
# från repots rot, med projektets venv
python promo/bastu-3d-video/pages.py HANDRITNING.rmdoc tolkning.json   # r00, r01 → promo/out/bastu-3d/
python promo/bastu-3d-video/svar.py tolkning.json                      # r02 med svaren
cp promo/out/assets/three/node_modules/three/build/three.{module,core}.js promo/out/assets/
python promo/bastu-3d-video/render.py --stills 7,37,53,65,78,90,108,116,126
python promo/bastu-3d-video/render.py        # promo/out/rmink-bastu-3d-sv-16x9.mp4
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/bastu-3d-video/voice.json tommy2
```

`HANDRITNING.rmdoc` och `tolkning.json` är det som `rmink 3d` läste och skrev. Allt på bilden är en
funktion av `t`; tiderna i `voice.json` följer `T` och `BEATS` i `video.html`.
