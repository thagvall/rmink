# Karta: rita, fråga och få svaret på kartan

Status: byggd (modulen `rmink.karta`, CLI `rmink karta` och MCP-verktygen `read_karta` och
`answer_karta`). Inte släppt än. Ett första prov med pennan är gjort på en rm2 över kabeln, med
steg gjorda för hand; kommandona själva är ännu inte körda mot en platta.

## Idé

En karta på plattan vet vilken mark varje sida visar. Ett streck på den är då ett avstånd, en väg
ritad längs gatorna en längd, och ett kryss en plats. rmink läser det nya bläcket, räknar på
gatunätet i kartfilen och lägger svaret på plattan som en egen karta. Kartan du ritar på skrivs
aldrig över.

```bash
rmink --via usb karta ny Kungsholmen --kartdata kungsholmen.pmtiles --send
rmink --via usb karta svara               # det som är nytt sedan sist
rmink --via usb karta svara --vakta       # fortsätt titta, och svara på allt som ritas
rmink karta lista                         # utmärkta platser, koder och val som JSON
```

## Det pennan gör

| På kartan | Svar |
|---|---|
| Rakt streck mellan två punkter | Fågelvägen och två vägar längs gatorna |
| En ritad väg | Vägen lagd på närmaste gator, och dess längd |
| Kryss, ring eller pil | En post med plats, närmaste gata och det som står bredvid |
| Ring runt ett förslag, på svaret | Valet, sparat i `rmink karta lista` |

I legenden under varje karta skriver du vad dina egna koder betyder, till exempel Hem på raden A1.
Sedan räcker A1 på kartan. En kod som lästs en gång gäller hela kartan. `!`, `!!` och `!!!` bredvid
en symbol är vid behov, viktigt och akut.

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
- Ett kryss ska vara ungefär en halv till en centimeter. En ring mindre än en bokstav läses som text.
- Bara svaret som skickades sist läses efter val.
- `move` är för smal för sidorna.

## Inte byggt

- Röst från telefonen som kommentar på en symbol.
- Andra datakällor på kartan, och egna platser utlagda från början.
