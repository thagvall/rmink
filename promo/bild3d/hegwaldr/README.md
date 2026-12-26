# Hegwaldr in 3D

Tommy's two drawings, the man with the helmet (`hjalm`) and the man with the hammer (`kilt`), as models to turn in one page.

    sh promo/bild3d/hegwaldr/allt.sh                                   # everything, about 10 s
    .venv/bin/python promo/bild3d/hegwaldr/titta.py OUT.png [kilt]     # pictures beside the drawing

- `black.py kilt|hjalm OUT.rmdoc` draws eight (six) angles as ink on the layers Färg, Skugga, Konturer and Text; look at `black-<figure>.png` before sending.
- `kropp.py` poses a MakeHuman body (MPFB in `output/verktyg/mpfb`).
- `bygg.py` makes the clothes, helmet, beard and shoes in the drawing's own pixels; guesses are marked `GUESS`.
- `logga.py` makes the tattoo from `promo/brand/hegwaldr-mark-color.svg` (Tommy chose the black H with the face, without the shield, over the drawn rune).
- `glb.py` writes `hegwaldr-hjalm` and `hegwaldr-kilt` (`.blend` and `.glb`); `sida.py` puts `sida.html`, three.js and both models in one file.

The output is `output/bild3d/hegwaldr/` (not in git). The page finds the pen lines from depth, direction and part,
and the pencil dots follow the light, so the ink is drawn anew from every angle.
