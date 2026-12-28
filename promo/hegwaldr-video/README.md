# Hegwaldr: the stonemason and the viking

A 94 second film, 1920×1080, 30 frames a second, in three.js. Both figures are the models of `promo/bild3d/hegwaldr`, given a skeleton here.

| File | What it does |
| --- | --- |
| `rig.py` | Figures from `output/bild3d/hegwaldr` to skinned meshes in `promo/out/hegwaldr` |
| `figure.js` | Skeleton, poses (hands and feet by target), materials and their ink |
| `world.js` | Ground, spruces, fire, sky, rune stone, axe, shield, post, chips |
| `font.py` | The baptismal font: block, form and relief figures, as points in `promo/out/hegwaldr/funt.bin` |
| `font.js` | The font on screen: `carve(shape, figures)` takes it from block to finished |
| `today.js` | Today: the drawing on a tablet, the spoken line, and the model that gets up from the page |
| `talk.js` | The word: the viking of today at the desk; he says two changes, the page follows, and he signs |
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
The font scene lies at 24 to 39 s (`FUNT`) and today at 39 to 51 s (`TODAY`). The viking's `KEYS`, `shots` and `HITS` still count
without them: add 27 s (`MORE`) for the time in the film. Nine seconds
of his training are left out (`SKIP`: 25.5 to 27 and 30.75 to 38.25 on his clock), so what comes after them lies that much earlier. At 47.25 on
that clock (`STOP`) comes the word, at 65.25 to 80.25 s (`TALK`), and what is after it lies another 15 s later (`LONG`). `SKIP` stands in both
`film.js` and `sound.py`, where a sound in a part left out is not heard. `voice.json` and `render.py --stills` use the film's time. The figures of the
font are modelled in `font.py`; no photograph is used. The name Hegwaldr stands on the font in Etelhem; the one in Stånga is attributed
to him, and the narrator says so.

Today shows Tommy's own drawing of the font, `promo/out/hegwaldr/skiss-dopfunt.png`. `today.js` cuts out the font (`EDGE`), so the notes
round it are not seen, and the pen follows `WAY`. The line that starts the model is as dry and near as the narrator's: with an
echo it sounded tinny. `TOLD` and `LOUD` in `today.js` hold the times and loudness of the take in use. Read the line again, and they must follow.

The word shows the viking without helmet: the figure `idag` of `rig.py`, with a writer's grip (`hold_pen`) in his right hand and the left one
open. `SAYS` in `talk.js` holds his two lines, with the times and loudness of the takes in use: the words in the box, the bars, his jaw
(`jawMove`) and the page follow them. The page is set again for every frame in `writePage`. He signs with the mark that is on his arm in
the next picture.

`rig.py` closes the hands round their shafts (`close_hand`): axe and shield grip 13 mm in radius, hammer 13.4, chisel 9.5. Change a
shaft in `world.js` and the radius there must follow. The viking's hands go on from the forearm (`wrist` in `figure.js`): the wrist
bends at most 30 degrees towards the edge and the shaft turns in the hand for the rest. A new pose needs an elbow (`pole`) that lets
the forearm come in roughly square to the shaft; otherwise the wrist breaks sideways.

"Dopfunt" has a long o, as in "dop". The voice reads it short, so it is spelled "doop-funt" for the voice in line 0 and "dop-funt" in line 4.
In line 9 it is "doop-funten", and "3D" is spelled "tre dé".
Line 0 is a whole take, chosen among 15 for a long o that glides down: the mended one had a flat pitch and sounded odd. In line 4 the o has been
drawn out by hand to 150 ms, and "högg" has been given a short ö and a long g. If those takes are lost or read again, listen to the words.

The runes are set in Noto Sans Runic (SIL Open Font License), kept with its licence in `promo/out/hegwaldr`.
