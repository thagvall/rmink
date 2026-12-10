# rmink: ritningen på bygget (Open PDF Studio)

En tyst, textad video på 60 s på svenska: ritningen Garage som ett skalenligt
A3-ark, `rmink sheet send` lägger det liggande på rm2, pennan skriver på det,
`rmink sheet pull` tar bläcket tillbaka in i PDF:en, och Open PDF Studio visar
bläcket på ett eget lager och väggstrecket som ett mått (2607 mm, 1:25).

Allt är riktigt: plattans sidor och de 20 strecken kommer från
`output/ark/liggande/Garage A3 liggande hämtad.rmdoc` (skrivna igen i den
ordning de skrevs), det återlämnade arket är `… med bläck med mängder.pdf`, och
bilderna från Open PDF Studio är skärmbilder av OPS 2026.45.0 på Macen med den
filen öppen (lagerbilderna är beskurna så att filens sökväg i Egenskaper inte syns).

```bash
L=output/ark/liggande
python promo/ops-video/pages.py promo/out/ops "$L/Garage A3 liggande hämtad.rmdoc" "$L/Garage A3 liggande.pdf"
# + promo/out/ops/sheet-ink.png (sida 1 i den hämtade PDF:en, 150 dpi, med anteckningar)
# + promo/out/ops/ops-layers.png, ops-layers-off.png, ops-measure.png (OPS-fönstret i 2x)
python promo/ops-video/render.py sv phone --stills 2,15.8,24,35,41,48,56   # granskningsark
python promo/ops-video/render.py sv phone   # → promo/out/rmink-ops-sv-9x16.mp4
python promo/ops-video/render.py sv wide    # → promo/out/rmink-ops-sv-16x9.mp4
```

Ringarnas lägen i `video.html` anges i skärmbildens pixlar (2x OPS-fönstret, 1470×832).

## Varumärket

Videon bär Hegwaldrs identitet, som `promo/kalender-video`: nattblått för scenen,
gult som enda accent (kapitel, aktivt steg, ringarna på bilderna från Open PDF
Studio), Barlow Semi Condensed i versaler för rubriker och Inter för text.
Logotypen är stor i de första sekunderna med "rmink – av Hegwaldr", ligger längs
överkanten genom videon och avslutar det ljusa slutkortet. Logotyper och typsnitt
läses från `promo/brand/` (kopior från hegwaldr-repot). Etiketten under scenen
innehåller filnamn och sätts inte i versaler.

Inget läggs till på plattan: ett ark är användarens eget innehåll och rmink
trycker ingen logotyp på det (2.30.0). Plattans sidor, bläcket och skärmbilderna
är orörda.
