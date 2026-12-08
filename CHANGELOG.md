# Changelog

## 2.30.0 — 2026-12-08

- rmink is a product of Hegwaldr, and its pages say so with the single-colour logo. A workbook's cover and a drawing's title block (the PDF sheet and the page in pen strokes) carry one line: "rmink av" and then the logo. Every page after the first has the small shield in its bottom left corner: workbooks, the planner, status lists, and the remarks and alternatives pages after a drawing. The documentation PDF and the site's footer carry it too. `rmink.brand`.
- Forms (rmink konsult) carry no logo: they are a consultancy's material. Converted images, sheet packs and what is pulled back from the tablet carry none either, as the user's own content.
- Everything rmink writes on a tablet page starts 42 pt from the left edge, clear of the tablet's toolbar when it is shown on the left. New workbooks get layout 3, which is layout 2 moved in from the edges; a saved workbook keeps its layout until `rmink workbook relayout` (the button on /rounds is now "Ny layout"). A status list starts 42 pt in. A drawing in pen strokes that lies under the toolbar is fitted again at its next revision, and its title block, remarks and alternatives start clear of it.
- A workbook's link back to the contents is at the foot of the page, on the left beside the shield, where the toolbar does not cover it when it lies along the top.

## 2.29.1 — 2026-12-07

- A booking made in a calendar from the tablet is no longer removed when that calendar's feed is behind and does not show it yet: it stays until the calendar has shown it once. The count is reported (`unseen`).

## 2.29.0 — 2026-12-06

- The planner from a phone: the web app's `/kalender` page (owner-only, with the rounds) reads the newest revision through the reMarkable Cloud, shows the handwriting as Claude read it to correct, takes in the calendars and sends the next revision. Calendars are read from their secret iCal addresses in `RMINK_CALENDAR_ICAL` on the server (`source=address`); repeating events are worked out for the planner's days. `rmink.planner.ics`, `rmink.planner.hand`, `rmink.web.calendar`.
- A planner takes in another calendar's events, one way: `rmink planner read --events FILE` (and `events` in `save_planner`) books new ones, changes those taken before where they are, and removes those no longer there in the days the file covers. Google Calendar's own event JSON is taken as it is; an accepted event is confirmed, one not answered is tentative. What was written on the tablet is never touched. `rmink.planner.sync`.
- And gives its own new bookings to a calendar: each reading writes `till_kalender.json` with the bookings written on the tablet that no calendar has; once they are made there, `rmink planner read --linked FILE` (and `linked` in `save_planner`) notes the ids they got, so the next fetch knows them. Changes and lines through are not sent.
- A start written alone on an hour row stands when there is a line in the lane too: the line gives the end. A row whose writing goes on from the row above is given the text "-".

## 2.28.0 — 2026-12-06

- A planner to write in (rmink kalender): `rmink planner new --from 2026-12 --to 2027-02` makes a page per year, month, week and day, linked to each other along the top (back, forward, up) and down the right edge (tabs for the neighbours, the months, the years and the day of the revision). A day has a row with no time, a tall row for what is before 07.00, the hours 07.00 to 19.00, a tall row for 20 to 24, and six tasks with a box each; a week shows its days' bookings and has a line per day for a new one. Swedish weeks and public holidays.
- `rmink planner read` reads a planner back and writes its next revision. Read without a model: a cross in a task's box, a line down the lane beside the hours (a booking's length, to the half hour) and a straight line through printed text (remove it). Handwriting comes out as one image per page with the places written in listed by id; with the texts the bookings and tasks are printed. Ink that was not read stays on its page. Earlier revisions go to `Tidigare` where the transport can move them. `kalender.json` holds every booking and task. MCP tools `create_planner`, `read_planner` and `save_planner`. See docs/planner.md.
- A day's bookings are frames as tall as they are long, and those at the same time stand side by side; the right half of every hour stays free to write on. A booking is confirmed, tentative (a dashed frame; written with "?" first) or declined (pale and struck). A cross in the box of a frame confirms it; a line through a booking declines it, and through a declined one removes it. `kalender.json` gives each booking's status.
- A round reads typed text as instructions: what is typed or dictated (reMarkable's phone app) in the drawing's notebook, and in notes beside it. A round can run on such text alone, with no marks on the page; a note that was read moves to `Tidigare` as "<name> (läst rNN)". `rmink round --note "..."` gives an instruction with the command. `rmink.ingest.rm.typed_text` reads the typed text of a notebook.
- Forms (rmink konsult): pages to answer with the pen where the place of a mark is the answer. A cross on a scale is where things stand today and a ring where they should be; a line from a thing's dot places it in a value-against-effort matrix; a line on the time line runs from start to end. Scales are linear, logarithmic (money) or stepped (months, people). All of it is read without a model; handwriting is cut out as images for someone to read. Unclear ink changes nothing and is reported.
- `rmink form catalog` writes Metodkatalogen: eighteen ways to ask, each with a filled-in example and a copy to try. `rmink form selftest` draws known values as ink and reads them back.
- `rmink form new CLIENT [AREA] --ai-doctor FOLDER` makes a client's interview form from an ai-doctor folder: the branch's reference values as scales with the low, median and top marks printed, and the area's data contract as questions. `rmink form read` writes the values and the next revision with the answers drawn in (radar, matrix, time line); `rmink form save` writes `svar_<omrade>.md` and `platta_<datum>.md` into the client's folder. Nothing from ai-doctor is copied into rmink.
- A form with a client is never sent or fetched through the reMarkable Cloud, whatever transport is the default: only `usb` or a folder.
- `rmink form reference --ai-doctor FOLDER` writes Branscher och nyckeltal: every branch's reference values on scales with the numbers and sources, to look things up in. `--part metod` writes Addcents metod: the method files as outlines, each heading with how the passage under it opens. `--part kunder` writes Kunder: the client folders with branch, class, solution areas and what there is on each, counted and never quoted. A form with ai-doctor's material, like one with a client, never goes through the reMarkable Cloud.
- MCP tools `create_form`, `read_form` and `save_form_answers`. See docs/forms.md.
- A new initiative takes the next free letter (A to L) and can be named where it is graded: on the dotted line beside its letter on the points and time line pages, or on the initiative card. The next revision shows the name on every page, the card included. The pages grow with the initiatives: four rows on an empty form, then those in use and two free letters after them.
- Points are shared out afresh, not added to: once there are points the page shows them as they stand and, under them, the same rows empty. Crosses there replace the whole split, and a row left empty gets none; nothing crossed keeps the points.
- The examples in Metodkatalogen are to look at: nothing drawn on them is read.
- A heat map in the catalogue (Värmekarta): one cross per cell, area by side of the work (arbetssätt, data, systemstöd, kompetens), 1 to 3. The next revision shades each cell by its cross and names the hottest row. Any grid can be one (`Block.heat`).
- Måste, bör, kan, inte nu in the catalogue: one cross per initiative, and the next revision lists the initiatives under the box each got (`Block.sorted`).
- Mognadstrappa in the catalogue: the five levels drawn as stairs, a cross anywhere on the step for today and a ring on the step to reach (a new block kind, `stairs`).
- Beläggning per kvartal in the catalogue: full-time people per initiative for the four coming quarters, added up per quarter in the next revision (`Block.sums`).
- Form pages keep clear of the tablet's toolbar on the left, and of its button when the toolbar is hidden: the left margin is 42 pt. A grid with no room for its row names beside the boxes puts each name on a line of its own.
- Tried on an rm2 over USB with Metodkatalogen: step scales, cross and ring on a scale and on the radar (also a cross inside its ring), points, lines to the matrix and the time line read as drawn. Rings need not close. Not yet tried: names beside the letter, a whole client round, and a mark at the radar's lowest level.

## 2.27.0 — 2026-11-16

- `usb` is a built-in transport: `rmink --via usb …` or `rmink transport use usb` sends and fetches over the tablet's USB web interface (10.11.99.1), with no reMarkable Cloud subscription. The interface cannot make, move or remove anything, so the rmink folders are made on the tablet by hand, rmink names the one that is missing, and a notebook a round has read stays beside the new revision instead of moving to `Tidigare`. Measured on an rm2: uploads land in the folder listed last and are named from inside the archive.
- `rmink transport check` tries the transport in use: for `usb`, whether the tablet answers and hands out notebooks as `.rmdoc` (system software 3.9 and later).

## 2.26.1 — 2026-11-16

- Fix: on Windows the map of Sweden was read in the system's encoding, so landskap and lakes with å, ä or ö in their names were not found. 2.26.0 has the fault; on macOS and Linux it works.

## 2.26.0 — 2026-11-16

- rmink works without reMarkable Cloud. A transport is where notebooks are left and fetched: the cloud as before, or a folder on the computer (`rmink transport use folder:PATH`, or `--via folder:PATH` for one command). Drawing rounds, workbooks and sheets file their revisions there with the same `rmink/...` paths. Carrying the files between the folder and the tablet is up to the user.
- Plugins: a Python package can bring a transport, a content pack, a file format in or out, a command or MCP tools, declared as entry points. `rmink plugins` lists them, a plugin that fails to load is skipped, and `RMINK_NO_PLUGINS=1` turns them off. `docs/plugins.md` describes the interfaces and `examples/rmink-plugin-exempel` has one of each.
- Content packs need no code: a folder with `pack.toml`, `knowledge/*.toml` and `workbook/*.toml`, installed as a package or put in `~/.config/rmink/packs/`. An entry with the id of a built-in one replaces it. A symbol with `paths` is drawn like a built-in symbol. `rmink plugins check` checks a pack; a faulty entry is left out with a warning.
- Your own files in `~/.config/rmink/knowledge/` are read on top of the built-in knowledge, as docs/knowledge.md promised.
- `rmink export DRAWING --format pdf|svg|…` and the MCP tool `export_drawing` write a clean drawing in another format; plugins add formats.
- Workbooks can have maps of Sweden: a question or section takes a `figure` (a cut-out, highlighted landskap, printed names, cities, lakes), and `map_summary` ends the book with a page to fill in the whole country. Borders and the 25 names are ink on the hidden Facit layer. The map is vector graphics in the PDF and can be written on; a round reads only the answer boxes. Not yet tried through a full round on a tablet.
- The MCP tool `files_list` lists the transport in use. `rmink cloud …` and the hosted web app are unchanged and use the cloud.

## 2.25.0 — 2026-11-08

- Sheets lie on the tablet as they do on paper. A landscape drawing becomes a landscape notebook, which the tablet shows turned with its menus, so the overview of an A3 is a third larger and it takes four tiles instead of six. A notebook lies as most of its sheets do; `--orientation` decides otherwise.
- Tiles cover what is drawn, not the blank margins round it, and may show the sheet up to a tenth smaller than printed when that saves pages.
- The title block or legend in the bottom right corner is pasted beside every tile, at a size to read it. When it would be too small there, it gets a page of its own with a button to it from every tile. Ink on the pasted legend stays off the sheet. The legend is found by its frame or its text and can be wrong; the overview marks it, and `--legend` gives it or turns it off.
- A sheet from `rmink sheet drawing` has a legend left of its title block: each symbol and line kind it uses, drawn as on the sheet, with what it means; a long one ends with how many more there are. It is this legend that goes beside the tiles.
- The buttons on the tablet pages lost their Ö on sheets from `rmink sheet drawing`, and on any sheet with a font of the same name, and showed "versikt"; they now keep it.
- Measured on rm2: on a landscape page the tablet keeps x from the middle of the page as shown, half a screen height in; ink is read accordingly.
- The MCP tool `send_sheet` takes `orientation` and `legend` and says how each sheet was laid out; `pull_sheet` counts strokes left on the legend.

## 2.24.0 — 2026-11-07

- Every symbol in the knowledge base says what it is elsewhere: its IFC4 class and PredefinedType, such as `IfcOutlet` / `POWEROUTLET` for a socket, and the same symbol in Open PDF Studio's symbol library where its meaning is the same. Nine of the 33 have one there; notations such as section and level have no IFC class.
- `rmink sheet measure` uses it: a cross on a symbol carries the symbol's library id in the PDF, which Open PDF Studio 2026.45.0 reads, and the CSV list has an IFC column.
- `symbol_svg()` draws rmink's symbols as SVG in the library's format: strokes only, 64 by 64, self-contained.

## 2.23.0 — 2026-11-07

- `rmink sheet measure` measures with the pen on a sheet with a scale. A straight stroke becomes a length and a small cross or ring a count; writing and underlines are left alone. No model is involved.
- The results are ordinary PDF measurements and count markers in a layer of their own, with a CSV list of every length and count and the sums per group. Open PDF Studio 2026.45.0 lists the lengths as measurements and the counts as numbered groups, and running it again adds nothing.
- The scale is read from the sheet, so CAD sheets with one work too; `--scale` gives one to a sheet without.
- On a drawing from `rmink sheet drawing` a length along a wall takes the wall's category and a cross on a symbol counts as that symbol. Such sheets now record where the drawing lies on them.
- Lengths are as drawn by hand. On rm2 a 6000 mm wall drawn on the Garage overview at 1:25 measured 6043 mm. A cross whose stroke hooks where the pen lifts still counts.
- The MCP server has `measure_sheet`.

## 2.22.1 — 2026-11-07

- Pulling a second time onto a sheet that has files of its own attached, such as a DWG, no longer risks deleting one of them. The PDF library removed the wrong attachment when rmink replaced its record of the rounds; the attachments are now written anew, all of them kept.

## 2.22.0 — 2026-11-07

- `rmink sheet drawing` puts a clean drawing on a PDF sheet at a true scale: the largest standard scale that fits, on A4 to A1, or the one you ask for. Categories become PDF layers, text stays text, and the scale is stored the standard way, so a PDF editor can measure the drawing. In Open PDF Studio 2026.45.0 Garage's walls measure 6000 and 4500 mm, and it exports to DXF in millimetres with the layers kept.
- The scale comes from the written dimensions. A drawing without any is refused, one that disagrees says so in its title block and as a warning, and every sheet says the scale is derived.
- Alternatives get a page each, with each option in a layer of its own. Only one shows at a time, starting with the chosen one, and you switch in the PDF editor's layer panel.
- The MCP server has `save_drawing_pdf`.
- Characters the PDF font lacks, such as the dash in 16–32, are replaced by their plain form on status lists too, instead of by a wrong character.

## 2.21.0 — 2026-11-07

- `rmink sheet send` puts a PDF of any size on the tablet: an overview whose numbers open the tiles, and tiles that show the sheet at its printed size and lead back. `rmink sheet pull` adds what was written to the original PDF as ordinary annotations, each stroke with its pressure, layer and an id, so pulling again adds nothing. It works on rotated and cropped sheets.
- `rmink sheet points` groups the ink into numbered notes, rings and lines, without a model, with an image of each. Fill in the text, and `rmink sheet punch` adds the points as numbered comments in a layer of their own, with a CSV list that opens in a Swedish Excel.
- `rmink sheet status-send` makes a status list for the tablet: a row per point with the statuses from BEAst Effektivare granskning and, with `--ansvariga`, who is responsible. `rmink sheet status-pull` reads the crosses, again without a model. A row that is unclear changes nothing and is reported.
- The results open in Open PDF Studio with ink, pressure, layers and status, tried on 2026.45.0, and from there export to DXF.
- The MCP server has the same steps: `send_sheet`, `pull_sheet`, `read_sheet_points`, `save_sheet_points`, `send_status_list` and `read_status_list`.

## 2.20.3 — 2026-11-07

- Ink in a pen colour newer than rmink knows is read instead of lost. On rm2 the highlighter writes such a colour, so highlighted strokes went missing without a message in workbooks and drawing rounds. They now arrive, which means a highlight in a choice box can read as a cross.

## 2.20.2 — 2026-11-07

- `/rounds` has two tabs: **Bygg** with the drawings and *Ny skiss*, **Skola** with the workbooks and *Ny arbetsbok*. Each shows how many it holds, and the page remembers the last one used.
- The intro on `/rounds` and the help text on *Rita om* describe what they do today.

## 2.20.1 — 2026-11-07

- Open remarks are black on rm2 and Pure, as are their rings and numbers, because the gray was hard to read. This also applies to saved drawings when they are drawn again.
- `SVAR:`, its answer lines and ÄNDRINGAR are gray on every tablet.
- *Rita om* on `/rounds` and `rmink upgrade` log that the drawing was redrawn with its content unchanged, instead of naming a layout change.

## 2.20.0 — 2026-11-05

- The tool is also served at `/app`, because the hosted site now has a home page at `/`. `rmink web` and Docker still show the tool at `/` as before.
- The tool's header links to the home page and to what else rmink does.
- The demo video no longer keeps playing behind the page when the dialog is closed right after it opens.

## 2.19.0 — 2026-11-01

- Four new groups in rmink skola, seven to nine topics each with grades 1–9:
  - **Multiplikation** (`rmink/Skola/Matematik/Multiplikation/`): repeated addition, the tables, times 10/100/1000, long multiplication, decimals, order of operations, word problems with times and division.
  - **Geometri** (`rmink/Skola/Matematik/Geometri/`): shapes, length and units, perimeter, area of rectangles and triangles, angles, scale, volume, the circle, Pythagoras' theorem. A workbook has no pictures, so the figures are described in words with their measures.
  - **Stavning** (`rmink/Skola/Svenska/Stavning/`): sounds and letters, double consonants, the sj- and tj-sounds, the j-sound, the ng-sound, common hard words, compound words.
  - **Glosor** (`rmink/Skola/Engelska/Glosor/`): English words by theme, from colours and numbers to feelings and describing words.
- *Grammatik* moves into a Svenska folder: its workbooks go in `rmink/Skola/Svenska/Grammatik/`. A workbook already in `rmink/Skola/Grammatik/` gets *Flytta till grupp…* on its card on `/rounds` (or `rmink workbook move <name> --group grammatik`).
- A free-text workbook that fits no group gets a new group in its subject's folder ("Svenska/Läsförståelse"), or a new subject folder ("NO/Kemi"), instead of a folder of its own directly in Skola.

## 2.18.0 — 2026-11-01

- A new maths group, **Procent** (`rmink/Skola/Matematik/Procent/`), with seven topics: what a percentage is, percent of a number, what percentage, discounts and increases, change factor, percent and percentage points, and interest.
- A workbook written from free text, without a group, is now filed by Claude. It goes in the group it fits (the catalogue's groups and those saved workbooks are in), or in a new group when none fits: maths under `Matematik/` ("Matematik/Geometri"), other subjects on their own ("Engelska"). The summary says *Ny grupp: …* when it made one. Before, such a workbook landed in `rmink/<name>/` outside Skola.
- *Flytta till grupp…* is on every workbook's card on `/rounds`, so a workbook can move between groups (a percentage test from Bråk och division to Procent). It lists the catalogue's groups and those other workbooks are in. `rmink workbook move --group` takes a group of one's own too, such as `Matematik/Geometri`.

## 2.17.0 — 2026-11-01

- The maths groups have a folder of their own: workbooks in *Plus och minus* and *Bråk och division* go in `rmink/Skola/Matematik/<group>/<name>/`. *Grammatik* stays in `rmink/Skola/Grammatik/`. A group in `skola.toml` can name such a `folder`.
- Workbooks already in a maths group's old folder get *Flytta till grupp…* on their card on `/rounds` again, to move them into Matematik (or `rmink workbook move <name> --group <group>`). A group folder that the last workbook moves out of is removed.

## 2.16.0 — 2026-11-01

- rmink skola has a Swedish group, **Grammatik** (Svenska), with seven topics: sentences and punctuation, nouns, verbs and tense, adjectives and comparison, more word classes, parts of a sentence, and main and subordinate clauses. Its workbooks go in `rmink/Skola/Grammatik/<name>/`. Before, a grammar workbook could only be made from free text, without a group, so it landed in `rmink/<name>/` outside Skola. Move such a workbook with *Flytta till grupp…* on its card on `/rounds`, or `rmink workbook move <name> --group grammatik`.
- The grade instruction sent to Claude no longer speaks of numbers ("tal"), so it fits subjects other than maths.

## 2.15.1 — 2026-11-01

- A notebook name you type keeps its dots: "Test 2.15.0" was sent and downloaded as "Test 2.15".
- Drawings and workbooks saved twice in quick succession on a coarse clock (Windows) no longer get the same file name in the Blob store, so the second save does not replace the first in the history.

## 2.15.0 — 2026-11-01

Photo to ink in the web UI is much quicker to adjust, and Send to reMarkable works again for accounts with many notebooks.

- The server keeps the lines it extracted from a photo. Extracting the lines is about 70 % of a conversion, and the shading style, density and contrast do not change them. Changing any of those, picking a style, or downloading or sending what the preview shows now reuses the lines: on the hosted site that takes a second or two instead of 15–25 s.
- Shading previews are made only for the styles you choose to compare, and only after you press Compare. They are made after the main preview, so they reuse its lines, instead of a second full conversion running beside it on every change.
- The status line shows the seconds a preview took, and "lines reused" when only the shading was redrawn. While a preview is running it counts the seconds.
- The main preview draws its picture straight from the strokes instead of writing and re-reading the `.rm` file. Downloads still go through the file writer, and writing a page is faster: the points of all strokes are converted at once (the bytes written are the same).
- Send to reMarkable: a token connected in the browser now keeps rmapi's notebook list on the server instance between sends, like the owner's token. Before, every send from the browser read the metadata of every notebook (about 2,900 requests for 1,000 notebooks) with 2 requests at a time and a 90 s limit, so large accounts always got "did not answer in time". A send without a kept list gets 270 s and 6 requests at a time. The list is never saved to Blob, and the browser's token is still not kept.

## 2.14.6 — 2026-10-31

- A revision no longer ends with a copy of the sketch or of the revision it was made from. It has the drawing, the remarks page and the alternatives when there are any. The sketch and earlier revisions are in the drawing's `Tidigare` folder. `rmink draw` and the MCP tool still add the sketch when asked.

## 2.14.5 — 2026-10-31

- The rings, corner marks and numbered badges of open remarks count when a drawing is fitted to the page too, so a badge beside an element at the edge no longer touches the side of the page.

## 2.14.4 — 2026-10-31

- Dimension lines, their labels and angle arcs count when a drawing is fitted to the page, so they stay inside it. Before, a dimension on the right could run 20 px off the page.

## 2.14.3 — 2026-10-31

- Drawings fill the page width with their labels:
  - The drawing and its texts are measured together, and the drawing gets the largest scale at which both fit, centred on the page. Before, labels beside the drawing made it shrink in steps and left the other side empty.
  - The open remarks go on a page of their own whenever keeping them under the drawing would make it noticeably narrower (more than 10 %), not only when they do not fit at all. With the remarks apart, the drawing can take three quarters of the page height.

## 2.14.2 — 2026-10-31

- When the open remarks do not fit under the drawing even at its smallest, they go on a page of their own (page 2) with their answer lines, and the drawing gets the whole first page. The title block says how many remarks there are and that they are on page 2.
- The next round reads the remarks page as if it lay below the drawing, so writing on its SVAR lines answers the remarks as before. "Rita om" finds the sketch page after it.

## 2.14.1 — 2026-10-31

- Drawings use the page width and stay on one page:
  - A drawing that runs off the page, or is taller than its share of it, is shrunk and moved onto the page. Before, only small drawings were enlarged.
  - When the remarks and their answer lines would make the page longer than the screen, the drawing is made smaller so it all fits on one page, which the tablet and the desktop app show at full width. With four or more open remarks the page can still grow a little.
  - Narrower side margins for the title block, the remarks and the answer lines, and slightly tighter answer lines.
- `/rounds`: every drawing has "Rita om", which sends it again drawn the current way as its next revision.

## 2.14.0 — 2026-10-31

- The hosted site keeps drawings and workbooks in its Vercel Blob store instead of the browser, so `/rounds` shows them on every device and a cleared browser loses nothing.
  - Each save is a new file under `rmink/store/`, never overwritten, so a round always reads the newest version and the older ones are the history.
  - The first time `/rounds` opens with the database, it moves what that browser kept into it.
  - `rmink store-push` copies the drawings and workbooks saved on your computer to the site. It asks for the site's key.
  - Upstash Redis is still used instead when it is configured.

## 2.13.0 — 2026-10-31

- Workbooks use the page better, with room to write (layout 2, for new workbooks):
  - Answer boxes share the free space at the bottom of each page, so a page no longer ends in a blank third. A box that asks for more lines gets more of it.
  - Ruled lines are 34 pt apart instead of 26 pt (about 12 mm), since handwriting on a tablet is large, and every written answer has at least two lines.
  - Choice boxes are 20 pt instead of 16 pt.
  - Narrower margins (22 pt instead of 40 pt), and the answer boxes start under the question text and run out to the margin. The ruled lines go almost to the edges of the box.
  - Claude is asked for 2 lines for a short answer and 4–8 where the reader shows working or explains.
  - Workbooks made before keep their layout, so their next round still finds the boxes where you wrote.
  - `rmink workbook relayout <name>`, or "Större svarsrutor" on `/rounds`, sends an older workbook again in the new layout as its next revision, with the answers so far.
- Drawings:
  - A drawing sketched small is enlarged to fill the page width, at most 60 % of the page height, from the top. Text sizes stay, and labels stay on the page. Dimensions keep their values, so scale and measurements are unchanged. A drawing that already fills the page is left as it is.
  - Each open remark has three lines to write the answer on instead of one.
  - rmink bygg: new drawings are filed under `rmink/Bygg/<name>/`, beside `rmink/Skola/`. A sketch in a folder of its own (`rmink/Garage/skiss`) still gets its revisions in that folder.
  - `rmink upgrade <name>`, or "Till Bygg, större ritning" on `/rounds`, moves an older drawing into `rmink/Bygg/` and sends it again drawn the new way. It refuses when the current revision has marks a round has not read.

## 2.12.1 — 2026-10-30

- `/rounds`: a workbook without a group has "Flytta till grupp…" on its card. It moves the workbook, with its earlier revisions, into `rmink/Skola/<group>/` and updates what the browser keeps, like `rmink workbook move` does for workbooks saved on the computer.

## 2.12.0 — 2026-10-30

- rmink skola: workbooks for school, grouped by area. The first groups are "Plus och minus" (9 topics, from number bonds to negative numbers) and "Bråk och division" (12 topics, from sharing to fractions, decimals and percent), each topic with the school years it suits.
  - A workbook in a group goes in `rmink/Skola/<group>/<name>/` on the tablet, with `Tidigare/` as before. Workbooks without a group stay in `rmink/<name>/`.
  - `/rounds`: "Ny arbetsbok" has pickers for group, topic and school year, and the list of drawings and workbooks has a heading per group.
  - CLI: `rmink workbook new --group brak-division --topic-id forlanga-forkorta --grade 5`, and `rmink workbook catalog` lists the groups and topics.
  - MCP: `list_school_topics`, and `create_workbook` takes a `group`.
  - The catalogue is data in `src/rmink/workbook/data/skola.toml`, so new groups need no code.
  - `rmink workbook move Bråktest --group brak-division` moves an existing workbook, with its earlier revisions, into a group; the next round carries on there.
- Fix: a cloud path whose folder on the way is missing ("entry 'X' doesnt exist" from rmapi) now counts as missing, so rmink makes the folders instead of failing.

## 2.11.0 — 2026-10-30

- Workbooks get multiple-choice questions, mixed with the written ones: "Välj ett" (one right choice) or "Välj alla som stämmer" (all that apply).
  - Each choice has a box to cross. To take a cross back, fill the box in or strike through the row.
  - rmink reads the crosses itself and grades them, so a round with only crosses makes no call to Claude. Unclear ink, like a ring around a choice, goes to Claude.
  - Scoring: one right choice gives the question's points. With several right choices, each right cross gives a point and each wrong cross takes one away, never below 0.
  - Practice: a wrong answer gets a hint in the next revision ("Försök 2 av 3. Du valde B. B: …"). The hint says why the chosen choice is wrong without naming the right one, and the boxes are empty for a new try, up to three attempts. The solution, a ring around each right box and the explanation, comes on the "Facit" layer when the question is right or after the last attempt.
  - Test: a question is locked once it is graded. Ink on a locked question stays as a note.
  - The results page shows the score of the first attempts beside the final score, and the attempts for each question.


## 2.10.0 — 2026-10-30

- Workbooks get solutions and grading.
  - Claude writes a solution and points for every question. The solution is drawn under the box in rmink's single-stroke capitals, on a hidden layer "Facit" that can be shown in the layer panel.
  - Two modes: in a practice workbook (the default) the solutions are on the tablet from the start. In a test (`--mode test`, or "Prov" on `/rounds`) they come with the first graded revision.
  - Rounds grade each answer against the solution: correct, partial or wrong, with points and a short comment when it is not right. Equivalent answers count as correct, and the right method with an arithmetic slip is partial. The verdict is shown in the box.
  - A results page at the end shows the score and one row per question. Each row links to its question, and the page is listed in the contents and the outline. The revision is named e.g. "Procent r02 · 3 av 5 p".
  - Workbooks without solutions, like those from 2.9.0, work as before.

## 2.9.0 — 2026-10-30

- Workbooks: Claude writes a workbook on a topic, and you answer it by hand on the tablet.
  - The workbook is a PDF in the tablet's page format: a cover with a linked table of contents, sections that link back to the contents and on to the next section, and ruled answer boxes. The outline shows up in the tablet's contents panel.
  - The next round reads each box with new ink. Claude transcribes it word for word, without correcting it, and the new revision has the answers set as PDF text in the boxes. It goes in `rmink/<name>/` like a drawing, and the previous revision moves to `Tidigare`.
  - The handwriting that was read is either removed or kept on a hidden layer, "Handskrift", that can be shown in the layer panel. Ink outside the boxes, and ink Claude could not read, stays as it is.
  - An answer Claude is unsure of gets a "?" in the margin, and the revision is named e.g. "Bråk r02 · 1 att kolla". A tick in the box confirms the text. Writing in an answered box corrects it.
  - Ways to use it: `rmink workbook new` / `rmink workbook round`, the MCP tools `create_workbook`, `read_workbook` and `save_workbook_answers`, and the owner's `/rounds` page. See `docs/workbook.md`.
- `write_rmdoc` can write PDF documents (`pdf=`), and the writer can write hidden layers (`Page.hidden_layers`).

## 2.8.0 — 2026-10-29

- Walls in a hand sketch meet at 90°. `rectify` squares lines within 12° of horizontal or vertical (it was 4°), so a wall drawn a little askew comes out straight.
  - A corner where a horizontal and a vertical line overshoot or stop short of each other is closed.
  - The closing edge of a closed shape is squared too, so a box drawn skewed comes out as a rectangle.
  - A line with an angle dimension at one of its ends keeps its slope unless it is within 4°. Give a low roof pitch or a ramp an angle dimension to keep it.
- Rounds check the preview before saving: walls square, boxes rectangular, openings and fixtures along their walls. Claude fixes what is off and previews again. The MCP skill and `docs/sketch-to-drawing.md` describe the same rules.

## 2.7.7 — 2026-10-29

- The first listing after a cold start no longer times out. With an empty cache, rmapi reads every notebook's metadata, and 2 requests at a time could not finish within 90 s, so no cache was saved and every attempt started over. An rmapi run without a cache now gets 270 s and 6 parallel requests, once. Runs with a cache keep 2 requests and 90 s.

## 2.7.6 — 2026-10-29

- On Vercel the rmapi tree cache survives cold starts. The owner's cache is kept gzipped in a private Vercel Blob store and fetched when a new instance starts without one, so a cold start makes one request to Blob instead of about 2,900 to reMarkable Cloud. It is uploaded only when rmapi has changed it. This needs a Blob store connected to the project (`BLOB_STORE_ID` or `BLOB_READ_WRITE_TOKEN`) and `vercel-blob`, which is now part of the `rounds` extra. Without them, or if Blob fails, rmink works as before.

## 2.7.5 — 2026-10-29

- Even fewer calls to reMarkable Cloud:
  - rmapi now makes at most 2 requests at a time instead of 20 (`RMAPI_CONCURRENT`, which you can still set yourself). A sync with an empty cache gets the metadata of every notebook, and on a large account that burst set off the cloud's rate limit.
  - The owner's rmapi config is kept with the cache, so the user token is reused. Before, each run fetched a new one from the token endpoint, which allows the fewest requests.

  On an account with about 1,000 notebooks, one listing makes about 2,870 requests with an empty cache and 1 with a warm one.

## 2.7.4 — 2026-10-28

- Fewer calls to reMarkable Cloud. Each rmapi run used to start with an empty cache and fetch the metadata of every notebook on the account, so a few rounds in a row got the account rate limited (HTTP 429). The owner's token (`RMINK_CLOUD_TOKEN` on the server, or the token saved for the CLI and MCP server) now keeps rmapi's cache between runs. Other users' uploads still get a fresh temporary cache for each request.
- A 429 from the cloud says "wait a few minutes and try again" instead of rmapi's internal error.
- The Glöm button names the drawing on its second step: "Glöm Altan? Tryck igen".

## 2.7.3 — 2026-10-28

- The rounds page reaches only the `rmink` folder and what is in it. The server refuses any other path before rmapi runs, and the page's folder path starts at rmink with no way up to the tablet's root. "Annan anteckningsbok…" is now "Mappar i rmink…".
- A "Glöm" button on each drawing card on the rounds page. Two taps remove the drawing from this browser; the notebooks stay on the tablet.

## 2.7.2 — 2026-10-28

- A sketch you put in a folder under `rmink/` (for example `rmink/Bastu/Bastuskiss`) now stays in that folder. The drawing is named after the folder ("Bastu r01"), and the sketch moves to `Tidigare/` as "Bastu r00 skiss". Before, the round named the drawing after the notebook and made a new folder `rmink/Bastuskiss/`.

## 2.7.1 — 2026-10-28

- Open remarks on a large target, such as a long text or a whole wall, are marked with corner marks around it instead of a large ring that runs through other texts. The number goes at the first corner where nothing is drawn. Small targets keep their small ring.

## 2.7.0 — 2026-10-28

- Alternatives. Ask "hur tjock?" or "alternativ?" on a drawing, and the round puts 2–4 solutions on their own page after the drawing. Each one shows:
  - a small hatched section with a text for each layer
  - thickness, an estimated U-value, weight per m² and a cost level
  - pros and cons

  You choose by writing the letter on the remark's SVAR line. The next round sets `chosen` and draws that option's layers.
- Variants of typical assemblies in `assemblies.toml`:
  - platta på mark: standard, lågenergi, förstärkt, XPS, skumglas
  - yttervägg: standard, tjockare, utvändig isolering, PIR invändigt
  - altan: tryckimpregnerad, värmebehandlad, lärk, komposit

  `lookup_knowledge` lists an assembly's variants and returns each one as a ready option.
- `calculate` has `u_value(layers, kind)`: an estimated U-value with the λ-value method, counting studs and insulation as one zone and ignoring layers outside a ventilated gap. Materials have typical λ values, and there is a new material, skumglas (cellglasgranulat).
- The drawing font has · and a lower-case λ.
- Dimensions say their unit: "4800" is drawn as "4800 mm", and the title block says "Mått i mm". A dimension that already has a unit or text ("2,1 m", "45°", "c600") is drawn as written. `show_units: false` on a drawing leaves only the note in the title block. Rounds write units with every number in remarks.
- An angle's degrees move along the arc, or out from it, when a line runs where they would go, e.g. a king post down the middle of a ridge angle. They no longer sit on top of the line.

## 2.6.0 — 2026-10-28

- Angles on drawings. An angle dimension is drawn as an arc with arrows between two legs and its degrees ("38,7°"). Write "visa vinklarna" on a drawing and the round puts out the corner angles. A written angle that disagrees with the drawing by more than 2° becomes a question.
- Numbers come from code, not from Claude's head. Two new tools, in rounds and over MCP:
  - `measure` (MCP: `measure_drawing`) reads lengths, areas and corner angles off the drawing, in mm using the scale of the written dimensions.
  - `calculate` evaluates an expression safely. It covers:
    - trigonometry in degrees, hypotenuse and legs, any triangle from three sides
    - roof pitch as degrees, 1:x and percent
    - areas and volumes
    - weight from the approximate densities now in `materials.toml`
    - pieces at c/c spacing, lengths to buy, waste
    - set operations
- The drawing font has √, so a worked-out length such as "√(3600² + 1800²) ≈ 4025 mm" is drawn in full.
- A sketch archived as "Altan r00 skiss" names its drawing "Altan" when a round is run on it.
- 18 new drawing symbols for small-house plans, 33 in all:
  - el: elcentral, dubbeluttag, brandvarnare
  - VVS: WC, tvättställ, dusch, radiator, fallriktning
  - ventilation: tilluft and frånluft
  - kitchen: spis and kylskåp
  - building: trappa with walking direction, plint, räcke
  - drawing: detaljhänvisning, revisionsmärke and revisionsmoln
- A symbol catalogue, `symbols.toml`, says for each symbol:
  - what it means and which discipline and drawing types use it
  - when a drawing needs it
  - the text written next to it
  - how it usually looks when drawn by hand
  - which review rules apply

  Rounds read handwritten symbols with it ("N-pil", "GB", "fall 1:50"), and `lookup_knowledge` finds them.

## 2.5.1 — 2026-10-28

- Windows: a round on a local notebook such as `C:\ritningar\Altan.rmdoc` now names the drawing "Altan". Before, the whole path became the name, and the next round failed with "'NoneType' object has no attribute 'sketch'".

## 2.5.0 — 2026-10-28

- Revision rounds know Swedish building practice. Claude's cached reference now includes:
  - terms and abbreviations, including handwritten variants ("gips 13" → Gips typ A 12,5)
  - materials with the quality classes a drawing must state (C24, NTR A/AB, gips typ A/F/H, betong C25/30 + XC2, EPS 100 …)
  - typical small-house assemblies (YV1, IV1, PL1, ALT1 …)
  - review rules with their source: BFS 2024 (which replaced BBR), PBL/PBF and the Electrical Safety Act. Practice values and permit rules are raised as questions, never as errors.
- A new tool, `lookup_knowledge`, returns full entries with exact values and sources, both in rounds and over MCP; `drawing_reference` includes the summary. The data lives in `src/rmink/knowledge/data/*.toml`; see `docs/knowledge.md`.
- Long remarks and change-log lines in the title block wrap onto the next line instead of being cut off at 70 characters.
- The drawing font has §, –, ;, …, ≤, ≥, ≈, λ and É, so rule references such as "(BFS 2024:9 2 kap. 11 §)" are drawn in full.

## 2.4.1 — 2026-10-27

- `/rounds`: the file browser opens in the `rmink` folder, and "Välj anteckningsbok" on a drawing opens that drawing's own folder.
- `/rounds`: only a wrong key returns to the key prompt. An expired reMarkable connection is now shown as an error instead of logging out in a loop.
- `/rounds`: a slow listing of a folder you already left no longer replaces the folder you opened.

## 2.4.0 — 2026-10-27

- Revision rounds are filed like a drawing folder on a building project:
  - each drawing gets its own folder, `rmink/<drawing>/`, holding only the revision to mark up
  - earlier revisions and the original sketch move to `Tidigare/`
  - revisions are named `Altan r03 · 2 frågor`: two-digit revision numbers keep name order and time order the same, and the count shows which revisions wait for answers
  - rmink only moves notebooks that are in the `rmink` folder
- Every open remark under ANMÄRKNINGAR gets a SVAR line to write the answer on, and the title block shows the revision date.
- `/rounds` lists your drawings, each with its latest revision, open questions, history and a one-tap "Kör nästa varv". New sketches are picked from the `rmink` folder, with the full file browser as a fallback.
- `rmink round Altan` runs the next round on the drawing's latest revision. `rmink draw --send` and the MCP tool `save_revision(send=True)` file revisions the same way.

## 2.3.1 — 2026-10-27

- `/rounds` keeps drawings between rounds in the browser, so a hosted server needs no database. Upstash Redis is still used when it is configured.

## 2.3.0 — 2026-10-27

- Sketch to clean drawing (experimental, not yet verified on a tablet): read a hand-drawn page back from a notebook or the reMarkable Cloud, let Claude interpret it, and get a clean revision with straight lines, dimension lines, symbols, a legend and a title block. Mark the revision up on the tablet, and the next round picks up only your new marks. Colour tablets show categories in colour; rm2 and Paper Pure use line types. MCP tools: `read_sketch`, `drawing_reference`, `render_drawing_preview`, `save_revision`, `get_drawing`. CLI: `rmink sketch` and `rmink draw`. See `docs/sketch-to-drawing.md`.
- `rmink cloud connect|ls|get|put`, and the MCP tools `cloud_connect` and `cloud_list`. The CLI and MCP server keep the token in `~/.config/rmink/cloud.toml`.
- Notebooks can have more than one layer per page. Single-layer output is unchanged.
- Revision rounds with Claude (experimental): `rmink round DOCUMENT` and, on a hosted server configured for it, an owner-only `/rounds` page. Pick a marked-up notebook and the next clean revision is sent to the tablet, with questions as open remarks on the drawing. Needs `rmink[rounds]` and an Anthropic API key; drawings are kept in `~/.config/rmink/drawings` or Upstash Redis.

## 2.2.1 — 2026-10-24

- Web UI: the shading previews are about twice as fast, so they also appear for camera photos in Safari on iPhone. If they still fail, the strip says why instead of disappearing.

## 2.2.0 — 2026-10-24

- Web UI: "Send to reMarkable" uploads the notebook straight to the reMarkable Cloud, so it syncs to the tablet without USB. It uses [rmapi](https://github.com/ddvk/rmapi) (set `RMINK_RMAPI` or have `rmapi` on the PATH; the button is hidden otherwise). The first time it asks for a one-time code from my.remarkable.com; the connection is kept only in the browser. Notebooks land in *My files*, and a taken name gets `_2`, `_3` and so on.

## 2.1.1 — 2026-10-11

- Web UI on phones: a "Take a photo" button opens the camera, and the photo joins the file list like any other upload. It is named by date and time, because iOS calls every camera shot image.jpg.
- Web UI on phones: the upload area says "Choose files" instead of "Drop files here".

## 2.1.0 — 2026-10-11

- Shading: photos and portraits can keep their grey tones as stippling, a halftone dot screen, hatching, cross-hatching or pencil strokes whose pressure follows the tone (`--shading`, `--shade-density`, `--shade-contrast`; the same options in the web UI and the MCP tools).
- Web UI: a "Shading" strip shows the first photo in every style side by side; click one to preview and download it.
- Web UI: pen and line thickness are now visible next to the other options (thickness was not settable before).
- `rmink preview` takes `--pen`; the MCP tools take `pen` and `width`.
- Strokes can carry per-point pressure; the preview draws pencil lighter at low pressure.

## 2.0.6 — 2026-10-10

- Web UI: link previews. The start page has a title, a description and a share image (`/og.jpg`), so a link to rmink on LinkedIn and other sites shows a card instead of a bare "rmink".

## 2.0.5 — 2026-10-10

- Web UI: a "Watch the demo" button next to the support button opens the demo video (English or Swedish) in a dialog. `/?demo` opens it on load, `/?demo=sv` in Swedish. Set `RMINK_DEMO_URL=""` to hide it.
- Web UI on phones: a single preview uses the full width.

## 2.0.4 — 2026-10-10

- Web UI on phones: the preview comes right after the file list instead of below all the options, with a smaller empty state and two previews per row.

## 2.0.3 — 2026-10-10

- Support rmink with 100 kr: a Stripe link in the web UI (button, a dismissible note after downloads, footer), in `rmink web` and in the README. Set `RMINK_SUPPORT_URL=""` to hide it, for example in a fork.

## 2.0.2 — 2026-10-10

- Fix: downloads from the web UI are served as `application/octet-stream` instead of `application/zip`. Safari on macOS unpacked the notebook into a folder, and once that folder was zipped again the tablet could not import it.
- New `rmink repair` command and a "Repair a notebook" option in the web UI. They turn such a re-zipped folder back into a working `.rmdoc`.

## 2.0.1 — 2026-10-10

- Web UI: large photos are shrunk in the browser before upload (at most 3200 px, as JPEG). Uploads get faster, and photos fit the request size limit of hosted deployments.
- Web UI: a clear message when the upload is over the server's limit.
- Ready-made Vercel deployment in `deploy/vercel/`; see `docs/hosting.md`.

## 2.0.0 — 2026-10-10 — rmink

Rewritten as `rmink`, a pure-Python converter.

- Writes native `.rm` **v6** pages via rmscene. drawj2d and Java are no longer needed.
- New inputs: PNG/JPG/WebP/TIFF/HEIC photos and images, and SVG. Scanned PDFs are detected automatically.
- Centerline tracing: handwriting becomes single strokes, with the line width preserved.
- Colour support for Paper Pro and Paper Pro Move: colours are clustered and mapped to the pen palette.
- Device profiles for rM2, Paper Pure, Paper Pro and Paper Pro Move, plus a `calibrate` command. The output was tested on a reMarkable 2: notebooks open, and erasing, lasso and stroke width work. Pure, Pro and Move are still marked beta.
- New CLI commands: `convert`, `preview`, `inspect`, `devices`, `calibrate`, `mcp`.
- MCP server and Claude skill.
- Licensed under AGPL-3.0-or-later. An optional support link (Stripe Payment Link via `RMINK_SUPPORT_URL`) appears in the web UI and README.
- Web UI (`rmink web`) with drag and drop, live preview and download. It ships with a Dockerfile and configurable limits for hosting.
- Fixes: file names no longer mangled by `strip(".pdf")`; `sizeInBytes` is now filled in; the `.content` author UUID matches the pages; no more relative template or output paths.

## 1.1.0

- Added Windows support
- Replaced pdf2image with PyMuPDF

## 1.0.0

- Initial release (Linux only)
