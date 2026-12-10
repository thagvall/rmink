# Sketch to drawing pitch video

A captioned video (about 2 min 40 s) that pitches the sketch-to-drawing
idea: the problem, the loop, then one chapter per scenario (clean drawing,
review round, variants, detail view, paper sketch, export) and what is built.
In Swedish, in 16:9 (1920×1080) and 4:5 (1080×1350).

`video.html` is a timeline driven by `window.seek(t)`; `render.py` screenshots
it frame by frame with Playwright and Chrome and encodes with ffmpeg, like the
promo video in `promo/`. All strokes come from the demo data, so build that
first (see `promo/sketch-demo/README.md`).

```bash
# from the repo root, with the project venv (+ playwright)
python promo/sketch-video/render.py sv wide --stills 4,22,40,58,90,122   # review sheet
python promo/sketch-video/render.py sv wide    # → promo/out/rmink-sketch-sv-16x9.mp4
python promo/sketch-video/render.py sv tall    # → promo/out/rmink-sketch-sv-4x5.mp4
```

The texts are in the `TX` table at the top of `video.html`.
The handwriting font is `promo/out/assets/Caveat.ttf`, as for the promo video.

## The look

The video is in the same style as `promo/laxa-video`: Hegwaldr's dark stage
(night blue, yellow for the chapter and the step in the rail; Barlow Semi
Condensed and Inter), the logo large in the opening seconds, in the top left
corner throughout and on the light end card, signed "rmink – av Hegwaldr". The
brand files are shared in `promo/brand/`.

The tablet is the drawn reMarkable of the läxa video: light grey frame, the spine
down the left and the toolbar down the left of the screen, with the notebook's
name under it. What the screen shows is rmink's own strokes from the demo data
(`promo/sketch-demo`, made with `rmink.drawing`): the hand drawing, the digital
drawings with their title blocks and "RMINK AV HEGWALDR", the revisions. What
the pen writes (the first drawing, the marks, the crosses and ticks) is written
stroke by stroke under a pen hand, and the tablet comes close while it is marked.
The yellow frames with numbers point out the groups rmink finds and are not on
the e-paper. The pen colours are the tablet's own (Paper Pro).

## On the hosted site

`make_site.py` publishes the demo and the videos as a separate entry on
rmink.vercel.app, without touching the app's start page:

```bash
python promo/sketch-video/make_site.py         # pages, the videos with the voice, and the poster (a frame
                                               # of the video) in deploy/vercel/public
python promo/sketch-video/make_site.py --shots # share images (1200 × 627) from the built pages
```

| URL | Page |
|---|---|
| `/sketch` (also `/sketch/sv`, `/skiss`) | interactive demo with "Se videon" |
| `/sketch?demo` | the same with the 4:5 video open |
| `/sketch/video` (also `/sketch/video/sv`) | share link for LinkedIn: preview tags, then the page with the video open |

The site is in Swedish only. The routes are rewrites in `deploy/vercel/vercel.json`; the
older Swedish addresses serve the same pages, and the removed English files redirect. LinkedIn caches link
previews; the share image names carry a content hash, and the Post Inspector
(linkedin.com/post-inspector) refreshes a cached card.

## The voice

`voice.json` holds what is said and when.

```bash
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/sketch-video/voice.json tommy   # → …-tommy.mp4
```
