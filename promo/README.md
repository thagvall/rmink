# rmink promo video

A 98-second, 1080×1350 (4:5) video in Swedish (the first promo; `promo/promo-video`
is the one on the site now). It is rendered
frame by frame from `timeline.html` with Playwright and Chrome, then encoded
with ffmpeg.

```bash
# from the repo root, with the project venv (+ playwright, segno)
python promo/make_note.py sv promo/out/note-sv.jpg   # demo note "photo"
python promo/make_face.py ~/Downloads/Tommy_porträtt_Linkedln_220531.jpg  # face scene
python promo/make_shade.py                           # the portrait in every shading style
python promo/build_data.py                           # convert with rmink → strokes.json
rmink web --port 8771 &                              # current UI for the app scene
python promo/capture_desktop.py sv
python promo/render.py sv --stills 3,15,24,28,36,50,64,80        # quick review sheet
python promo/render.py sv                            # → promo/out/rmink-promo-sv.mp4
python promo/render.py sv --cover 3.2
python promo/make_share.py    # → deploy/vercel/public: the /video page, with the video and poster
                              #   of promo/promo-video (rmink-promo-sv-4x5-tommy.mp4)
```

`make_note.py` and `build_data.py` need the Caveat font in
`promo/out/assets/Caveat.ttf` (OFL, from github.com/google/fonts). Text lives
in `i18n.json`. The QR codes in the end card are generated with `segno`.
Facebook copy is in `post-texts.md`.

## The brand

The video wears Hegwaldr's light theme (`promo/brand/`, copies from the hegwaldr
repository): Barlow Semi Condensed for headings, Inter for text, sea blue and a
little yellow, night blue for the dark scene. The lockup lies along the top and the
end card is signed "rmink – av" (`by` in `i18n.json`) with it. The app, the tablet
and the chat window are shown as they are; converted ink is the user's own content
and carries no logo.

## The public site

`promo/site/build.py` generates the home page, `/skola` and `/bygg` into
`deploy/vercel/public/`; add `--images` to rescale the pictures from `out/`.
`promo/site/og.py <address>` takes their share images from a running copy of
the site. A new audience is a post in `audience` in `build.py` plus a page.
