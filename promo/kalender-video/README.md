# rmink: kalendern

A captioned 81 s animation in Swedish for the phone (9:16): the planner on the
tablet, a booking and a task written with the pen, the reading from the phone's
`/kalender` page, the next revision with the ink as bookings beside Google
Calendar's, crosses for done and confirmed, and the new bookings given to Google
Calendar through Claude.

The pages on the tablet are rmink's own. `pages.py` builds three revisions of one
planner with `rmink.planner` (r01 empty, r02 with what was written and Google's
events, r03 ticked off) and renders the year, month, week and day into
`promo/out/kalender/`. `video.html` is an SVG timeline with `seek(t)` that lays
the pen, the ink and the notes over them. The phone page copies
`web/static/calendar.html`; the Google Calendar view is a plain day view, not a
copy of the app. The people, bookings and events are made up.

```bash
python promo/kalender-video/pages.py                               # the planner pages
python promo/kalender-video/render.py sv phone --stills 3,16,38,50 # review sheet
python promo/kalender-video/render.py sv phone                     # → promo/out/rmink-kalender-sv-9x16.mp4
```

It follows docs/planner.md: the phone page reads through the reMarkable Cloud and
takes in calendars one way; new bookings reach Google Calendar through Claude with
the Google Calendar connector, and changes made on the tablet are not written back.

## The brand

The video wears Hegwaldr's identity: its colours and type (night blue, sea blue,
yellow; Barlow Semi Condensed and Inter), the logo large at the start, along the
top and on the end card, signed "rmink – av Hegwaldr". The files in `promo/brand/` are
copies from the hegwaldr repository (`brand/logos`, `brand/fonts`, fonts under the
SIL Open Font License). On the tablet the small shield is the one rmink prints in
the corner of every page, pointed out once.

## The voice

`voice.json` holds what is said and when.

```bash
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/kalender-video/voice.json tommy   # → …-tommy.mp4
```

`voice_klon.py` reads the lines in a cloned voice on this computer; see its
docstring. The recording of the voice stays in `promo/out/`, outside the repository.
