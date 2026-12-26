# Karta: rita, fråga och få svaret på kartan

Status: byggd (modulen `rmink.karta`, CLI `rmink karta` och MCP-verktygen `read_karta` och
`answer_karta`), släppt i 2.33.0. Provat på en rm2 över kabeln med `--vakta`: streck, egen väg,
koder i handstil, val med ring, kryss, ruta och grader. Ärenden är inte provade på plattan än. Sverigekartan och en hämtad
detaljkarta är också provade. Pilar och utlagda platser är det inte, och inte heller rutten, de nya
lagren (skola, förskola, station, bibliotek) eller exemplen i `exempel/karta/`.

## Idé

En karta på plattan vet vilken mark varje sida visar. Ett streck på den är då ett avstånd, en väg
ritad längs gatorna en längd, och ett kryss en plats. rmink läser bläcket och räknar på gatunätet i
kartfilen.

## Master och ärende

- **Mastern** är kartan du ritar på, till exempel `Kungsholmen`. Den är bara till för frågan, och
  rmink ändrar den aldrig.
- **Ett ärende**, till exempel `Kungsholmen 03`, är fråga och svar i ett dokument: först sidorna du
  ritade på med ditt eget bläck, sedan svaret. Ett ärende ändras inte efteråt.
- **Du suddar själv.** Allt som ligger på mastern räknas, varje gång. rmink minns inte vad som har
  fått svar förut, så ett kryss som ligger kvar kommer med i nästa ärende också.
- Med `--vakta` görs ett nytt ärende när du har ritat något nytt. Att bara sudda ger inget ärende.
  När `--vakta` startas görs ett ärende av det som redan ligger på mastern.
- Det som inte gick att tolka får också ett ärende, med vad som var fel och vilka tecken som finns.

```bash
rmink --via usb karta ny Kungsholmen --kartdata kungsholmen.pmtiles --send
rmink --via usb karta ny Hemma --mitt 59.333,18.025 --send   # utan kartfil: kartan hämtas
rmink --via usb karta svara               # allt som är ritat på kartan, som ett ärende
rmink --via usb karta svara --vakta       # fortsätt titta på alla kartor, och svara på allt
rmink karta lista                         # kartorna och hur många ärenden de har, som JSON
```

## Det pennan gör

| På kartan | Svar |
|---|---|
| Rakt streck mellan två punkter | Fågelvägen och två vägar längs gatorna |
| En ritad väg | Vägen lagd på närmaste gator, och dess längd |
| Kryss, ruta eller pil | En post med nummer, närmaste adress och det som står bredvid |
| Ring runt ett förslag, i ärendet | Valet, som `--vakta` och `read_karta` läser i det senaste ärendet |

I legenden under varje karta skriver du vad dina egna koder betyder, till exempel Hem på raden A1.
Sedan räcker A1 på kartan. Koden gäller på alla sidor så länge raden står kvar på någon av dem. `!`, `!!` och `!!!` bredvid
en symbol är vid behov, viktigt och akut.

Svaret på symboler är en karta med allt som är utmärkt i ärendet, med nummer på sina platser och en
lista under, det mest brådskande först. Numren börjar på 1 i varje ärende.

## Utlagda platser

Temat `trygghet` lägger ut skyddsrum, sjukvård, apotek, matbutiker, dricksvatten, polis och
brandstationer. De flesta syns först på delarna och närbilderna. Siffran vid ett skyddsrum är antalet
platser, och ett tomt märke är tillfälligt begränsat.

- Ett kryss, en ruta eller en pil får en egen sida i svaret: vägen till de två närmaste skyddsrummen
  som inte är begränsade, och avståndet till fots till det närmaste av varje annat slag.
- Ett streck får en rad om skyddsrummet närmast varje ände.
- Bara platser inom 2,5 km räknas, och bara de som ligger inom kartfilen.

Skyddsrummen kommer från registret hos Myndigheten för civilt försvar (MCF) och hämtas för kartans
område varje gång en karta görs. MCF:s server ser alltså vilket område det gäller. Utan nät används de
som hämtades förut. `RMINK_SKYDDSRUM_SOURCE` pekar ut en annan tjänst eller en GeoJSON-fil. Resten
ligger redan i kartfilen, är inlagt av frivilliga i OpenStreetMap och har luckor.

Skyddsrummen är låsta i fredstid, och registret kan avvika från verkligheten. Uppgifterna är öppna
data utan villkor för användningen, enligt MCF:s
[beskrivning på geodata.se](https://www.geodata.se/geodataportalen/inspire/swe/csw?request=GetRecordById&service=CSW&version=2.0.2&elementSetName=full&id=6341813c-bfa3-45df-8234-13cf583bf533&outputSchema=csw:IsoRecord)
(läst 2026-12-26). Kartor med dem får alltså publiceras och säljas. Kartan anger ändå MCF och datum.

Ett eget tema väljer med `lager`, till exempel `lager = ["skyddsrum", "apotek"]`.

## Egna platser ur Excel

```bash
rmink karta platser --mall   # lägger en mall i mappen och visar vad som lästes
```

Alla `.xlsx` och `.csv` i mappen läses varje gång en karta görs eller får ett svar. Mappen är
`~/.config/rmink/karta/platser`, eller den som `RMINK_EGNA_PLATSER` pekar ut.

- **Plats:** `Lat` och `Lon`, `N` och `E` (SWEREF 99 TM), eller `Adress` och `Ort`. Adresser slås upp
  i kartfilen. Den har inte alla hus, så koordinater är säkrare. Det som inte hittas skrivs ut.
- **Slag:** till exempel Brunn. Skyddsrum, Sjukvård, Apotek, Mat, Vatten, Polis, Brandstation, Skola,
  Förskola, Station och Bibliotek
  läggs ihop med de publika. Andra slag får en egen bokstav, eller den i kolumnen `Tecken`: en
  eller två bokstäver, till exempel SM för start och mål. Ge platsen samma bokstav som dess kod i
  temat (V för V1 Vätska), så står inte två olika för samma sak.
- **Övrigt:** `Namn`, `Antal` och `Öppet`. Det som är stängt ritas tomt och räknas inte som närmast.

Kolumnerna känns igen på rubriken, i valfri ordning. En ändring i arket gäller i nästa ärende. På en
karta som redan ligger på plattan syns nya platser först när den görs om.

**Egna sträckor:** en `.gpx`-fil (spår eller rutt) eller en `.geojson`-fil (linjer) i samma mapp ritas
streckad på översikten, delarna och närbilderna, till exempel banan för ett lopp. Namnet och längden
står under kartan. Sträckan ritas när kartan görs: en ändrad fil syns först när kartan görs om. Den
ritas inte i ärendena, och inget räknas mot den.

**En lista att börja från:** när en ring hämtar en karta i ett tema med `lager` skrivs en Excel-fil med
kartans namn i mappen. Den har skolor, bibliotek, kyrkor, idrott, toaletter, närbutiker, drivmedel,
stationer och färjelägen ur OpenStreetMap. Platser som redan står i ett annat ark tas inte med. Listan
skrivs en gång och ändras aldrig av rmink. Tar du bort den kommer den inte tillbaka.

**Vad som lämnar datorn:** arken skickas aldrig. När Claude läser handstil på en karta med egna
platser täcks kartan och raderna närmast under den, så bilden visar bara det ritade, teckenförklaringen
och sidans rubrik. MCP-verktyget `answer_karta` utelämnar dem också. På plattan syns de, och
plattans egen molnsynk gäller som för andra dokument.

## Från Sverige till gatan

```bash
rmink --via usb karta sverige --tema trygghet --send
rmink --via usb karta svara --vakta
```

Den första sidan visar hela landet. Varje tryck på ett nummer går närmare: cirka 530, 180 och 60 km
breda sidor. Där det finns en stad går det vidare till cirka 20 km, och i de största till cirka 7 km, med
stadsdelarnas namn. Fliken Städer går direkt till en stad. Där det är minst två nummer ned hämtar en ring en detaljkarta: 4 x 4 km med gator och
adresser, med ringen som mitt. Den läggs i `rmink/Karta`, i det tema Sverigekartan fick, och
`--vakta` svarar på den också. Ett streck på Sverigekartan är fågelvägen.

- En ring nära mitten av en karta som redan är gjord hämtar inget nytt. Är kartan borttagen från
  plattan läggs den dit igen.
- En ring som ligger kvar hämtar ingen ny karta så länge den förra finns. Sudda den innan du tar
  bort en karta du inte vill ha.
- Utan nät väntar ringen, och kartan hämtas när nätet är tillbaka.
- Det som har hämtats ligger kvar på datorn, i `~/.config/rmink/karta/data`, och fungerar utan nät.
- Kartdatan kommer från Protomaps dagliga världskarta. Bara de delar som behövs hämtas, men
  Protomaps server ser vilket område det gäller. `RMINK_MAP_SOURCE` pekar ut en egen världskarta,
  som adress eller fil.

## Var det ligger på plattan

Kartor och ärenden ligger i `rmink/Karta`. Över kabeln kan rmink inte skapa mappen; gör det på plattan
först. En karta direkt i `rmink` hittas också, och ärendena läggs i `rmink/Karta`.

## Teman

Formerna är desamma på alla kartor, eftersom de läses på formen. Ett tema säger vad de betyder, och
vilka koder som står färdiga i legenden.

```bash
rmink --via usb karta ny "Trygghet Kungsholmen" --kartdata kungsholmen.pmtiles --tema trygghet --send
rmink karta ny Bygget --kartdata stan.pmtiles --tema bygg.toml      # ett eget tema
```

| Tema | Kryss | Ruta | Pil | Färdiga koder |
|---|---|---|---|---|
| `allman` | Incident | Önskemål | Flytta | |
| `trygghet` | Otryggt | Behov | Flytta | V1 Vatten, M1 Mat, S1 Sjukvård, E1 El |
| `laget` | Objekt | Jämför | Flytta | |
| `hemtjanst` | Besök | Utgångspunkt | Flytta | D1 Dubbelbemanning, N1 Nyckel, M1 Medicin, L1 Lyft |

Ett eget tema är en TOML-fil. Utgå från `src/rmink/karta/data/trygghet.toml`. Legenden har fyra
rader för koder, med två färdiga koder eller en egen på varje. Temat följer med i kartan, så filen
behövs bara när kartan görs.

Ett tema kan också ha:

- `lager`: platser som läggs ut och söks nära det du märker ut. Välj bland skyddsrum, sjukvard, apotek,
  mat, vatten, polis, brand, skola, forskola, station och bibliotek. Sidan "Nära" visar dem i temats
  ordning, med vägen till det första utritad.
- `rutt = true`: kryssen i ett ärende är besök. Ärendets första sida är "Dagens rutt": från rutan, om
  det finns en, till alla kryss i den ordning som ger kortast väg till fots, med meter och minuter per
  sträcka och summan. Numren på kartan följer den ordningen. Står det en siffra vid varje kryss visas
  också hur mycket längre den ordningen är.
- `privat = true`: ingen bild av kartan skickas till Claude, vem som än vaktar den, och MCP-verktygen
  lämnar inte ut platserna. Handstilen läses då inte.

## Tillämpningar

Fem exempel ligger i `exempel/karta/`, vart och ett med en startfil att dubbelklicka på och en
`LÄS MIG.md`. Allt i dem är påhittat och ligger på Kungsholmen. Startfilerna är för Mac och Linux och
körs ur en klon av rmink: de installerar rmink i klonen första gången, efter en fråga, och hämtar kartan.
En annan plats väljs med tre rader överst i startfilen.

| Mapp | Tema | Det man ritar | Svaret |
|---|---|---|---|
| `forvaltning` | eget, i mappen | Kryss = fel, ruta = åtgärd | Felanmälningar med adress, brådskande först |
| `evenemang` | eget, i mappen | Banan, och poster för vätska och sjukvård | Banans längd, och närmaste sjukvård per post |
| `laget` | `laget` | Ett kryss på bostaden | Gångavstånd till skola, förskola, station, mat, apotek, bibliotek |
| `hemtjanst` | `hemtjanst` | En ruta där dagen börjar, ett kryss per besök | Dagens rutt med gångtid per sträcka |
| `hemvarn` | eget, i mappen, privat | Kryss = enhet, ruta = behov, pil = förflyttning | Lägesbild med behoven först, och närmaste resurs ur arket |

De två första och `hemvarn` har också ett Excel-ark med egna platser. `exempel/karta/bygg.py` skriver om mapparna.

## Vad som läses var

Formerna, platserna och vägarna räknas ut på datorn. Handstilen läses av Claude när
`ANTHROPIC_API_KEY` är satt och `rmink[rounds]` är installerat: då skickas en bild av varje sida
med nya symboler dit. Med `--utan-claude`, eller utan nyckel, kommer svaret ändå, och punkterna
heter A och B. Genom MCP läser Claude bilderna i samtalet, utan nyckel.

## Plattan som somnar

Över kabeln svarar plattan inte när den sover. Varje steg provas fem gånger, och `--vakta` säger
till en gång och fortsätter sedan tills plattan är tillbaka. Somnar den innan ärendet
har kommit fram görs det om. `--vakta` svarar när kartan ser likadan ut två gånger i rad, så att du
hinner rita klart.

## Kartfilen

En PMTiles-fil (version 3, gzip) med Protomaps grundkarta, gjord av OpenStreetMap-data. Den ligger
på datorn. Med `--kartdata` ritar `karta ny` av en fil du har. Utan den hämtas kartan runt `--mitt` en
gång från Protomaps, högst 5 km från mitten till kanten. `karta sverige`, ringarna på den och
skyddsrummen hämtas också. Kartans mitt och storlek är kartfilens, om inte `--mitt` och
`--radie` säger annat. Var filen ligger och hur många ärenden kartan har haft sparas i
`~/.config/rmink/karta/<namn>.json`.

## Kända gränser

- Vägarna gäller till fots, 80 meter i minuten. Trappor, trafikljus och avstängningar räknas inte.
- En rutt slutar vid sista besöket och går inte tillbaka. Upp till åtta platser provas alla ordningar;
  med fler är ordningen bra men inte säkert den kortaste. Tider för besöken räknas inte.
- Skolor, förskolor, stationer och bibliotek kommer ur OpenStreetMap och har luckor. Rader i ett eget
  ark med de slagen läggs ihop med de publika, och syns då först på delarna, inte på översikten.
- Broar och tunnlar möter andra gator bara i sina ändar.
- En karta som tas bort på plattan vaktas inte längre. Kommer den tillbaka
  fortsätter numren på ärendena.
- En ring betyder alltid ett val: den väljer väg på ett svar och hämtar en karta på Sverigekartan.
  Storleken betyder inget. På en detaljkarta räknas en ring som en ruta, eftersom en snabbt ritad ruta
  kan se ut så. Kartor från tiden då ringen var en symbol fungerar som förut.
- En ruta kan ritas i ett till fyra streck.
- Ett kryss ska vara ungefär en halv till en centimeter. En ring kan vara ned till 3 mm;
  en så liten kan förväxlas med ett O, och då avgör Claude.
- Adressen är "nära". Kartfilen har husnummer men inte deras gator, så numret får gatan det står
  vid. Hörnhus där det är oklart hoppas över. På Kungsholmen stämde jämna och udda sidor för cirka 95 %.
- Bara det senaste ärendet läses efter val.
- rmink kan inte sudda på plattan; över kabeln går det bara att lägga dit nya dokument.
- `move` är för smal för sidorna.

## Inte byggt

- En samlad karta över alla ärenden.
- Röst från telefonen som kommentar på en symbol.
- Hjärtstartare: registret kräver en nyckel och tillåter inte kommersiell användning.
- Trygghetspunkter: det finns ingen samlad nationell källa.
