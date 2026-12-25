# Hemtjänst: dagens rutt

Ett exempel på en tillämpning av `rmink karta`, med temat `hemtjanst` som finns i rmink.

## Så används den

1. Dubbelklicka på `Starta hemtjänst.command` med plattan i kabeln. Första gången läggs kartan
   "Hemtjänst Kungsholmen" i `rmink/Karta`.
2. Rita en **ruta** där dagen börjar och ett **kryss** vid varje besök. Koder: D1 Dubbelbemanning,
   N1 Nyckel, M1 Medicin, L1 Lyft.
3. Ärendets första sida är "Dagens rutt": besöken i den ordning som ger kortast väg till fots, med
   meter och minuter per sträcka och summan. Numren på kartan är den ordningen.
4. Sudda kryssen när dagen är slut. Nästa dag är ett nytt ärende.

## Personuppgifter

Var någon bor och att den har hemtjänst är känsliga uppgifter. Startfilen kör därför över kabeln och med
`--utan-claude`, och temat är märkt privat: ingen bild av kartan går till Claude, inte heller när en annan startfil vaktar kartan. Skicka inte kartan eller ärendena genom
reMarkables moln. Ärendena ligger kvar på plattan tills du tar bort dem.

## Det som inte finns

Rutten slutar vid sista besöket och går inte tillbaka. Tider för besöken, tidspassade besök och cykel
eller bil räknas inte: gångtiden är 80 meter i minuten. Utan ruta börjar rutten vid det besök som ger
kortast väg. Med fler än åtta platser är ordningen bra men inte säkert den kortaste.

## Kartan och första starten

Startfilen är för Mac och Linux och körs ur en klon av rmink. Första gången frågar den innan den
installerar rmink i klonen, i `.venv`. Mappen `rmink/Karta` måste finnas på plattan.

Kartan hämtas från Protomaps, gjord av OpenStreetMap-data, en gång. Deras server ser vilket område det
gäller, men inget av det du ritar. En egen kartfil (`.pmtiles`) i `exempel/karta/` används i stället,
och då hämtas inget. En annan plats väljer du med raderna `NAME`, `MITT` och `RADIE` överst i startfilen.
