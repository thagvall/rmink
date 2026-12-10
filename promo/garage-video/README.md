# rmink bygg video: the garage and alternatives A-D

A silent, captioned video (60 s, Swedish). A garage is drawn by hand with the
question "how thick, which alternatives?". Claude draws it clean, page 2 shows
alternatives A-D, the answer "Alt B" goes on the SVAR line, and r02 has B drawn in.
16:9 and 4:5.

What is real: the pages are the owner's Garage r01 and r02, and the answers are
the owner's strokes from the tablet, replayed in the order written. The
alternatives' figures, pros and cons come from page 2.

What is staged: r00 was not handwritten, so the sketch is redrawn with the same
content. The chat, the plot and the coloured layer stacks are illustrations (the
stacks are to scale, the page itself has grey hatching). The device is the
reMarkable 2 from `promo/laxa-video/`; its toolbar icons are drawn from a description.

The page images come from `promo/bygg-video/` (see its README) into
`promo/out/bygg/`.

```bash
# from the repo root, with the project venv
python promo/garage-video/render.py sv wide --stills 9,27,38,44,51   # review sheet
python promo/garage-video/render.py sv wide    # promo/out/rmink-garage-sv-16x9.mp4
python promo/garage-video/render.py sv tall    # promo/out/rmink-garage-sv-4x5.mp4
```

## The brand

The video wears Hegwaldr's identity, as `promo/kalender-video/` does: night blue,
sea blue and a little yellow, Barlow Semi Condensed for headings and Inter for
text, from `promo/brand/` (copies from the hegwaldr repository). The logo stands
large over the plot in the opening seconds, signed "rmink – av Hegwaldr", then
along the top, and on the light end card. The plot is drawn in the same blues.

On the tablet the logo is where rmink 2.30 draws it. The pages are from before
2.30, so the marks are laid over them in ink: the small shield in the bottom left
corner of the alternatives page (seen when alternative D is scrolled to, which
scrolls a little further than before to reach it; it stands at the page's own left
edge, since this page was laid out before pages moved clear of the toolbar), and
"RMINK AV", the shield and HEGWALDR closing the title block of r02. On r01 the
sign falls below the screen and is not shown.
