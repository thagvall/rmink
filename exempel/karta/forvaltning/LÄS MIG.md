# Förvaltning: rondering och felanmälan på kartan

Ett exempel på en tillämpning av `rmink karta`. Föreningen och dess hus är påhittade.

## Så används den

1. Dubbelklicka på `Starta förvaltning.command` med plattan i kabeln. Första gången läggs kartan
   "Förvaltning Kungsholmen" i `rmink/Karta`.
2. Gå ronden och rita på kartan:
   - **Kryss** där något är trasigt, **ruta** där något ska göras, **pil** för något som ska flyttas.
   - Skriv en kod bredvid: B1 Belysning, L1 Lekplats, S1 Snö och halka, K1 Klotter. Egna koder skriver du
     på raderna A1 och A2 under kartan.
   - `!` när det passar, `!!` den här veckan, `!!!` i dag.
3. rmink svarar med en karta där varje märke har ett nummer, närmaste adress och det du skrev, det mest
   brådskande först. Listan går att föra över till ett ärendesystem.
4. Ett streck mellan två punkter ger gångavståndet, till exempel från soprummet till hus C.

## Arket

`Fastigheter.xlsx` har föreningens hus och utrymmen. Byt raderna mot dina egna: Namn, Slag och antingen
Lat och Lon eller Adress och Ort. Varje slag får bokstaven i kolumnen Tecken. Arket läses på datorn och
skickas aldrig någonstans.

## Det som inte finns

Ytor räknas inte, och vägar gäller till fots. Kartan visar hela Kungsholmen; föreningens hus syns
först på delarna och närbilderna.

## Kartan och första starten

Startfilen är för Mac och Linux och körs ur en klon av rmink. Första gången frågar den innan den
installerar rmink i klonen, i `.venv`. Mappen `rmink/Karta` måste finnas på plattan.

Kartan hämtas från Protomaps, gjord av OpenStreetMap-data, en gång. Deras server ser vilket område det
gäller, men inget av det du ritar. En egen kartfil (`.pmtiles`) i `exempel/karta/` används i stället,
och då hämtas inget. En annan plats väljer du med raderna `NAME`, `MITT` och `RADIE` överst i startfilen.
