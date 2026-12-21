# Evenemang: planera ett lopp på kartan

Ett exempel på en tillämpning av `rmink karta`. Loppet och dess stationer är påhittade.

## Så används den

1. Dubbelklicka på `Starta evenemang.command` med plattan i kabeln. Första gången läggs kartan
   "Lopp Kungsholmen" i `rmink/Karta`.
2. Rita på kartan:
   - **Banan** som en väg längs gatorna. Svaret är banans längd, lagd på närmaste gator.
   - **Kryss** för en post, **ruta** där något saknas, **pil** för något som ska flyttas.
   - Koder: V1 Vätska, F1 Funktionär, S1 Sjukvård, T1 Toalett. `!!!` är det som måste lösas.
3. Varje kryss, ruta och pil får en egen sida med gångavståndet till närmaste sjukvård, vätska och
   toalett. Sjukvårdstälten i arket räknas ihop med vårdcentraler och sjukhus ur kartan.
4. Ett streck mellan två punkter ger fågelvägen och två vägar längs gatorna.

## Arket

`Lopp.xlsx` har start och mål, vätskestationer, sjukvårdstält och toaletter. Byt raderna mot dina egna.
Arket läses på datorn och skickas aldrig någonstans.

## Det som inte finns

Banan räknas som en gångväg: 80 meter i minuten, inga höjdmeter. Avstängningar för trafiken och ytor
räknas inte.
