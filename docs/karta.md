# Karta: rita, fråga och få svaret på kartan

Status: byggd (modulen `rmink.karta`, CLI `rmink karta` och MCP-verktygen `read_karta` och
`answer_karta`). Inte släppt än. Provat på en rm2 över kabeln med `--vakta`: streck, egen väg,
koder i handstil, val med ring, kryss och grader. Den samlade kartan och pilar är inte provade på en
platta.

## Idé

En karta på plattan vet vilken mark varje sida visar. Ett streck på den är då ett avstånd, en väg
ritad längs gatorna en längd, och ett kryss en plats. rmink läser det nya bläcket, räknar på
gatunätet i kartfilen och lägger svaret på plattan som en egen karta. Kartan du ritar på skrivs
aldrig över.

```bash
rmink --via usb karta ny Kungsholmen --kartdata kungsholmen.pmtiles --send
rmink --via usb karta svara               # det som är nytt sedan sist
rmink --via usb karta svara --vakta       # fortsätt titta på alla kartor, och svara på allt
rmink karta lista                         # utmärkta platser, koder och val som JSON
```

## Det pennan gör

| På kartan | Svar |
|---|---|
| Rakt streck mellan två punkter | Fågelvägen och två vägar längs gatorna |
| En ritad väg | Vägen lagd på närmaste gator, och dess längd |
| Kryss, ring eller pil | En post med nummer, närmaste adress och det som står bredvid |
| Ring runt ett förslag, på svaret | Valet, sparat i `rmink karta lista` |

I legenden under varje karta skriver du vad dina egna koder betyder, till exempel Hem på raden A1.
Sedan räcker A1 på kartan. En kod som lästs en gång gäller hela kartan. `!`, `!!` och `!!!` bredvid
en symbol är vid behov, viktigt och akut.

Svaret på symboler är en samlad karta: allt som är utmärkt hittills, med nummer på sina platser och
en lista under. Svart nummer är nytt sedan sist, och det nya står först, sedan det mest brådskande.
En symbol behåller sitt nummer. Suddas den på kartan försvinner den ur nästa svar, men står kvar i
`rmink karta lista` som borttagen. Koordinaterna finns där också.

## Var det ligger på plattan

Kartor och svar ligger i `rmink/Karta`. Över kabeln kan rmink inte skapa mappen; gör det på plattan
först. En karta direkt i `rmink` hittas också, och svaren på den läggs i `rmink/Karta`.

## Teman

Formerna är desamma på alla kartor, eftersom de läses på formen. Ett tema säger vad de betyder, och
vilka koder som står färdiga i legenden.

```bash
rmink --via usb karta ny "Trygghet Kungsholmen" --kartdata kungsholmen.pmtiles --tema trygghet --send
rmink karta ny Bygget --kartdata stan.pmtiles --tema bygg.toml      # ett eget tema
```

| Tema | Kryss | Ring | Pil | Färdiga koder |
|---|---|---|---|---|
| `allman` | Incident | Önskemål | Flytta | |
| `trygghet` | Otryggt | Behov | Flytta | V1 Vatten, M1 Mat, S1 Sjukvård, E1 El |

Ett eget tema är en TOML-fil. Utgå från `src/rmink/karta/data/trygghet.toml`. Legenden har fyra
rader för koder, med två färdiga koder eller en egen på varje. Temat följer med i kartan, så filen
behövs bara när kartan görs.

## Vad som läses var

Formerna, platserna och vägarna räknas ut på datorn. Handstilen läses av Claude när
`ANTHROPIC_API_KEY` är satt och `rmink[rounds]` är installerat: då skickas en bild av varje sida
med nya symboler dit. Med `--utan-claude`, eller utan nyckel, kommer svaret ändå, och punkterna
heter A och B. Genom MCP läser Claude bilderna i samtalet, utan nyckel.

## Plattan som somnar

Över kabeln svarar plattan inte när den sover. Varje steg provas fem gånger, och `--vakta` säger
till en gång och fortsätter sedan tills plattan är tillbaka. Bläck räknas som besvarat först när
svaret har kommit fram. `--vakta` svarar när kartan ser likadan ut två gånger i rad, så att du
hinner rita klart.

## Kartfilen

En PMTiles-fil (version 3, gzip) med Protomaps grundkarta, gjord av OpenStreetMap-data. Den ligger
på datorn och hämtas aldrig av rmink. Kartans mitt och storlek är kartfilens, om inte `--mitt` och
`--radie` säger annat. Var filen ligger och vad som är besvarat sparas i
`~/.config/rmink/karta/<namn>.json`.

## Kända gränser

- Vägarna gäller till fots, 80 meter i minuten. Trappor, trafikljus och avstängningar räknas inte.
- Broar och tunnlar möter andra gator bara i sina ändar.
- Ett kryss ska vara ungefär en halv till en centimeter. En ring kan vara ned till 3 mm;
  en så liten kan förväxlas med ett O, och då avgör Claude.
- Adressen är "nära". Kartfilen har husnummer men inte deras gator, så numret får gatan det står
  vid. Hörnhus där det är oklart hoppas över. På Kungsholmen stämde jämna och udda sidor för cirka 95 %.
- Det som skrivs vid en symbol efter att den har fått svar läses inte. Sudda och rita om symbolen.
- Bara svaret som skickades sist läses efter val.
- `move` är för smal för sidorna.

## Inte byggt

- Röst från telefonen som kommentar på en symbol.
- Andra datakällor på kartan, och egna platser utlagda från början.
