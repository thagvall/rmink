# rmink skola video

A silent, captioned video (about 71 s) on rmink skola: the subjects (maths,
Swedish, English, years 1–9), an everyday maths word problem with the working
written by hand, creating a test on `/rounds`, the pupil writing by hand,
handing it in with *Kör nästa varv*, the marked revision, the results page, a
wrong answer with its comment, and the hidden Facit layer. The first examples
are all right; the mistake comes later in its own chapter. Swedish and English, each in 16:9 (1920×1080) and
4:5 (1080×1350).

`video.html` is a timeline driven by `window.seek(t)`; `render.py` screenshots
it frame by frame with Playwright and Chrome and encodes with ffmpeg, like the
other promo videos.

Everything on the tablet is rmink's own output. `pages.py` builds the workbooks
with `rmink.workbook`: a spelling test with the three kinds of question (one
choice, all that apply, written answers) as r01 and as the marked r02, the same
test with one wrong answer, a geography workbook with rmink's own maps of Sweden
beside a choice and above a written answer, and a page each of maths and English.
It renders their pages in grey into `promo/out/skola/`, with the hidden "Facit"
layer drawn on where a page has one, and writes `pages.json`.
The video lays the pupil's handwriting and crosses over those pages in the real
boxes (read from `pages.json`), and yellow frames that point
things out. A workbook has no pictures and no subject colours, so the video has
none. The phone copies `web/static/rounds.html`: its texts, layout and colours.
Still drawn: the tablet's frame and toolbar, its layer menu, the pen and the
phone's frame. The pages are Swedish, as the product is; the English cut has not
been rendered again.

```bash
# from the repo root, with the project venv (+ playwright)
python promo/school-video/pages.py             # the workbook pages → promo/out/skola/
python promo/school-video/render.py sv wide --stills 3,10,19,27,35,42,48,55,60   # review sheet
python promo/school-video/render.py sv wide    # → promo/out/rmink-skola-sv-16x9.mp4
python promo/school-video/render.py sv tall    # → promo/out/rmink-skola-sv-4x5.mp4
```

Open `video.html?t=27` through a local server (`python -m http.server -d promo`)
to look at one moment in a browser.

## The brand

The video wears Hegwaldr's identity, like `promo/kalender-video`: a night blue
stage, captions in Barlow Semi Condensed (upper case) and Inter, yellow for the
chapter and the step in the rail, and the logo large in the first two seconds,
then top left, and on the light end card under "rmink – av" ("rmink – by"). The
fonts and colour logos are in `promo/brand/` (copies from the hegwaldr repository).

The pages and the app are rmink's own and are left as they are; the mark on the
pages is the one rmink prints itself. `mark.svg` and `lockup.svg` here are no
longer used by the video.
