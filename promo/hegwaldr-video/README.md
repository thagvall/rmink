# Hegwaldr: the stonemason and the viking

A 75 second film, 1920×1080, 30 frames a second, in three.js. Both figures are the models of `promo/bild3d/hegwaldr`, given a skeleton here.

| File | What it does |
| --- | --- |
| `rig.py` | Figures from `output/bild3d/hegwaldr` to skinned meshes in `promo/out/hegwaldr` |
| `figure.js` | Skeleton, poses (hands and feet by target), materials and their ink |
| `world.js` | Ground, spruces, fire, sky, rune stone, axe, shield, post, chips |
| `font.py` | The baptismal font: block, form and relief figures, as points in `promo/out/hegwaldr/funt.bin` |
| `font.js` | The font on screen: `carve(shape, figures)` takes it from block to finished |
| `lens.js` | Light, ink lines and paper; movement blur, depth of field, rays, grade |
| `film.js` | Choreography, cameras, words. Every frame is a function of `t` |
| `voice.json` | What the narrator says, and when |
| `sound.py` | Music and effects, computed, and the mix with the voice |

```sh
.venv/bin/python promo/hegwaldr-video/rig.py
.venv/bin/python promo/hegwaldr-video/font.py
.venv/bin/python promo/hegwaldr-video/render.py --stills 8,20,36
.venv/bin/python promo/hegwaldr-video/render.py
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/hegwaldr-video/voice.json tommy --wav
.venv/bin/python promo/hegwaldr-video/sound.py      # promo/out/hegwaldr-film-sv-16x9-tommy.mp4
```

The blows fall on the beat (0.75 s): `BLOWS` and `HITS` in `film.js`, the same times in `sound.py`. Change one, change the other.
The font scene lies at 24 to 39 s (`FUNT`, `MORE`). The viking's `KEYS`, `shots` and `HITS` still count without it: add 15 s for the
time in the film. `voice.json` and `render.py --stills` use the film's time. The scene opens with Tommy's own drawing of the font in
Stånga church, `promo/out/hegwaldr/skiss-dopfunt.png`. The figures are modelled in `font.py`; no photograph is used. The name Hegwaldr
stands on the font in Etelhem; the one in Stånga is attributed to him, and the narrator says so.

`rig.py` closes the hands round their shafts (`close_hand`): axe and shield grip 13 mm in radius, hammer 13.4, chisel 9.5. Change a
shaft in `world.js` and the radius there must follow. The viking's hands go on from the forearm (`wrist` in `figure.js`): the wrist
bends at most 30 degrees towards the edge and the shaft turns in the hand for the rest. A new pose needs an elbow (`pole`) that lets
the forearm come in roughly square to the shaft; otherwise the wrist breaks sideways.

"Dopfunt" has a long o, as in "dop". The voice reads it short, so it is spelled "dop-funt" for the voice and the o of the two takes (lines
0 and 4) has been drawn out by hand to 150 ms ("dop" in line 0 is borrowed from line 4). "Högg" in line 4 has been given a short ö and a long g the same way. If those takes are lost or read again, listen to the word.

The runes are set in Noto Sans Runic (SIL Open Font License), kept with its licence in `promo/out/hegwaldr`.
