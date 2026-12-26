# The 3D film: one pen, nine worlds (5:48, 16:9)

A selling tour of everything rmink does, in three.js: a tablet and a pen on a dark table,
and what is written on the page rises out of it. Swedish voice.

| Time | World | What happens |
| --- | --- | --- |
| 0:00 | Card | White card with the message, the links and the logo |
| 0:03 | Opening | "Känslan av papper" by hand; the ring round it leaves the page |
| 0:09 | Overview | The home page's stones, "Samma penna, olika jobb"; each then stands in the corner for the first 5 s of its example |
| 0:14 | Bild till bläck | The portrait `promo/out/face.jpg` (promo/make_face.py, kept out of git) as JPG or HEIC; a PDF, a PNG and an SVG land beside it as other input; then the photo in rmink's six styles; the contour is chosen, the shirt erased, the head made smaller, glasses drawn |
| 0:36 | Konst | Eight areas, each stepping between ready-made angles with contours and shadows; the head's 25 views, one opened and given a cap in black pen; faces and expressions (pages of the branch konst) |
| 1:02 | Skola | The curriculum as nine steps, year 4 with its subjects; the contents of a year 4 workbook; geography: a riddle with a map, Sweden to fill in, 25 landskap in 3D and the hidden answers; then Alva's homework (the film Läxan), the change of 24 kr counted in coins |
| 2:01 | Bygg | By hand, digital, the carpenter's remark and the turned door in 2D; then the building |
| 2:40 | Garage | "Hur tjock?" by hand; alternatives A-D as stacks of layers; B is chosen in real ink and drawn in |
| 2:57 | Open PDF Studio | The sheet flies into the real program; the PDF's own layers come apart; the ink layer off and on |
| 3:08 | Kalender | Bookings fly to the phone, Google Kalender's meetings come back |
| 3:24 | Beredskap | What runs out first; the article catalogue (65 articles), have and want; stock-taking with a cross; needs, most urgent first; who can help (the made-up Björkbacken) |
| 3:53 | Karta | Kungsholmen rises, the water runs out, the way to the nearest food shop |
| 4:13 | Konsult | The method catalogue: five tools and what they give; then Crosses become numbers, now and goal rise, the gap in figures |
| 4:42 | What Sigurd is | The whole model as a cloud (582 nodes, 1133 relations) gathers into seven nodes; the same model as network, hierarchy and catalogue; three rounds of change; then down into the tablet. Nodes, relations and statuses are the made-up Kommun-demo's, but for the new platform and the retirement; the look is the film's own, not Sigurd's screen |
| 5:03 | Sigurd | The binder's six tabs, then three layers on one page (the tablet's own layers, handwriting drawn here); then The model in layers |
| 5:26 | Finale | All pages into the tablet |
| 5:33 | The question | "rmink för ???": seven ideas drawn one by one, and the viewer's own; then the white card (5:48 in all) |

Before each area a blue sheet sweeps in with the area's stone and "rmink för …", said by the voice
(the `in-…` rows of `timeline.json`); the stone then stays in the corner until the next area.

`timeline.json` holds the order of the scenes and the speed of each scene's clock. Change it
and picture and sound follow; the times in `voice.json` are the film's own and are set by hand.

## What is real and what is illustration

The pages on the tablet are made by rmink. The houses, the ways, the sauna's walls and doors,
the bars and the model's boxes stand where those pages have them; house heights are from
OpenStreetMap where it has them (18 m otherwise), raised 2.3 times to be seen. The 3D shapes themselves are illustration (rmink makes pages, not 3D models),
and the ink that the pen writes is drawn for the film. "Finns nu" and "På väg" on screen say
what is released. Shelters are left out on purpose (see `karta.toml`), and the map shows its
OpenStreetMap credit.

## Make it

```sh
npm install three@0.188.0 --prefix promo/out/assets/three
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=~/rmink-karta/src .venv/bin/python promo/3d-video/pages.py
.venv/bin/python promo/3d-video/stenar.py                        # the stones, from the built site
.venv/bin/python promo/3d-video/render.py --stills 25,75,130     # look first
.venv/bin/python promo/3d-video/render.py                        # the picture; --parts 7,8 redoes 70-90 s
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/3d-video/voice.json tommy --wav   # after the render: it takes its length from the film
.venv/bin/python promo/3d-video/sound.py                         # music, effects and voice together
```

`film.js` has the scenes, the camera's path (`CAM`) and the words (`BEATS`); `stage.js` the
light, the tablet, the pen and the lens. Every frame is a pure function of `t`. The times of
the effects in `sound.py` follow the events in `film.js`: move one, move the other.

## The Sigurd part on its own

`sigurd/` holds a timeline and a voice of its own: the same card and opening, the Sigurd scenes, the
same last card (1:01), without the row of areas. Same steps with `FILM=sigurd` before `render.py` and
`sound.py`, and `promo/3d-video/sigurd/voice.json` for the voice.
