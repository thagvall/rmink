# rmink: kalendern

En textad animation på 86 s på svenska, stående (9:16) och liggande (16:9): kalendern på
plattan, bokningar och en uppgift skrivna med pennan (bara text, ett streck för
längden, skrivna klockslag och ett frågetecken), läsningen från telefonens sida
`/kalender`, nästa revision med bläcket som bokningar bredvid Google Kalenders,
kryss för klart och bekräftat, och de nya bokningarna som lämnas till Google
Kalender genom Claude.

Sidorna på plattan är rminks egna. `pages.py` bygger tre revisioner av en
kalender med `rmink.planner` (r01 tom, r02 med det som skrevs och Googles
händelser, r03 avbockad) och renderar år, månad, vecka och dag till
`promo/out/kalender/`. `video.html` är en SVG-tidslinje med `seek(t)` som lägger
pennan, bläcket och etiketterna ovanpå. Telefonsidan följer
`web/static/calendar.html`; Google Kalender-vyn är en enkel dagsvy, inte en
kopia av appen. Personerna, bokningarna och händelserna är påhittade.

```bash
python promo/kalender-video/pages.py                               # kalendersidorna
python promo/kalender-video/render.py sv phone --stills 3,16,38,50 # granskningsark
python promo/kalender-video/render.py sv phone                     # → promo/out/rmink-kalender-sv-9x16.mp4
python promo/kalender-video/render.py sv wide                      # → promo/out/rmink-kalender-sv-16x9.mp4
```

Den följer docs/planner.md: telefonsidan läser genom reMarkable Cloud och tar in
kalendrar åt ett håll; nya bokningar når Google Kalender genom Claude med
Google Kalender-kopplingen, och ändringar som görs på plattan skrivs inte tillbaka.

## Varumärket

Videon bär Hegwaldrs identitet: dess färger och typsnitt (nattblått, havsblått,
gult; Barlow Semi Condensed och Inter), logotypen stort i början, längs
överkanten och på slutkortet, signerat "rmink – av Hegwaldr". Filerna i
`promo/brand/` är kopior från hegwaldr-repot (`brand/logos`, `brand/fonts`,
typsnitten under SIL Open Font License). På plattan är den lilla skölden den som
rmink trycker i hörnet på varje sida; den pekas ut en gång.

## Rösten

`voice.json` innehåller vad som sägs och när.

```bash
promo/out/assets/voices/venv-klon/bin/python promo/voice_klon.py promo/kalender-video/voice.json tommy   # → …-tommy.mp4
```

`voice_klon.py` läser replikerna med en klonad röst på den här datorn; se dess
docstring. Inspelningen av rösten stannar i `promo/out/`, utanför repot.
