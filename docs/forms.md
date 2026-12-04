# Formulär: där märket sitter är svaret

Status: byggt i 2.28.0 (modulen `rmink.forms`, CLI `rmink form` och MCP). Metodkatalogen är provad
på en rm2 över USB (2026-12-03): stegskala, kryss och ring på skala och radar, 100 poäng, streck
till matrisen och tidslinje lästes som de ritades. Inte provat på platta: namn bredvid bokstaven,
ett helt kundvarv och ett märke på radarns lägsta nivå.

## Idé

Arbetsböcker läser kryss i rutor och handstil. Ett formulär läser också *läge*: var på en skala,
i en matris eller på en radaraxel ett märke sitter. Det gör plattan till ett intervjuunderlag:
konsulten och kunden sätter märken med pennan, och märkena blir tal för nuläge och önskat läge.

- **Kryss = nuläge. Ring = önskat läge.** Det fungerar på en rm2 som saknar färg. Ett ensamt
  kort streck tvärs över skalan räknas som ett kryss. En ring runt krysset betyder att läget
  redan är det önskade.
- **Inget AI behövs för märkena.** Bara handstil behöver någon som läser den.
- **Otydligt bläck ändrar inget** och redovisas, eftersom ett fel värde är värre än en fråga.

## Det pennan gör

| Pennan gör | Blir | Används i |
|---|---|---|
| Kryss i ruta (fylld ruta tar tillbaka) | val | kort, stegskala, ja/nej, betydelse/värde/tid, värmekarta, måste/bör/kan/inte nu, beläggning per kvartal |
| Kryss eller ring på en axel | tal | nuläge och önskat läge, jämfört med branschen, pengar, tid, resurser, radar |
| Kryss eller ring på ett trappsteg | steg | mognadstrappa |
| Flera kryss i en rad rutor | antal | fördela 100 poäng |
| Streck från en prick till en plats | två tal | värde mot insats |
| Streck från start till slut | två tal | tidshorisont |
| Skrift i ett fält | bild, sedan text | namn, roller, nyckeltal |

Skalor är linjära (1–5, procent), logaritmiska (pengar: mitt emellan 100 tkr och 1 Mkr är
ungefär 300 tkr) eller stegvisa (0, 3, 6, 12, 24, 36 månader med lika avstånd).

## Dokumenten

```
rmink/
  Konsult/
    Metodkatalogen r01      ingen kund: får gå vilken väg som helst
    Nordviken/              en kund: kabel eller mapp, aldrig molnet
      Nordviken r01         det tomma underlaget
      Nordviken r02         svaren som diagram, att bekräfta eller rätta
```

**Metodkatalogen** har en sida per sätt att fråga, med ett ifyllt exempel och en tom att prova.
Den är både uppslagsbok och provblad: fyll i med kända värden och läs tillbaka.

**Kundens underlag** har kundkort, kontaktkort, radar över områdena, jämförelse med branschens
referensvärden, frågor, kvalificering, nyckeltal, initiativ från A och för dem: betydelse, värde
och tid, 100 poäng att fördela, värde mot insats, tidshorisont, kostnad, nytta och resurser.

**Nya initiativ** tar nästa lediga bokstav (A–L). Namnet skrivs på initiativkortet eller på den
prickade linjen bredvid bokstaven på sidan där man råkar vara (100 poäng, tidshorisont), och
graderas på samma rad. Var det än skrevs blir det initiativets namn på alla sidor i nästa varv,
också på initiativkortet.

Sidorna växer med initiativen: ett tomt underlag har raderna A–D, och varje varv visar de
initiativ som har ett namn eller ett värde och två lediga bokstäver efter dem. Man kan alltså
lägga till ett initiativ, köra ett varv och gradera det på alla sidor i nästa.

**100 poäng fördelas om, de läggs inte på.** När det finns poäng visar sidan "Fördelningen i dag"
med kryssen ifyllda och under den "Ny fördelning" med samma rader tomma. Kryssar man något där
gäller den nya fördelningen för alla rader, och en rad som lämnas tom får noll. Lämnas den tom
står poängen kvar. Så kan ett nytt initiativ E få sin del av hundra utan att summan blir 110.

**Exemplen i katalogen** är bara att titta på: inget som ritas på dem läses.

**Branscher och nyckeltal** (`rmink form reference`) är ett uppslagsdokument ur ai-doctors
B-material: ett avsnitt per bransch med varje referensvärde på en skala, talen utskrivna och
källan under. Rader med bara en median visas med bara den. Inget på det läses, det har ingen kund,
och det skickas ändå aldrig via molnet eftersom det är material ur ai-doctor.

**Addcents metod** (`rmink form reference --part metod`) är ai-doctors metodfiler (A) som utdrag:
ett avsnitt per fil i ordningen gemensam metod, lösningsområden, diagnostik, bransch och
referenscase. Varje rubrik står med hur stycket under den börjar, och underrubrikerna som
punkter. Texten tas ur filerna som den är; inget skrivs om och inget sparas i rmink. Tabeller,
referenslistor och originalen i `_kallor` är inte med.

**Kunder** (`rmink form reference --part kunder`) är kundmapparna i ai-doctor (C): först kunderna
per bransch, sedan ett avsnitt per kund med bransch, klassning, lösningsområden, hur många filer
som finns per sort, hur många fält varje `svar_<omrade>.md` besvarar och har som luckor, och vilka
datum det finns läsningar från plattan. Inget ur kundernas material citeras och inga filnamn
visas. Av en kund klassad som personuppgift eller känslig, eller utan klassning, visas bara
bransch och klassning.

**Nästa varv** visar det som lästes: radarn med båda linjerna, sakerna utplacerade i matrisen,
staplarna på tidslinjen, och initiativens namn på sidorna där bara bokstaven stod. Ett nytt märke
på r02 ersätter värdet.

Formuläret följer med i anteckningsbokens PDF (`rmink.form.json`) med alla zoner och värden. En
anteckningsbok som kommer tillbaka kan därför läsas utan att något är sparat på datorn.

## Kommandon

```bash
rmink form selftest                          # ritar kända värden som bläck och läser tillbaka
rmink form catalog --send                    # Metodkatalogen till rmink/Konsult/
rmink form new --example                     # en påhittad kund
rmink --via usb form reference --ai-doctor ~/ClaudeProjects/ai-doctor --send   # branscher och nyckeltal
rmink --via usb form reference --part metod --ai-doctor ~/ClaudeProjects/ai-doctor --send     # metoden som utdrag
rmink --via usb form reference --part kunder --ai-doctor ~/ClaudeProjects/ai-doctor --send    # kunderna, räknat
rmink --via usb form new KUND saljpipeline --ai-doctor ~/ClaudeProjects/ai-doctor --send
rmink --via usb form read KUND -o las/       # läser kundens nyaste varv: lasning.json, bilder, r02
rmink --via usb form read KUND -o las/ --texts texter.json --send
rmink form save las/ --ai-doctor ~/ClaudeProjects/ai-doctor
```

`texter.json` är det skrivna, läst av någon: `{"init:A": "Nytt kundregister"}`. Över MCP gör
värdmodellen det steget: `create_form`, `read_form` (värden och en bild per skrivet fält) och
`save_form_answers`.

Över USB kan rmink inte skapa mappar. Gör `rmink/Konsult/<Kund>` på plattan första gången.

## ai-doctor

ai-doctor är filbaserat. rmink läser när formuläret skapas och kopierar inget till sig:

- kundmappen `knowledge/C_customer/<bransch>/<kund>/` (branschen är mappen ovanför)
- branschens `knowledge/B_benchmark/<bransch>/benchmark_kpi_tabell.csv`: rader med tre tal blir
  skalor med L, M och T förtryckta (högst åtta)
- `knowledge/A_addcent/_diagnostik/<omrade>_datakontrakt.csv`: varje fält blir en fråga. En enhet
  som `a|b|c` eller `ja/nej` blir rutor, annat blir en rad att skriva på. Frågans lydelse och
  stegens rubriker läses ur `scripts/gen_logikblad.py` som data, utan att skriptet körs.

`rmink form save` skriver bara i kundmappen:

- `svar_<omrade>.md` i samma form som `importera_svar.py` ger. Fält med kravet `ja` som saknar
  svar får kontraktets `om_saknas`-text. Villkorade krav (`ja-om-…`) avgörs inte här: obesvarade
  sådana fält utelämnas. En fil som redan finns skrivs inte över utan `--replace`.
- `platta_<datum>.md` med det ai-doctor saknar fält för: mognad per område med gap, läget mot
  branschen, initiativen med prioritet, plats i matrisen, tidshorisont, kostnad, nytta,
  återbetalningstid och resurser.
- `platta_<datum>.json` med alla värden per id.

Markdown i kundmappen plockas upp av ai-doctors `ingest.py` som vilken kundfil som helst.

## Dataskydd

Ett formulär med en kund innehåller vad kunden har sagt. `rmink form` vägrar skicka och hämta
sådana via reMarkables moln, oavsett vilken väg som är förvald. Använd `--via usb` eller
`--via folder:SÖKVÄG`. Läsningen (`lasning.json` och bilderna) hamnar i mappen du anger; den
innehåller också kundens svar.

## Att lägga till ett sätt att fråga

En byggsten är en sort i `forms/blocks.py` (rita och ange zoner) och en läsare i `forms/read.py`.
De flesta nya sätt behöver ingen ny sort: risk 5×5 och intressentkarta är matrisen med andra
axlar, mognadstrappan är en stegskala, beläggning per kvartal är 100 poäng per kvartal. Texter,
listor och skalor ligger i `forms/data/konsult.toml`.

## Inte provat, och kända gränser

- Bredvid bokstaven i matrisen och i rutnätet för betydelse, värde och tid är det för trångt för
  att skriva ett namn. Där visas namnet bara.
- Ett kryss ritat i ett enda drag utan att lyfta pennan läses inte som kryss och blir en notering.
- Två märken av samma sort på en skala läses inte. Stryk inte: nästa varv är stället att rätta.
- Byggstenar som inte delas över sidor (radar, matris, 100 poäng) måste få plats på en sida.
  100 poäng med båda fördelningarna ryms med upp till ungefär tio initiativ.
- Andra plattor än rm2 har profiler men är inte provade.
