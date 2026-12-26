# Beredskap Kungsholmen

A 60 s film of the map module (`rmink karta`, branch `karta`): the water is gone in a
stairwell of a made-up housing cooperative, a neighbour draws a square on Kungsholmsgatan,
writes `V1 !!!` beside it and gets the nearest places back.

- The pages on the tablet are real: `pages.py` runs the map module on a square at the same
  place and writes the map and the case into `promo/out/karta/`. What the film says of
  addresses, metres and minutes is what that answer says.
- The ink is drawn in the film. No case has been tried with a pen on a tablet yet.
- The people, the cooperative (Brf Lyktan) and the rooms are made up.
- The shelters are from MCF's register. Which licence applies is not settled
  (`docs/karta.md` on the branch): **do not publish the film before it is.**

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=~/rmink-karta/src .venv/bin/python promo/karta-video/pages.py
.venv/bin/python promo/karta-video/render.py sv phone      # 9:16
.venv/bin/python promo/karta-video/render.py sv tall       # 4:5
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/karta-video/voice.json tommy
```
