# rmink bygg-video: garaget och alternativen A–D

En tyst, textad video (60 s, svenska). Ett garage ritas för hand med frågan
"hur tjock, vilka alternativ?". Claude ritar det digitalt, sida 2 visar
alternativen A–D, svaret "Alt B" skrivs på SVAR-raden, och r02 har B inritat.
16:9 och 4:5.

Det här är riktigt: sidorna är ägarens Garage r01 och r02, och svaren är
ägarens streck från plattan, uppspelade i den ordning de skrevs. Alternativens
figurer, för- och nackdelar kommer från sida 2.

Det här är arrangerat: r00 var inte handskriven, så handritningen är omritad
med samma innehåll. Chatten, tomten och de färgade lagerstaplarna är
illustrationer (staplarna är skalenliga, själva sidan har grå skraffering).
Plattan är reMarkable 2 från `promo/laxa-video/`; ikonerna i verktygsfältet är
ritade efter en beskrivning.

Sidbilderna kommer från `promo/bygg-video/` (se dess README) till
`promo/out/bygg/`. `utkast.py` ritar om två rader på r01 och r02 med rminks egna
bokstäver, så att det står UTKAST och handritningen.

```bash
# från repots rot, med projektets venv
python promo/garage-video/utkast.py promo/out/bygg
python promo/garage-video/render.py sv wide --stills 9,27,38,44,51   # granskningsark
python promo/garage-video/render.py sv wide    # promo/out/rmink-garage-sv-16x9.mp4
python promo/garage-video/render.py sv tall    # promo/out/rmink-garage-sv-4x5.mp4
```

## Varumärket

Videon bär Hegwaldrs identitet, som `promo/kalender-video/`: nattblått,
havsblått och lite gult, Barlow Semi Condensed i rubriker och Inter i text,
från `promo/brand/` (kopior från hegwaldr-repot). Logotypen står stort över
tomten i de första sekunderna, signerad "rmink – av Hegwaldr", sedan längs
överkanten och på det ljusa slutkortet. Tomten är ritad i samma blå toner.

På plattan sitter logotypen där rmink 2.30 ritar den. Sidorna är från före
2.30, så märkena läggs över dem i bläck: den lilla skölden i nedre vänstra
hörnet på alternativsidan (syns när man rullar till alternativ D, vilket rullar
lite längre än förut för att nå den; den står vid sidans egen vänsterkant,
eftersom den här sidan gjordes innan sidorna flyttades fria från verktygsfältet),
och "RMINK AV", skölden och HEGWALDR som avslutar namnrutan på r02. På r01
hamnar märket nedanför skärmen och visas inte.
