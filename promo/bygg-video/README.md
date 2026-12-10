# rmink bygg-video av riktiga sidor från plattan

En tyst, textad video (60 s, svenska) om ritningen Garage i `rmink/Bygg/Garage/`,
från handritningen (r00) till revision 8: den digitala ritningen, alternativen
A–D för plattan, användarens handskrivna svar "Alt B", r02 med B på ritningen,
varje revision r01–r08, och nya handskrivna svar på r07 och r08 som ritas in.
16:9 och 4:5, hela tiden utzoomad (ringar pekar ut saker).

`pages.py` renderar varje sida i de nedladdade anteckningsböckerna (`.rmdoc`) som
plattan visar dem, och sparar användarens egna streck (en annan CrdtId-författare
än rminks) som SVG-banor så att videon kan skriva dem igen. Motorn är den i
`promo/real-video/`.

```bash
# från repots rot, med projektets venv
python -c "from rmink import cloud; t = cloud.load_token(); b = '/rmink/Bygg/Garage/'
names = ['Tidigare/Garage r00 skiss'] + [f'Tidigare/Garage r0{i} · 2 frågor' for i in range(1, 8)] + ['Garage r08 · 1 fråga']
[open(f'r{i:02d}.rmdoc', 'wb').write(cloud.get(t, b + n)) for i, n in enumerate(names)]"
python promo/bygg-video/pages.py promo/out/bygg $(for i in 0 1 2 3 4 5 6 7 8; do printf "r%02d=r%02d.rmdoc " $i $i; done)
python promo/bygg-video/sign.py promo/out/bygg       # Hegwaldr-märket på sidorna, se Varumärket
python promo/bygg-video/render.py sv wide --stills 7,13,19,26,33,40,47,53   # granskningsark
python promo/bygg-video/render.py sv wide    # → promo/out/rmink-bygg-real-sv-16x9.mp4
python promo/bygg-video/render.py sv tall    # → promo/out/rmink-bygg-real-sv-4x5.mp4
```

Ringarnas lägen i `video.html` anges i rm2:s skärmpixlar (1404 × 1872).

## Plattan

Plattan är reMarkable 2 från `promo/laxa-video/`: ljus ram, mörk metallrygg till
vänster, grått e-papper och den hopfällda verktygsknappen. Dokumentets namn står
under plattan, och ringarna som pekar ut saker är svarta, eftersom inget på
skärmen har färg.

## Varumärket

Videon bär Hegwaldrs identitet, som `promo/kalender-video/`: nattblått med gult
som accent, Barlow Semi Condensed i versaler för rubriker och etiketter, Inter
för text, logotypen stort i de första sekunderna, längs överkanten och på det
ljusa slutkortet under "rmink – av". Logotyper och typsnitt finns i `promo/brand/`.

Anteckningsböckerna gjordes före 2.30, när sidorna inte bar något märke. `sign.py`
ritar det på kopior av sidorna (`*-s.png`, listade i `signed.json`) med rminks egna
streck, där `rmink.drawing.render` sätter det i dag: "RMINK AV", skölden och
"HEGWALDR" som avslutar namnrutan på sida 1 där den fortfarande ligger på första
skärmen (r05 till r08), och den lilla skölden i nedre vänstra hörnet på sidorna
efter (alternativsidan växer lite för att få plats med den). Sidorna är i övrigt
de riktiga; de nedladdade originalen lämnas som de var.
