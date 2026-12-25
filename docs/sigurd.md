# Sigurd: en arkitekturmodell som länkad pärm

Status: första delen är byggd (modulen `rmink.sigurd`, CLI `rmink sigurd ny` och MCP-verktyget
`create_sigurd_binder`): modellen blir en pärm att läsa och bläddra i. Släppt i 2.32.0. Inget är
provat på en platta. Att markera i pärmen med pennan och få ändringarna tillbaka till Sigurd är
inte byggt; se "Inte byggt" längst ner.

## Idé

[Sigurd](https://app.eaops.se/) håller en arkitekturmodell som noder och relationer, med egna
typer, fält, taggar, status och sparade vyer. Modellen sparas från Sigurd som en JSON-fil (⌘S).
rmink läser den filen och gör en PDF i plattans sidformat där allt leder vidare till sitt
sammanhang: en nod i en vy leder till nodens sida, en relation på nodens sida leder till noden i
andra änden, och därifrån vidare.

```bash
rmink sigurd ny modell.json -o parm.pdf                    # titta på datorn
rmink --via usb sigurd ny modell.json --send               # till rmink/Sigurd/<modell>/ på plattan
rmink --via folder:~/Sync/rmink sigurd ny modell.json --send --name "Kund A"
```

Utan `--output` heter filen `<modell> r01.rmdoc`. Med `--send` får pärmen nästa varvnummer efter
det nyaste i mappen, och äldre pärmar flyttas till `Tidigare` där vägen kan flytta. Över kabeln
måste mappen `rmink/Sigurd/<modell>` finnas på plattan först.

## Filen

Båda formerna av Sigurd-JSON version 8 läses: den kompakta som Sigurd själv sparar (typer och
relationstyper som listor, noder och relationer med korta nycklar och index) och den utförliga
som filer gjorda utanför Sigurd ofta har. En relation utan typ behåller det. En relation som
pekar på en nod som inte finns tas inte med, och det sägs på Start.

## Sidorna

Sidorna ligger i den ordning ett svep framåt tar dem.

| Sida | Visar | Leder till |
|---|---|---|
| Start | Titel, antal noder, relationer, typer och vyer, de största typerna, hur sidorna läses | Varje del |
| Vyer | Vyerna i namnordning med antal noder | Vyn |
| En vy | Vyn som bild: noder som rutor, relationer som linjer med pil | Nodens sida |
| Typer | Varje typ med mönster, kod och antal | Typens lista |
| Relationstyper | Varje relationstyp med de vanligaste paren av typer den binder ihop | Typernas listor |
| En typ | Typens noder med status och antal relationer ut och in | Nodens sida |
| En nod | Typ, status, K/R/T, taggar, sammanhang, beskrivning, kommentar, fält, relationer ut och in, vyer den finns i | Andra noder, typen, taggen, statusen, vyn |
| A–Ö | Alla noder efter namn, i två spalter | Nodens sida |
| Taggar | Varje tagg med beskrivning och antal, och en lista per tagg | Nodens sida |
| Status | Varje status med antal, och en lista per status | Nodens sida |

En nods sida börjar med bilden Sammanhang: noden i mitten, de noder som har en relation in till
den till vänster och de den har en relation ut till till höger, högst sex på var sida. Under den
står varje relation som en rad, grupperad efter relationstyp. Långa beskrivningar och många
relationer går vidare på fler sidor.

### Vyer

- En vy som är ritad för hand i Sigurd behåller sin form. Lägena skalas så att rutorna precis inte
  ligger på varandra, och tomma sträckor i vyn tas bort.
- En vy som Sigurd ritar själv varje gång (force, dagre) har inga sparade lägen. rmink lägger
  noderna i lager efter relationerna, uppifrån och ned, högst fyra i bredd. Det står på sidan.
- En hierarkivy visas som en lista längs sin kedja av typer: varje nod av den första typen med
  dem av nästa typ under sig.
- En vy som är större än sidan får en översikt med delarna numrerade och en sida per del. Delarna
  överlappar med en ruta, så varje nod är hel på någon av dem. Nere till höger på en del står
  delarna som ett litet rutnät att gå i sidled med.
- Relationernas namn skrivs ut i bilden när vyn har högst 15 relationer.
- Vilka noder en filtervy visar räknas ut ur vyns regler: typer, relationstyper och status som är
  av, dolda noder, valda taggar, fältvärden som är av och "dölj noder utan relationer". Urval på
  K/R/T är inte med; då står det på vyns sida.

### Gråtoner i stället för färg

En typ har ett mönster (vit, ljusgrå, streckad, grå, mörk, med tunn, tjock eller streckad kant)
och en kod på två bokstäver. Mönstret står i nodrutans vänsterkant. En status är ett märke: fylld
prick för röd, halvfylld för gul, ring för grön och streckad ring för planerad, med modellens
egna namn på statusarna.

## Navigering

Längs toppen: bakåt och framåt bland sidor av samma slag, sidans titel och en knapp upp till
listan sidan hör till. Nedför högerkanten: en flik per del (Start, Vyer, Typer, A–Ö, Taggar,
Status); delar som modellen inte har får ingen flik. Plattans innehållspanel listar delarna, och
under dem vyerna och typerna.

## Dataskydd

En modell är ofta en kunds. Pärmen skickas över kabeln (`--via usb`) eller till en mapp
(`--via folder:SÖKVÄG`). Till reMarkables moln går den bara med `--moln`; utan flaggan vägrar
rmink, även när molnet är den väg som annars används. Webbappen tar inte emot modeller.

## Id:n

PDF:en bär `rmink.sigurd.json`: källfilens namn och sha256, en hash av varje nod och relation som
de såg ut när pärmen byggdes (läget i vyn räknas inte), och layouten: sidorna med nycklar
(`nod/<id>`, `vy/<id>`, `typ/<namn>`), var på varje sida det finns länkar, och vilka noder och
relationer som står var. Det är vad en läsning av pennmarkeringar kommer att utgå från.

## Mått

Byggt på en dator ur sparade modeller, för rm2:

| Modell | Noder | Relationer | Vyer | Sidor | Storlek | Tid |
|---|---|---|---|---|---|---|
| Finansinspektionen | 152 | 149 | 2 | 182 | 0,7 MB | 1 s |
| Beredskapsmodell | 144 | 468 | 31 | 422 | 2,0 MB | 3 s |
| OSINT-lägesbild | 356 | 624 | 22 | 701 | 4,1 MB | 7 s |
| Kommun-demo | 582 | 1 133 | 14 | 895 | 5,1 MB | 8 s |
| EIRA 7.0.0 | 661 | 1 154 | 25 | 2 015 | 9,0 MB | 18 s |

## Inte byggt

- Pennan: kryss för status och "stämmer / ändra / ta bort", skrivfält för tomma fält, rader för
  nya noder och relationer, och att rita nya rutor och pilar i en vy.
- Ändringsfilen till Sigurd (en del-JSON att läsa in med Öppna › Slå ihop) och listan över
  föreslagna ändringar. Hur Slå ihop beter sig med en delfil är inte utrett.
- Kvittosidan och nästa varv byggt ur en nyare sparning.
- Vyns färgfält (`colorField`), relationers egna fält och Sigurds tillstånd visas inte.
- Tecken utanför Latin-1 skrivs som "?"; pilar och tankstreck skrivs om.

## Inte provat på platta

Allt. Särskilt: hur lång tid en pärm på 900 eller 2 000 sidor tar att öppna och bläddra i, om
innehållspanelen visar två nivåer, om text i 7 pt i nodrutorna går att läsa, om mönstren och
statusmärkena går att skilja åt, och om en platta annan än rm2 visar sidorna rätt.
