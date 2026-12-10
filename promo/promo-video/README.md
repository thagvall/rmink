# rmink promo video (new)

The main promo, 84 seconds, in the same form as the läxa video: Hegwaldr's dark
look, a chapter and a title beside the tablet, a step rail along the bottom and
Tommy's voice. Swedish only so far. It replaces `promo/timeline.html` (the old,
light video), which is left as it is.

```bash
# from the repo root, with the project venv (+ playwright)
python promo/make_face.py PORTRAIT.jpg                 # once: promo/out/face.jpg
python promo/make_shade.py                             # once: the portrait in every shading style
python promo/promo-video/pages.py                      # real ink → promo/out/promo/
python promo/promo-video/render.py sv wide --stills 3.5,10,16,21,27,33,38,47,51,54,62,69,72,78
python promo/promo-video/render.py sv phone            # → promo/out/rmink-promo-sv-9x16.mp4
python promo/promo-video/render.py sv tall             # → …-4x5.mp4
python promo/promo-video/render.py sv wide             # → …-16x9.mp4
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/promo-video/voice.json tommy
```

Render one format at a time. The last line reads `voice.json` in Tommy's cloned
voice, on this machine, and writes `…-tommy.mp4` beside each video.

## What is real

`pages.py` runs the converter itself (`rmink.api.render`, Paper Pro) and saves
its strokes to `promo/out/promo/data.json`. Everything on the tablet is that
output, stroke for stroke:

- the handwritten note (the photo comes from `promo/make_note.py`), 168 strokes,
  tagged by what they are so a row can be erased and the drawing moved and recoloured
- the portrait, 1 676 strokes, tagged face and shirt
- "Hej!" and "rmink" in handwriting, and Hegwaldr's lockup from its SVG
- the shading styles: the converter's own previews (`make_shade.py`)

The preview in the web app scene is the same strokes. Drawn for the video: the
tablet and its toolbar (as in the läxa video), the laptop, the web app (the real
one was in English when the video was made, so it is drawn in Swedish with the same parts), the Claude
window, the glasses and the selection frames. Converted ink is the user's own
content, so no page carries the Hegwaldr shield.

## Words and voice

Swedish wording follows the decisions of 2026-12-09: rita and ritning, never
"skiss". No line is a single word; the cloned voice cannot say a lone word. In
`voice.json` "reMarkable" is read as "remarkable", the spelling Tommy chose by ear.

## The brand

Hegwaldr's dark theme from `promo/brand/`: the lockup large for the first two
seconds, then in the corner; the end card is light and signed "rmink – av" with
the lockup.
