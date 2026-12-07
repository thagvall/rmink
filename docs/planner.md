# Kalender: boka och bocka av med pennan

Status: byggt i 2.28.0 (modulen `rmink.planner`, CLI `rmink planner` och MCP). Provat på en
rm2 över USB (2026-12-04): handskrift på timrader, längdstreck, kryss i ruta, de höga raderna
och "Hela dagen" lästes som de skrevs. Inte provat på platta: strykning, veckans rad "Ny:" och
dagens ramar med status (byggda 2026-12-05).

## Idé

Ett dokument med en sida per år, månad, vecka och dag, länkade till varandra. Bokningar skrivs
för hand på dagens timrader och blir text i nästa varv. Uppgifter har en ruta att kryssa när
de är klara. Allt utom handstilen läses utan AI.

```bash
rmink planner selftest                                   # ritar bläck och läser tillbaka
rmink --via usb planner new --from 2026-12 --to 2027-02 --send
rmink --via usb planner read -o las/                     # kryss, längder, bilder av det skrivna
rmink --via usb planner read -o las/ --texts texter.json --send   # nästa varv
```

`--via usb`, `cloud` eller `folder:MAPP` väljer vägen och får stå före eller efter `planner`.
Över kabeln måste mappen `rmink/Kalender` finnas på plattan först.

## Sidorna

Sidorna ligger i den ordning ett svep framåt ska ta dem: åren, månaderna, och sedan vecka för
vecka med veckans dagar efter veckosidan. December 2026 till februari 2027 blir 108 sidor.

| Sida | Visar | Går att skriva i |
|---|---|---|
| År | tolv små månader; en prick under dagar med bokningar | nej |
| Månad | veckonummer och en ruta per dag med upp till fyra bokningar | nej |
| Vecka | sju dagrader med dagens bokningar och antal klara uppgifter | en rad "Ny:" per dag, sex uppgifter för veckan |
| Dag | "Hela dagen", en hög rad för 00–07, timraderna 07.00–19.00 och en hög rad för 20–24 | varje rad, och sex uppgifter |

### Dagens timmar

Timraderna är delade. Till vänster står bokningarna som ramar med rundade hörn, lika höga som
de är långa. De som ligger samtidigt delar på bredden och står sida vid sida. Till höger är
raden alltid fri att skriva på, också när timmen redan har bokningar. Mellan dem ligger den
smala kolumnen för längdstreck.

| Status | Ram | Kant till vänster | Som textrad (vecka, månad, höga rader) |
|---|---|---|---|
| Bekräftad | hel linje | fylld | texten som den är |
| Preliminär | streckad linje, med en ruta att kryssa | rastrerad | "?" före texten |
| Tackat nej | tunn grå linje, överstruken text, med en ruta | ingen | grå och överstruken på dagen; visas inte i vecka och månad |

Det som skrivs för hand är bekräftat om inte texten börjar med ett frågetecken.

Röda dagar och söndagar är tonade i månadsvyn och feta i årsvyn, och helgdagens namn står på
dagen.

## Navigering

Varje sida har samma två platser att hoppa från. De håller sig fria från plattans verktygsfält
till vänster och stängknappen uppe till höger.

- **Överst:** pil bakåt och framåt bland sidor av samma sort, rubriken, och knappar uppåt:
  Vecka, Månad, År.
- **Högerkanten:** flikar för grannarna (dagens vecka, veckans månad), sedan månaderna, åren
  och dagen då varvet gjordes, som hopp till "nu". Sidan man står på är mörk.

Ett tryck med pennan på en knapp lämnar en prick. Bläck på knapparna, och prickar under 4 pt
var som helst, räknas som tryck och läses inte.

## Det pennan gör

| Pennan gör | Blir |
|---|---|
| Skriver på en timrad | en bokning den timmen, en timme lång, också bredvid dem som redan finns; börjar texten med en tid ("17.00-18.30 Middag") gäller den |
| Börjar texten med "?" ("? Kundmöte") | bokningen är preliminär |
| Kryssar rutan i en bokningsram | bokningen är bekräftad |
| Drar ett streck nedåt i den smala kolumnen mellan ramarna och skrivraden | start och slut, rundat till halvtimmar, för det som skrivs på raden där strecket börjar (står både start och slut i texten går de före strecket; står bara starten gäller den, och strecket ger slutet); skrivs inget där gäller det timmens enda bokning |
| Skriver på "Hela dagen" | en bokning utan tid, som i nästa varv också visas som ett lodrätt streck förbi alla klockslag; börjar texten med ett klockslag gäller det |
| Skriver på raden 00–07 eller 20–24 | en bokning i den delen av dygnet; börjar texten med ett klockslag ("06.10 Flyg") gäller det |
| Skriver på veckans rad "Ny:" | en bokning den dagen; "15 Tandläkare" eller "15-16.30 Tandläkare" ger tiden, flera skiljs med semikolon |
| Skriver på en uppgiftsrad | en uppgift |
| Kryssar uppgiftens ruta | klar; en ifylld ruta tar tillbaka krysset |
| Drar ett rakt streck genom en bokning | tackat nej; ett streck genom en som redan är tackad nej tar bort den |
| Drar ett rakt streck genom en uppgift | uppgiften tas bort |
| Skriver på en uppgiftsrad som redan har text | läggs till efter texten |

Otydligt ändrar inget och redovisas: två streck från samma timme, ett ensamt streck vid en
timme med flera bokningar, ett streck eller ett kryss
där det inte finns något att ändra, bläck i en ruta som inte går att tolka.

## Varv

Varje läsning ger nästa varv (r02, r03 …).

1. `planner read` läser kryss, längder, strykningar och bekräftelser och sparar en bild per sida med ny
   handskrift (`skrivet-2026-12-07.png`) och `lasning.json`, som listar platserna på sidan med
   id och etikett.
2. Någon läser bilderna och ger texterna per id: `{"2026-12-07/h09": "Möte Addcent"}`. En rad
   som fortsätter texten på raden ovanför får texten `"-"`: den är läst men ingen egen bokning. Över MCP
   gör värdmodellen det (`read_planner`, sedan `save_planner`).
3. `planner read --texts` skriver nästa varv och `kalender.json` med alla bokningar och
   uppgifter.

Bläcket följer med till nästa varv enligt en regel: det som blev tryck försvinner, allt annat
ligger kvar på sin sida. Handskrift som ingen läste, ett streck utan bokning och anteckningar
utanför raderna är alltså fortfarande bläck.

Där vägen kan flytta (moln, mapp) läggs äldre varv i `rmink/Kalender/Tidigare`. Över kabeln går
det inte: kommandot säger vilka varv som ligger kvar att ta bort på plattan.

## Hämta från en annan kalender

`planner read --events FIL` tar in en annan kalenders bokningar i samma varv som läsningen. Det
går åt ett håll: inget skrivs tillbaka till den andra kalendern.

```json
{"source": "google", "from": "2026-12-07", "to": "2026-12-20",
 "events": [{"id": "abc", "start": "2026-12-07T09:30:00+01:00",
             "end": "2026-12-07T10:30:00+01:00", "text": "STD UP", "status": "tentative"}]}
```

- `start` och `slut` är en tid eller, för en hel dag, ett datum. Tider räknas om till svensk tid.
  Flera hela dagar blir en bokning per dag.
- `status` är `confirmed`, `tentative` eller `declined`. Google Kalenders egna händelser tas som
  de är (`summary`, `start.dateTime`, ditt svar bland `attendees`): accepterad är bekräftad,
  obesvarad och kanske är preliminär.
- En händelse som hämtats förut känns igen på sitt id och ändras där den står. Med `from` och
  `to` tas en bokning från samma källa bort om den inte längre finns bland händelserna de dagarna.
- Det som skrivits på plattan rörs aldrig. Den andra kalendern vinner över sina egna bokningar:
  en hämtad bokning som strukits på plattan kommer tillbaka vid nästa hämtning om den finns kvar där.

Över MCP ger värdmodellen händelserna till `save_planner(events=...)`.

## Lämna till en annan kalender

rmink pratar inte själv med någon kalender, så det går i två steg.

1. Varje läsning skriver `till_kalender.json`: de bokningar som skrivits på plattan och som ingen
   kalender har än, med rubrik, start och slut. En preliminär har "?" först i rubriken; en som
   tackats nej till är inte med.
2. Någon skapar dem i kalendern (i en session med Google Kalender-kopplingen gör modellen det,
   när användaren bett om det) och kör läsningen igen med `--linked FIL`:
   `{"source": "google", "ids": {"b12": "<händelsens id>"}}`. Bokningen hör sedan till den
   kalendern, och nästa hämtning känner igen den i stället för att dubblera den.
   Kalenderns adress kan ligga efter: en nyskapad bokning som inte syns i hämtningen än
   ligger kvar, och tas bort först om den försvinner efter att ha synts där en gång.

Bara nya bokningar lämnas. Ändringar och strykningar på plattan skrivs inte till kalendern.

## Från mobilen: webbappens kalendersida

`/kalender` i webbappen gör ett varv utan dator. Sidan är bara för ägaren, bakom samma nyckel
som varven (`RMINK_ROUNDS_SECRET`), och finns när varven är påslagna.

1. **Läs plattan** hämtar senaste varvet ur `rmink/Kalender` genom reMarkable Cloud. Kryss,
   längder och strykningar läses som vanligt; handskriften läses av Claude
   (`rmink.planner.hand`), en fråga per sida med ny handskrift.
2. Sidan visar bilden av varje sida med det lästa i ett fält per plats. Rätta det som blev fel;
   ett tomt fält läses inte och bläcket ligger kvar.
3. **Spara och skicka** hämtar de andra kalendrarna, skriver nästa varv och skickar det till
   plattan.

De andra kalendrarna läses från sina iCal-adresser (`rmink.planner.ics`). I Google Kalender:
kalenderns inställningar, "Hemlig adress i iCal-format". De står i `RMINK_CALENDAR_ICAL` på
servern som `källa=adress`, flera åtskilda med mellanslag eller ny rad:

```
google=https://calendar.google.com/calendar/ical/.../basic.ics
google:x-bowlers=https://calendar.google.com/calendar/ical/.../basic.ics
```

En adress är en hemlighet: den som har den kan läsa kalendern. Den stannar på servern och
skickas aldrig till sidan. Återkommande händelser räknas ut för kalenderns period (dagliga,
veckovisa, månatliga och årliga regler, med undantag och flyttade tillfällen); en regel som inte
kan följas hoppas över och redovisas. Id:n blir desamma som Google Kalenders egna, så en bokning
som hämtats på ett sätt känns igen på det andra.

Kalendern går här genom reMarkable Cloud, och bilderna av det skrivna skickas till Anthropics
API. Inget skrivs till de andra kalendrarna från sidan.

## Id:n

En plats är sidans nyckel och platsen på sidan.

| Id | Plats |
|---|---|
| `2026-12-07/h09` | dagens rad 09.00 |
| `2026-12-07/hel` | dagens rad "Hela dagen" |
| `2026-12-07/tidig`, `2026-12-07/sen` | dagens rader 00–07 och 20–24 |
| `2026-12-07/t3`, `2026-12-07/t3/klar` | dagens tredje uppgift och dess ruta |
| `2026-W50/d3` | veckans rad "Ny:" för onsdagen |
| `2026-W50/u2` | veckans andra uppgift |

Kalendern med sin layout ligger inbäddad i PDF:en som `rmink.planner.json`, så en
anteckningsbok räcker för att läsa den.

## Inte byggt

- Att skriva ändringar och strykningar tillbaka till Google Kalender eller andra kalendrar.
  Nya bokningar lämnas, se ovan.
- Uppgifter som inte blev klara flyttas inte till nästa dag.
- Återkommande bokningar, halvtimmesrader och liggande sidor.
- Paper Pro Move: sidan är för smal och kommandot säger det.
