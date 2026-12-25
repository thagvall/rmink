# Övning: planera, genomföra och följa upp på kartan

Ett exempel på en tillämpning av `rmink karta` för ett hemvärnsförband eller en frivilligorganisation.
Övningen, förbandet och platserna är påhittade.

## Så används den

1. Dubbelklicka på `Starta hemvärn.command` med plattan i kabeln. Första gången läggs kartan
   "Övning Kungsholmen" i `rmink/Karta`.
2. Rita på kartan:
   - **Kryss** där en grupp eller en post står. Skriv gruppens namn eller den egna koden A1 bredvid.
   - **Ruta** där något saknas, med en kod: M1 Mat, D1 Drivmedel, S1 Sjukvård, F1 Fordon, U1 Materiel,
     V1 Vapen. Utropstecken säger hur bråttom: ! vid tillfälle, !! före nästa
     skede, !!! omedelbart.
   - **Pil** för en förflyttning, och ett **streck** längs gatorna för en väg. Svaret är längden och
     gångtiden.
3. Svaret är ett eget dokument: punkterna numrerade, det mest brådskande först, med adress,
   koordinat och närmaste plats av varje slag ur arket, till exempel närmaste drivmedelsplats.
4. Kartan är en master och ändras inte. Ett nytt skede eller en ny dag börjar med en tom karta, och
   varje ärende ligger kvar som en bild av läget då.

## Arket

`Övning.xlsx` har stabsplats, sambandscentral, förläggning, kök, drivmedel, fordon, förråd,
förbandsplats och samlingsplats. Märkena på kartan har samma bokstav som koderna: M, D, F och U.
Stab är ST, samband SB, förläggning FL och samlingsplats SP. Byt raderna mot dina egna.

En `.gpx`- eller `.geojson`-fil i mappen ritas streckad på alla sidor, till exempel övningsområdets
gräns eller en marschväg.

## Säkerhet

Var en stab, ett förråd eller en drivmedelsplats ligger kan vara skyddsvärda uppgifter. rmink och en
vanlig platta är inte godkända system för sådana. Använd exemplet för öppna uppgifter, till exempel en
utbildningsdag, och fråga förbandets säkerhetsansvariga innan något annat läggs in.

Temat är märkt privat och startfilen kör över kabeln med `--utan-claude`: ingen bild av kartan går
till Claude, och arket läses bara på datorn. Skicka inte kartan eller ärendena genom reMarkables moln.

## Det som inte finns

Kartan vet inget om befälsordning, tider eller skeden: vem som ansvarar skrivs bredvid märket. Den
räknar inte förbrukning eller lager, och håller inte reda på vad som är åtgärdat. Vägar räknas till
fots, 80 meter i minuten, inte för fordon. Terräng utanför gator och stigar fungerar sämre.

## Kartan och första starten

Startfilen är för Mac och Linux och körs ur en klon av rmink. Första gången frågar den innan den
installerar rmink i klonen, i `.venv`. Mappen `rmink/Karta` måste finnas på plattan.

Kartan hämtas från Protomaps, gjord av OpenStreetMap-data, en gång. Deras server ser vilket område det
gäller, men inget av det du ritar. En egen kartfil (`.pmtiles`) i `exempel/karta/` används i stället,
och då hämtas inget. En annan plats väljer du med raderna `NAME`, `MITT` och `RADIE` överst i startfilen.
