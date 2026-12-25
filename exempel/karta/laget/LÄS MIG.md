# Läget: vad en bostad har nära

Ett exempel på en tillämpning av `rmink karta`, med temat `laget` som finns i rmink.

## Så används den

1. Dubbelklicka på `Starta läget.command` med plattan i kabeln. Första gången läggs kartan
   "Läget Kungsholmen" i `rmink/Karta`.
2. Sätt ett **kryss** på bostaden. En **ruta** är en annan bostad att jämföra med.
3. Varje kryss och ruta får en egen sida i ärendet: gångavstånd och gångtid till närmaste skola,
   förskola, station, matbutik, apotek och bibliotek, med vägen till den första utritad.
4. Ett streck mellan två punkter ger fågelvägen och två vägar längs gatorna.

## Det som inte finns

Platserna kommer ur OpenStreetMap och har luckor: en skola som saknas där saknas här. Avstånden gäller
till fots, 80 meter i minuten. Kollektivtrafikens linjer och restider finns inte. Kontrollera uppgifterna
innan de används i ett prospekt.

## Kartan och första starten

Startfilen är för Mac och Linux och körs ur en klon av rmink. Första gången frågar den innan den
installerar rmink i klonen, i `.venv`. Mappen `rmink/Karta` måste finnas på plattan.

Kartan hämtas från Protomaps, gjord av OpenStreetMap-data, en gång. Deras server ser vilket område det
gäller, men inget av det du ritar. En egen kartfil (`.pmtiles`) i `exempel/karta/` används i stället,
och då hämtas inget. En annan plats väljer du med raderna `NAME`, `MITT` och `RADIE` överst i startfilen.
