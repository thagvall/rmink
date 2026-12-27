# Ändringslogg

## Nästa version

- Bygg: `rmink 3d RITNING` gör en 3D-modell av en planritning: väggar med tjocklek, dörrar, fönster, golv och det som står i rummet, i ritningens mått. Den skrivs som OBJ och som filer till 3D Builds i Claude, där höjderna går att ändra. Det ritningen inte säger antas och skrivs ut, och kommandot säger till om det som inte syns på planen: en kamin nära en vägg, en lave som blir grundare innanför väggen, en dörr som krockar. MCP-verktyget är `create_3d_model`. En ritning kan ha svaren sparade i det nya fältet `build`. En handritning går också bra, som `rmink 3d /rmink/Garage`: Claude läser den, och tolkningen visas och ska godkännas innan modellen byggs. Ytterväggens uppbyggnad är en fråga med alternativ A–D, och med ett svar (`--vagg B` eller bokstaven på plattan) blir varje skikt en egen del. Se `docs/3d.md`.
- Bygg: en ny typkonstruktion, yttervägg i fristående bastu (YV2), med fyra alternativ.

## 2.33.2 — 2026-12-26

- Karta: avstånden till två skyddsrum som ligger tätt ritas inte längre på varandra på svarets sidor.

## 2.33.1 — 2026-12-25

- Karta: en ruta ritad i flera streck känns igen även när en sida går förbi hörnet.

## 2.33.0 — 2026-12-25

- Konst: `rmink konst bok` ritar en 3D-modell från många vinklar som pennstreck att sudda, flytta och rita om. Varje motiv har en sida med små vyer, och varje ruta leder till vyn i stor storlek. Konturer, skuggor och hjälplinjer ligger på egna lager. Åtta böcker: Huvudet, Kroppen, Rörelser, Rörelser 2, Pardans, Djur, Blommor och växter och Fåglar. `rmink konst prov` gör ett provark med stilar och pennor. Egna ställningar skrivs i en TOML-fil, och personer gjorda med MakeHuman kan ta dem (prov). `--modell` tar en egen 3D-modell (OBJ). Modellerna är fria under CC0 och följer med i paketet, som blir cirka 10 MB större att hämta. Se `docs/konst.md`.
- Karta: `rmink karta ny` gör en karta att rita på av en PMTiles-fil med OpenStreetMap-data, och `rmink karta svara` läser allt som är ritat på den och lägger det på plattan som ett ärende: sidorna med ditt eget bläck, och svaret efter dem, i ett dokument. Kartan är en master och ändras aldrig, och du suddar själv: allt som ligger kvar räknas varje gång. Ett rakt streck ger fågelvägen och två vägar längs gatorna, en ritad väg sin längd, och kryss, rutor och pilar blir numrerade poster med närmaste adress. Det som inte gick att tolka får ett ärende som säger det. En ring är alltid ett val: den väljer ett förslag, och hämtar en karta på Sverigekartan. `--vakta` fortsätter titta och klarar att plattan somnar. Handstilen läses av Claude när `ANTHROPIC_API_KEY` är satt; annars heter punkterna A och B. Ett tema (`--tema`) är en TOML-fil som säger vad symboler, grader och koder betyder; `allman` och `trygghet` följer med. Kartor och ärenden ligger i `rmink/Karta`. MCP-verktygen är `read_karta` och `answer_karta`. Se `docs/karta.md`.
- Karta över Sverige: `rmink karta sverige` gör en karta över hela landet att bläddra ned i, till sidor som är cirka 60 km breda, och i städerna till 20 och 7 km med stadsdelarnas namn. En flik listar städerna. En ring på den hämtar en detaljkarta på 4 x 4 km från Protomaps världskarta och lägger den på plattan. Det hämtade ligger kvar på datorn.
- Karta: temat `trygghet` lägger ut skyddsrum (från Myndigheten för civilt försvar), sjukvård, apotek, mat, vatten, polis och brandstationer. Ett kryss får vägen till de två närmaste skyddsrummen och avståndet till resten. Teman väljer med `lager`.
- Karta: ett tema kan ha `rutt = true`, och då är ärendets första sida "Dagens rutt": från rutan till alla kryss i den ordning som ger kortast väg till fots, med meter och minuter per sträcka. Ett tema med `privat = true` skickar aldrig en bild av kartan till Claude. Nya lager att lägga ut och söka nära: skola, förskola, station och bibliotek. Två teman till följer med: `laget` (vad en bostad har nära) och `hemtjanst` (dagens besök som en rutt). Fyra exempel med startfil ligger i `exempel/karta/`.
- Karta: egna sträckor. En GPX- eller GeoJSON-fil i mappen med egna platser ritas streckad på alla kartans sidor som den går över, med namn och längd under kartan.
- Karta: ett femte exempel i `exempel/karta/hemvarn`: en övning med stab, samband, förläggning, mat, drivmedel, fordon och förråd ur ett ark, i ett privat tema.
- Karta: märket för en egen plats får ha två bokstäver, till exempel SM för start och mål. Kolumnen `Tecken` i arket styr.
- Karta: egna platser ur Excel- och CSV-filer i en mapp, med koordinater (grader eller SWEREF 99 TM) eller adress. `rmink karta platser --mall` ger en mall, och en hämtad karta får en lista att börja från. Innehållet stannar på datorn.
- Karta: första sidan i svaret visar det närmaste skyddsrummet och vägen dit.
- Karta: `rmink karta ny` behöver ingen kartfil. Med `--mitt LAT,LON` hämtas kartan runt platsen. Startfilerna i `exempel/karta/` fungerar i en klon på vilken Mac eller Linux-dator som helst.

## 2.32.1 — 2026-12-25

- Sajten har adressen rmink.hegwaldr.eu, och knappen "Mer som rmink kan" i webbappen leder dit. rmink.vercel.app fungerar som förut.

## 2.32.0 — 2026-12-24

- `rmink form read` fungerar igen. Sedan 2.29.0 kraschade det för alla formulär: läsningen och nästa revision skrevs, men sökvägen visades aldrig och `--send` skickade inget.
- En arkitekturmodell från Sigurd som länkad pärm: `rmink sigurd ny modell.json` läser en fil sparad i Sigurd (JSON version 8) och skriver en PDF i plattans format med vyerna som bilder, en sida per nod, typer, register, taggar och status. En nod i en vy leder till nodens sida, och varje relation där leder vidare till noden i andra änden. Pärmen skickas över kabeln eller till en mapp; till molnet bara med `--moln`. Det som skrivs i pärmen läses inte tillbaka än. MCP-verktyget `create_sigurd_binder`. Se docs/sigurd.md.
- Ett första steg för beredskap: `rmink beredskap ny` skriver samordnarens pärm (läget, hushåll, behov, matchning, lager, inventering, karta och kvitto) och `rmink beredskap katalog` en katalog med 65 ritade artiklar. Båda skriver en PDF på datorn. Exemplet är påhittat, och det som skrivs i pärmen läses inte tillbaka än.
- Webbappen har Hegwaldrs färger och typsnitt: nattblått sidhuvud, gul knapp för nedladdning, och handen med pennan i den tomma förhandsvisningen. Funktionerna är desamma.
- En form i papprets färg som ligger ovanpå en fylld form lämnar ett hål i fyllningen, till exempel det vita fältet på en logotyps sköld. Förut fylldes det med sköldens färg.
- Kalendersidan, `rmink planner read` och `rmink form read` skriver ental när det är en: "1 bokning", "1 uppgift", "1 sida".

## 2.31.1 — 2026-12-10

- Ordet skiss är borta ur de fasta namnen. Den första handritningen arkiveras som "<namn> r00 handritning" i `Tidigare`; anteckningsböcker som redan heter "<namn> r00 skiss" känns igen som förut. Kommandot heter `rmink handritning`; `rmink sketch` fungerar fortfarande men visas inte i hjälpen.
- Sajtens sida om handritning till digital ritning har adressen `/ritning`, och delningslänken till filmen `/ritning/video`. De äldre adresserna (`/sketch`, `/sketch/sv`, `/skiss`, `/sketch/video`) visar samma sidor.

## 2.31.0 — 2026-12-10

- rmink är på svenska, och bara på svenska. Webbappen (`/app` och tacksidan) har svenska rubriker, knappar, hjälptexter och meddelanden: "Släpp filer här", "Platta", "Skuggning", "Ladda ner anteckningsbok", "Skicka till reMarkable", "Laga en anteckningsbok". Språkväljaren i filmrutan är borta.
- Kommandoraden skriver på svenska: hjälptexterna för alla kommandon och flaggor, resultat, varningar och fel, och även ramen runt hjälpen ("Användning", "Flaggor", "Kommandon"). Kommandon, flaggor och värden heter som förut. Raderna börjar med `fel:`, `varning:` och `obs:`; skript som läser utskriften kan behöva följa med. `rmink plugins` listar ett paket som `paket`.
- Verktygen för Claude (MCP) beskrivs på svenska och svarar på svenska. Verktygens och parametrarnas namn och nycklarna i svaren är oförändrade.
- Bibliotekets meddelanden till användaren är på svenska: fel från reMarkable Cloud, USB och mappar, varningar vid omvandling, kontrollen av paket och kunskapsbas. `bridge.sheet.layout()` ger `legend` som "egen sida" eller "bredvid varje ruta".
- Filmens adress (`RMINK_DEMO_URL`) är en fast adress till den svenska filmen; ett `{lang}` i en äldre inställning läses som `sv`.
- Dokumentationen (README, `docs/`, ändringsloggen) är på svenska.
- Sajten har bara svenska sidor: `/`, `/video`, `/sketch` och `/sketch/video`. De äldre adresserna (`/sv`, `/sketch/sv`, `/skiss`) visar samma sidor, och de engelska filerna leder vidare till de svenska.
- Ordval på svenska: handritning och digital ritning i stället för skiss och renritning, i sidor, texter och i raden under en ritnings PDF.

## 2.30.0 — 2026-12-08

- rmink är en produkt från Hegwaldr, och sidorna säger det med den enfärgade logotypen. En arbetsboks omslag och en ritnings namnruta (PDF-arket och sidan i pennstreck) har en rad: "rmink av" och sedan logotypen. Varje sida efter den första har den lilla skölden i nedre vänstra hörnet: arbetsböcker, kalendern, statuslistor och sidorna med anmärkningar och alternativ efter en ritning. Dokumentationens PDF och sajtens sidfot har den också. `rmink.brand`.
- Formulär (rmink konsult) har ingen logotyp: de är en konsultfirmas material. Omvandlade bilder, arkpaket och det som hämtas tillbaka från plattan har heller ingen, eftersom det är användarens eget innehåll.
- Allt rmink skriver på en sida på plattan börjar 42 pt från vänsterkanten, fritt från plattans verktygsfält när det visas till vänster. Nya arbetsböcker får layout 3, som är layout 2 flyttad in från kanterna; en sparad arbetsbok behåller sin layout tills `rmink workbook relayout` körs (knappen på /rounds heter nu "Ny layout"). En statuslista börjar 42 pt in. En ritning i pennstreck som ligger under verktygsfältet passas in på nytt vid nästa revision, och dess namnruta, anmärkningar och alternativ börjar fritt från det.
- En arbetsboks länk tillbaka till innehållet står vid sidans fot, till vänster bredvid skölden, där verktygsfältet inte täcker den när det ligger längs toppen.

## 2.29.1 — 2026-12-07

- En bokning som gjorts i en kalender från plattan tas inte längre bort när den kalenderns flöde ligger efter och inte visar den än: den står kvar tills kalendern har visat den en gång. Antalet rapporteras (`unseen`).

## 2.29.0 — 2026-12-06

- Kalendern från mobilen: webbappens sida `/kalender` (bara för ägaren, tillsammans med varven) läser den nyaste revisionen genom reMarkable Cloud, visar handstilen som Claude läste den så att den kan rättas, tar in kalendrarna och skickar nästa revision. Kalendrar läses från sina hemliga iCal-adresser i `RMINK_CALENDAR_ICAL` på servern (`source=address`); återkommande händelser räknas ut för kalenderns dagar. `rmink.planner.ics`, `rmink.planner.hand`, `rmink.web.calendar`.
- En kalender tar in en annan kalenders händelser, åt ett håll: `rmink planner read --events FILE` (och `events` i `save_planner`) bokar nya, ändrar dem som tagits in tidigare där de står, och tar bort dem som inte längre finns under de dagar filen täcker. Google Kalenders egen händelse-JSON tas som den är; en accepterad händelse är bekräftad, en obesvarad är preliminär. Det som skrivits på plattan rörs aldrig. `rmink.planner.sync`.
- Och ger sina egna nya bokningar till en kalender: varje läsning skriver `till_kalender.json` med de bokningar som skrivits på plattan och som ingen kalender har; när de har lagts in där noterar `rmink planner read --linked FILE` (och `linked` i `save_planner`) de id de fick, så att nästa hämtning känner igen dem. Ändringar och strykningar skickas inte.
- En starttid som skrivits ensam på en timrad gäller också när det finns ett streck i kolumnen: strecket ger sluttiden. En rad vars text fortsätter från raden ovanför får texten "-".

## 2.28.0 — 2026-12-06

- En kalender att skriva i (rmink kalender): `rmink planner new --from 2026-12 --to 2027-02` gör en sida per år, månad, vecka och dag, länkade till varandra längs toppen (bakåt, framåt, uppåt) och längs högerkanten (flikar för grannarna, månaderna, åren och revisionens dag). En dag har en rad utan tid, en hög rad för det som ligger före 07.00, timmarna 07.00 till 19.00, en hög rad för 20 till 24, och sex uppgifter med var sin ruta; en vecka visar dagarnas bokningar och har en rad per dag för en ny. Svenska veckor och helgdagar.
- `rmink planner read` läser tillbaka en kalender och skriver dess nästa revision. Läses utan modell: ett kryss i en uppgifts ruta, ett streck nedåt i kolumnen bredvid timmarna (en boknings längd, på halvtimmen) och ett rakt streck genom tryckt text (ta bort den). Handstil kommer ut som en bild per sida med de platser som det skrivits på listade med id; med texterna trycks bokningarna och uppgifterna. Bläck som inte lästes ligger kvar på sin sida. Tidigare revisioner går till `Tidigare` där transporten kan flytta dem. `kalender.json` innehåller alla bokningar och uppgifter. MCP-verktygen `create_planner`, `read_planner` och `save_planner`. Se docs/planner.md.
- En dags bokningar är ramar som är lika höga som de är långa, och de som ligger på samma tid står sida vid sida; högra halvan av varje timme är alltid fri att skriva på. En bokning är bekräftad, preliminär (streckad ram; skrivs med "?" först) eller avböjd (blek och struken). Ett kryss i rutan i en ram bekräftar den; ett streck genom en bokning avböjer den, och genom en avböjd tar bort den. `kalender.json` ger varje boknings status.
- Ett varv läser maskinskriven text som instruktioner: det som skrivits eller dikterats (reMarkables mobilapp) i ritningens anteckningsbok, och i anteckningar bredvid den. Ett varv kan köras på enbart sådan text, utan markeringar på sidan; en anteckning som lästs flyttas till `Tidigare` som "<namn> (läst rNN)". `rmink round --note "..."` ger en instruktion med kommandot. `rmink.ingest.rm.typed_text` läser den maskinskrivna texten i en anteckningsbok.
- Formulär (rmink konsult): sidor att svara på med pennan där markeringens plats är svaret. Ett kryss på en skala är läget i dag och en ring dit man vill; ett streck från en saks prick placerar den i en matris för värde mot insats; ett streck på tidslinjen går från start till slut. Skalor är linjära, logaritmiska (pengar) eller stegade (månader, personer). Allt läses utan modell; handstil klipps ut som bilder för någon att läsa. Otydligt bläck ändrar ingenting och rapporteras.
- `rmink form catalog` skriver Metodkatalogen: arton sätt att fråga, vart och ett med ett ifyllt exempel och en kopia att prova. `rmink form selftest` ritar kända värden som bläck och läser tillbaka dem.
- `rmink form new CLIENT [AREA] --ai-doctor FOLDER` gör en kunds intervjuformulär från en ai-doctor-mapp: branschens referensvärden som skalor med märkena för låg, median och topp tryckta, och områdets datakontrakt som frågor. `rmink form read` skriver värdena och nästa revision med svaren inritade (radar, matris, tidslinje); `rmink form save` skriver `svar_<omrade>.md` och `platta_<datum>.md` i kundens mapp. Inget från ai-doctor kopieras in i rmink.
- Ett formulär med en kund skickas eller hämtas aldrig genom reMarkable Cloud, vilken transport som än är standard: bara `usb` eller en mapp.
- `rmink form reference --ai-doctor FOLDER` skriver Branscher och nyckeltal: varje branschs referensvärden på skalor med siffror och källor, att slå i. `--part metod` skriver Addcents metod: metodfilerna som dispositioner, varje rubrik med hur stycket under den börjar. `--part kunder` skriver Kunder: kundmapparna med bransch, klass, lösningsområden och vad som finns om var och en, räknat och aldrig citerat. Ett formulär med ai-doctors material går, liksom ett med en kund, aldrig genom reMarkable Cloud.
- MCP-verktygen `create_form`, `read_form` och `save_form_answers`. Se docs/forms.md.
- Ett nytt initiativ tar nästa lediga bokstav (A till L) och kan namnges där det betygsätts: på den prickade linjen bredvid sin bokstav på sidorna för poäng och tidslinje, eller på initiativkortet. Nästa revision visar namnet på varje sida, kortet inräknat. Sidorna växer med initiativen: fyra rader på ett tomt formulär, sedan de som används och två lediga bokstäver efter dem.
- Poäng delas ut på nytt, de läggs inte till: när det finns poäng visar sidan dem som de står och, under dem, samma rader tomma. Kryss där ersätter hela fördelningen, och en rad som lämnas tom får inga; kryssas inget behålls poängen.
- Exemplen i Metodkatalogen är till för att titta på: inget som ritas på dem läses.
- En värmekarta i katalogen (Värmekarta): ett kryss per cell, område mot sida av arbetet (arbetssätt, data, systemstöd, kompetens), 1 till 3. Nästa revision skuggar varje cell efter sitt kryss och namnger den hetaste raden. Vilket rutnät som helst kan vara ett (`Block.heat`).
- Måste, bör, kan, inte nu i katalogen: ett kryss per initiativ, och nästa revision listar initiativen under den ruta vart och ett fick (`Block.sorted`).
- Mognadstrappa i katalogen: de fem nivåerna ritade som en trappa, ett kryss var som helst på steget för i dag och en ring på steget man vill nå (en ny blocktyp, `stairs`).
- Beläggning per kvartal i katalogen: heltidspersoner per initiativ för de fyra kommande kvartalen, summerade per kvartal i nästa revision (`Block.sums`).
- Formulärsidor håller sig fria från plattans verktygsfält till vänster, och från dess knapp när verktygsfältet är dolt: vänstermarginalen är 42 pt. Ett rutnät utan plats för radnamnen bredvid rutorna sätter varje namn på en egen rad.
- Provat på en rm2 över USB med Metodkatalogen: stegskalor, kryss och ring på en skala och på radarn (också ett kryss inuti sin ring), poäng, streck till matrisen och tidslinjen lästes som de ritades. Ringar behöver inte slutas. Ännu inte provat: namn bredvid bokstaven, en hel kundrunda och en markering på radarns lägsta nivå.

## 2.27.0 — 2026-11-16

- `usb` är en inbyggd transport: `rmink --via usb …` eller `rmink transport use usb` skickar och hämtar över plattans USB-gränssnitt (10.11.99.1), utan abonnemang på reMarkable Cloud. Gränssnittet kan inte skapa, flytta eller ta bort något, så rmink-mapparna skapas för hand på plattan, rmink säger vilken som saknas, och en anteckningsbok som ett varv har läst ligger kvar bredvid den nya revisionen i stället för att flyttas till `Tidigare`. Uppmätt på en rm2: uppladdningar hamnar i den mapp som listades senast och får namn inifrån arkivet.
- `rmink transport check` provar den transport som används: för `usb`, om plattan svarar och lämnar ut anteckningsböcker som `.rmdoc` (systemprogramvara 3.9 och senare).

## 2.26.1 — 2026-11-16

- Rättning: på Windows lästes Sverigekartan i systemets teckenkodning, så landskap och sjöar med å, ä eller ö i namnet hittades inte. 2.26.0 har felet; på macOS och Linux fungerar det.

## 2.26.0 — 2026-11-16

- rmink fungerar utan reMarkable Cloud. En transport är stället där anteckningsböcker lämnas och hämtas: molnet som förut, eller en mapp på datorn (`rmink transport use folder:PATH`, eller `--via folder:PATH` för ett kommando). Ritningsvarv, arbetsböcker och ark lägger sina revisioner där med samma sökvägar `rmink/...`. Att bära filerna mellan mappen och plattan är användarens sak.
- Plugins: ett Python-paket kan ge en transport, ett innehållspaket, ett filformat in eller ut, ett kommando eller MCP-verktyg, deklarerade som ingångspunkter. `rmink plugins` listar dem, en plugin som inte går att läsa in hoppas över, och `RMINK_NO_PLUGINS=1` stänger av dem. `docs/plugins.md` beskriver gränssnitten och `examples/rmink-plugin-exempel` har ett av varje.
- Innehållspaket behöver ingen kod: en mapp med `pack.toml`, `knowledge/*.toml` och `workbook/*.toml`, installerad som ett paket eller lagd i `~/.config/rmink/packs/`. En post med samma id som en inbyggd ersätter den. En symbol med `paths` ritas som en inbyggd symbol. `rmink plugins check` kontrollerar ett paket; en felaktig post utelämnas med en varning.
- Dina egna filer i `~/.config/rmink/knowledge/` läses ovanpå den inbyggda kunskapen, som docs/knowledge.md lovade.
- `rmink export DRAWING --format pdf|svg|…` och MCP-verktyget `export_drawing` skriver en digital ritning i ett annat format; plugins lägger till format.
- Arbetsböcker kan ha Sverigekartor: en fråga eller ett avsnitt tar en `figure` (ett utsnitt, markerade landskap, tryckta namn, städer, sjöar), och `map_summary` avslutar boken med en sida där hela landet fylls i. Gränser och de 25 namnen är bläck i det dolda lagret Facit. Kartan är vektorgrafik i PDF:en och går att skriva på; ett varv läser bara svarsrutorna. Ännu inte provat genom ett helt varv på en platta.
- MCP-verktyget `files_list` listar den transport som används. `rmink cloud …` och webbappen på nätet är oförändrade och använder molnet.

## 2.25.0 — 2026-11-08

- Ark ligger på plattan som de gör på papper. En liggande ritning blir en liggande anteckningsbok, som plattan visar vriden med sina menyer, så översikten av ett A3 är en tredjedel större och den behöver fyra rutor i stället för sex. En anteckningsbok ligger som de flesta av dess ark gör; `--orientation` bestämmer annat.
- Rutor täcker det som är ritat, inte de tomma marginalerna runt om, och får visa arket upp till en tiondel mindre än tryckt när det sparar sidor.
- Namnrutan eller teckenförklaringen i nedre högra hörnet klistras in bredvid varje ruta, i läsbar storlek. När den skulle bli för liten där får den en egen sida med en knapp dit från varje ruta. Bläck på den inklistrade teckenförklaringen hålls borta från arket. Teckenförklaringen hittas på sin ram eller sin text och kan bli fel; översikten markerar den, och `--legend` anger den eller stänger av den.
- Ett ark från `rmink sheet drawing` har en teckenförklaring till vänster om namnrutan: varje symbol och linjetyp det använder, ritad som på arket, med vad den betyder; en lång förklaring slutar med hur många fler det finns. Det är den teckenförklaringen som hamnar bredvid rutorna.
- Knapparna på plattans sidor tappade sitt Ö på ark från `rmink sheet drawing`, och på alla ark med ett typsnitt med samma namn, och visade "versikt"; nu behåller de det.
- Uppmätt på rm2: på en liggande sida räknar plattan x från mitten av sidan som den visas, en halv skärmhöjd in; bläcket läses därefter.
- MCP-verktyget `send_sheet` tar `orientation` och `legend` och säger hur varje ark lades upp; `pull_sheet` räknar streck som ligger kvar på teckenförklaringen.

## 2.24.0 — 2026-11-07

- Varje symbol i kunskapsbasen säger vad den är på andra håll: dess IFC4-klass och PredefinedType, till exempel `IfcOutlet` / `POWEROUTLET` för ett uttag, och samma symbol i Open PDF Studios symbolbibliotek där betydelsen är densamma. Nio av de 33 har en där; beteckningar som sektion och nivå har ingen IFC-klass.
- `rmink sheet measure` använder det: ett kryss på en symbol bär symbolens biblioteks-id i PDF:en, som Open PDF Studio 2026.45.0 läser, och CSV-listan har en IFC-kolumn.
- `symbol_svg()` ritar rminks symboler som SVG i bibliotekets format: bara linjer, 64 gånger 64, fristående.

## 2.23.0 — 2026-11-07

- `rmink sheet measure` mäter med pennan på ett ark med skala. Ett rakt streck blir en längd och ett litet kryss eller en ring ett antal; skrift och understrykningar lämnas i fred. Ingen modell är inblandad.
- Resultaten är vanliga PDF-mått och räknemarkörer i ett eget lager, med en CSV-lista över varje längd och antal och summorna per grupp. Open PDF Studio 2026.45.0 listar längderna som mått och antalen som numrerade grupper, och att köra igen lägger inte till något.
- Skalan läses från arket, så CAD-ark med skala fungerar också; `--scale` ger en till ett ark utan.
- På en ritning från `rmink sheet drawing` får en längd längs en vägg väggens kategori och ett kryss på en symbol räknas som den symbolen. Sådana ark sparar nu var ritningen ligger på dem.
- Längderna är som de ritades för hand. På rm2 mättes en vägg på 6000 mm, ritad på Garage-översikten i 1:25, till 6043 mm. Ett kryss vars streck får en krok där pennan lyfts räknas ändå.
- MCP-servern har `measure_sheet`.

## 2.22.1 — 2026-11-07

- Att hämta en andra gång till ett ark som har egna bifogade filer, till exempel en DWG, riskerar inte längre att radera en av dem. PDF-biblioteket tog bort fel bilaga när rmink ersatte sin anteckning om varven; bilagorna skrivs nu på nytt, alla behållna.

## 2.22.0 — 2026-11-07

- `rmink sheet drawing` lägger en digital ritning på ett PDF-ark i sann skala: den största standardskala som får plats, på A4 till A1, eller den du ber om. Kategorier blir PDF-lager, text förblir text, och skalan sparas på standardsättet, så att en PDF-redigerare kan mäta i ritningen. I Open PDF Studio 2026.45.0 mäter Garages väggar 6000 och 4500 mm, och den exporterar till DXF i millimeter med lagren kvar.
- Skalan kommer från de skrivna måtten. En ritning utan mått nekas, en där måtten inte går ihop säger det i namnrutan och som varning, och varje ark säger att skalan är härledd.
- Alternativ får en sida var, med varje val i ett eget lager. Bara ett visas åt gången, med det valda först, och du växlar i PDF-redigerarens lagerpanel.
- MCP-servern har `save_drawing_pdf`.
- Tecken som PDF-typsnittet saknar, till exempel strecket i 16–32, ersätts med sin enkla form också på statuslistor, i stället för med ett fel tecken.

## 2.21.0 — 2026-11-07

- `rmink sheet send` lägger en PDF av vilken storlek som helst på plattan: en översikt vars nummer öppnar rutorna, och rutor som visar arket i tryckt storlek och leder tillbaka. `rmink sheet pull` lägger det som skrevs på original-PDF:en som vanliga anteckningar, varje streck med sitt tryck, sitt lager och ett id, så att en ny hämtning inte lägger till något. Det fungerar på vridna och beskurna ark.
- `rmink sheet points` grupperar bläcket i numrerade punkter, ringar och streck, utan modell, med en bild av varje. Fyll i texten, så lägger `rmink sheet punch` punkterna som numrerade kommentarer i ett eget lager, med en CSV-lista som öppnas i en svensk Excel.
- `rmink sheet status-send` gör en statuslista för plattan: en rad per punkt med statusarna från BEAst Effektivare granskning och, med `--ansvariga`, vem som ansvarar. `rmink sheet status-pull` läser kryssen, också det utan modell. En otydlig rad ändrar ingenting och rapporteras.
- Resultaten öppnas i Open PDF Studio med bläck, tryck, lager och status, provat med 2026.45.0, och exporteras därifrån till DXF.
- MCP-servern har samma steg: `send_sheet`, `pull_sheet`, `read_sheet_points`, `save_sheet_points`, `send_status_list` och `read_status_list`.

## 2.20.3 — 2026-11-07

- Bläck i en pennfärg som är nyare än rmink känner till läses i stället för att försvinna. På rm2 skriver överstrykningspennan en sådan färg, så överstrukna streck försvann utan meddelande i arbetsböcker och ritningsvarv. Nu kommer de med, vilket betyder att en överstrykning i en valruta kan läsas som ett kryss.

## 2.20.2 — 2026-11-07

- `/rounds` har två flikar: **Bygg** med ritningarna och *Ny skiss*, **Skola** med arbetsböckerna och *Ny arbetsbok*. Varje flik visar hur många den innehåller, och sidan minns den som användes senast.
- Inledningen på `/rounds` och hjälptexten för *Rita om* beskriver vad de gör i dag.

## 2.20.1 — 2026-11-07

- Öppna anmärkningar är svarta på rm2 och Pure, liksom deras ringar och nummer, eftersom det grå var svårt att läsa. Det gäller också sparade ritningar när de ritas på nytt.
- `SVAR:`, dess svarsrader och ÄNDRINGAR är grå på alla plattor.
- *Rita om* på `/rounds` och `rmink upgrade` loggar att ritningen ritades om med oförändrat innehåll, i stället för att ange en layoutändring.

## 2.20.0 — 2026-11-05

- Verktyget serveras också på `/app`, eftersom sajten nu har en startsida på `/`. `rmink web` och Docker visar fortfarande verktyget på `/` som förut.
- Verktygets sidhuvud länkar till startsidan och till det andra rmink gör.
- Filmen fortsätter inte längre att spelas bakom sidan när dialogrutan stängs direkt efter att den öppnats.

## 2.19.0 — 2026-11-01

- Fyra nya grupper i rmink skola, sju till nio moment vardera med årskurs 1–9:
  - **Multiplikation** (`rmink/Skola/Matematik/Multiplikation/`): upprepad addition, tabellerna, gånger 10/100/1000, uppställning, decimaltal, räkneordning, textuppgifter med gånger och delat.
  - **Geometri** (`rmink/Skola/Matematik/Geometri/`): former, längd och enheter, omkrets, area av rektanglar och trianglar, vinklar, skala, volym, cirkeln, Pythagoras sats. En arbetsbok har inga bilder, så figurerna beskrivs i ord med sina mått.
  - **Stavning** (`rmink/Skola/Svenska/Stavning/`): ljud och bokstäver, dubbelteckning, sj- och tj-ljuden, j-ljudet, ng-ljudet, vanliga svåra ord, sammansatta ord.
  - **Glosor** (`rmink/Skola/Engelska/Glosor/`): engelska ord efter tema, från färger och tal till känslor och beskrivande ord.
- *Grammatik* flyttar in i en Svenska-mapp: dess arbetsböcker hamnar i `rmink/Skola/Svenska/Grammatik/`. En arbetsbok som redan ligger i `rmink/Skola/Grammatik/` får *Flytta till grupp…* på sitt kort på `/rounds` (eller `rmink workbook move <name> --group grammatik`).
- En arbetsbok från fritext som inte passar i någon grupp får en ny grupp i sitt ämnes mapp ("Svenska/Läsförståelse"), eller en ny ämnesmapp ("NO/Kemi"), i stället för en egen mapp direkt i Skola.

## 2.18.0 — 2026-11-01

- En ny mattegrupp, **Procent** (`rmink/Skola/Matematik/Procent/`), med sju moment: vad procent är, procent av ett tal, hur många procent, rabatter och höjningar, förändringsfaktor, procent och procentenheter, och ränta.
- En arbetsbok som skrivs från fritext, utan grupp, sorteras nu in av Claude. Den hamnar i den grupp den passar i (katalogens grupper och de som sparade arbetsböcker ligger i), eller i en ny grupp när ingen passar: matte under `Matematik/` ("Matematik/Geometri"), andra ämnen för sig ("Engelska"). Sammanfattningen säger *Ny grupp: …* när en skapades. Förut hamnade en sådan arbetsbok i `rmink/<name>/` utanför Skola.
- *Flytta till grupp…* finns på varje arbetsboks kort på `/rounds`, så en arbetsbok kan flytta mellan grupper (ett procentprov från Bråk och division till Procent). Den listar katalogens grupper och de som andra arbetsböcker ligger i. `rmink workbook move --group` tar också en egen grupp, till exempel `Matematik/Geometri`.

## 2.17.0 — 2026-11-01

- Mattegrupperna har en egen mapp: arbetsböcker i *Plus och minus* och *Bråk och division* hamnar i `rmink/Skola/Matematik/<group>/<name>/`. *Grammatik* ligger kvar i `rmink/Skola/Grammatik/`. En grupp i `skola.toml` kan ange en sådan `folder`.
- Arbetsböcker som redan ligger i en mattegrupps gamla mapp får *Flytta till grupp…* på sitt kort på `/rounds` igen, för att flytta dem in i Matematik (eller `rmink workbook move <name> --group <group>`). En gruppmapp som den sista arbetsboken flyttar ut ur tas bort.

## 2.16.0 — 2026-11-01

- rmink skola har en svenskgrupp, **Grammatik** (Svenska), med sju moment: meningar och skiljetecken, substantiv, verb och tempus, adjektiv och komparation, fler ordklasser, satsdelar, och huvudsatser och bisatser. Dess arbetsböcker hamnar i `rmink/Skola/Grammatik/<name>/`. Förut kunde en grammatikbok bara göras från fritext, utan grupp, så den hamnade i `rmink/<name>/` utanför Skola. Flytta en sådan arbetsbok med *Flytta till grupp…* på dess kort på `/rounds`, eller `rmink workbook move <name> --group grammatik`.
- Årskursinstruktionen som skickas till Claude talar inte längre om "tal", så den passar andra ämnen än matte.

## 2.15.1 — 2026-11-01

- Ett namn på en anteckningsbok som du skriver in behåller sina punkter: "Test 2.15.0" skickades och laddades ner som "Test 2.15".
- Ritningar och arbetsböcker som sparas två gånger tätt efter varandra på en grov klocka (Windows) får inte längre samma filnamn i Blob-lagret, så den andra sparningen ersätter inte den första i historiken.

## 2.15.0 — 2026-11-01

Foto till bläck på webbsidan går mycket snabbare att justera, och Skicka till reMarkable fungerar igen för konton med många anteckningsböcker.

- Servern sparar linjerna den tog fram ur ett foto. Att ta fram linjerna är cirka 70 % av en omvandling, och skuggningens stil, täthet och kontrast ändrar dem inte. Att ändra något av det, välja en stil, eller ladda ner eller skicka det förhandsbilden visar återanvänder nu linjerna: på sajten tar det en sekund eller två i stället för 15–25 s.
- Förhandsbilder av skuggningen görs bara för de stilar du väljer att jämföra, och bara efter att du tryckt Jämför. De görs efter huvudförhandsbilden, så de återanvänder dess linjer, i stället för att en andra hel omvandling körs bredvid vid varje ändring.
- Statusraden visar hur många sekunder en förhandsbild tog, och att linjerna återanvändes när bara skuggningen ritades om. Medan en förhandsbild görs räknar den sekunderna.
- Huvudförhandsbilden ritar sin bild direkt från strecken i stället för att skriva och läsa tillbaka `.rm`-filen. Nedladdningar går fortfarande genom filskrivaren, och att skriva en sida går fortare: punkterna i alla streck omvandlas på en gång (de skrivna byten är desamma).
- Skicka till reMarkable: en token som anslutits i webbläsaren behåller nu rmapi:s lista över anteckningsböcker på serverinstansen mellan sändningarna, som ägarens token. Förut läste varje sändning från webbläsaren metadata för varje anteckningsbok (cirka 2 900 anrop för 1 000 anteckningsböcker) med 2 anrop åt gången och en gräns på 90 s, så stora konton fick alltid veta att molnet inte svarade i tid. En sändning utan sparad lista får 270 s och 6 anrop åt gången. Listan sparas aldrig i Blob, och webbläsarens token sparas fortfarande inte.

## 2.14.6 — 2026-10-31

- En revision slutar inte längre med en kopia av handritningen eller av revisionen den gjordes från. Den har ritningen, sidan med anmärkningar och alternativen när det finns några. Handritningen och tidigare revisioner ligger i ritningens mapp `Tidigare`. `rmink draw` och MCP-verktyget lägger fortfarande till handritningen på begäran.

## 2.14.5 — 2026-10-31

- Ringarna, hörnmarkeringarna och de numrerade brickorna för öppna anmärkningar räknas också när en ritning passas in på sidan, så en bricka bredvid ett element i kanten nuddar inte längre sidans kant.

## 2.14.4 — 2026-10-31

- Måttlinjer, deras texter och vinkelbågar räknas när en ritning passas in på sidan, så de håller sig inom den. Förut kunde ett mått till höger hamna 20 px utanför sidan.

## 2.14.3 — 2026-10-31

- Ritningar fyller sidbredden med sina texter:
  - Ritningen och dess texter mäts tillsammans, och ritningen får den största skala där båda får plats, centrerad på sidan. Förut fick texter bredvid ritningen den att krympa stegvis och lämnade andra sidan tom.
  - De öppna anmärkningarna hamnar på en egen sida så snart det skulle göra ritningen märkbart smalare (mer än 10 %) att ha dem under den, inte bara när de inte får plats alls. Med anmärkningarna för sig kan ritningen ta tre fjärdedelar av sidhöjden.

## 2.14.2 — 2026-10-31

- När de öppna anmärkningarna inte får plats under ritningen ens när den är som minst hamnar de på en egen sida (sida 2) med sina svarsrader, och ritningen får hela första sidan. Namnrutan säger hur många anmärkningar det finns och att de står på sida 2.
- Nästa varv läser anmärkningssidan som om den låg under ritningen, så att skriva på dess SVAR-rader besvarar anmärkningarna som förut. "Rita om" hittar handritningens sida efter den.

## 2.14.1 — 2026-10-31

- Ritningar använder sidbredden och håller sig på en sida:
  - En ritning som går utanför sidan, eller är högre än sin del av den, krymps och flyttas in på sidan. Förut förstorades bara små ritningar.
  - När anmärkningarna och deras svarsrader skulle göra sidan längre än skärmen görs ritningen mindre så att allt får plats på en sida, som plattan och datorappen visar i full bredd. Med fyra eller fler öppna anmärkningar kan sidan fortfarande växa lite.
  - Smalare sidmarginaler för namnrutan, anmärkningarna och svarsraderna, och något tätare svarsrader.
- `/rounds`: varje ritning har "Rita om", som skickar den igen ritad på det nuvarande sättet som nästa revision.

## 2.14.0 — 2026-10-31

- Sajten sparar ritningar och arbetsböcker i sitt Vercel Blob-lager i stället för i webbläsaren, så `/rounds` visar dem på alla enheter och en rensad webbläsare förlorar ingenting.
  - Varje sparning är en ny fil under `rmink/store/`, aldrig överskriven, så ett varv läser alltid den nyaste versionen och de äldre är historiken.
  - Första gången `/rounds` öppnas med databasen flyttar den dit det som den webbläsaren sparat.
  - `rmink store-push` kopierar ritningarna och arbetsböckerna som är sparade på din dator till sajten. Den frågar efter sajtens nyckel.
  - Upstash Redis används fortfarande i stället när det är inställt.

## 2.13.0 — 2026-10-31

- Arbetsböcker använder sidan bättre, med plats att skriva (layout 2, för nya arbetsböcker):
  - Svarsrutorna delar på det lediga utrymmet längst ner på varje sida, så en sida slutar inte längre med en tom tredjedel. En ruta som ber om fler rader får mer av det.
  - Linjerna ligger 34 pt isär i stället för 26 pt (cirka 12 mm), eftersom handstil på en platta är stor, och varje skrivet svar har minst två rader.
  - Valrutorna är 20 pt i stället för 16 pt.
  - Smalare marginaler (22 pt i stället för 40 pt), och svarsrutorna börjar under frågetexten och går ut till marginalen. Linjerna går nästan ut till rutans kanter.
  - Claude ombeds ge 2 rader för ett kort svar och 4–8 där läsaren visar sin uträkning eller förklarar.
  - Arbetsböcker som gjorts tidigare behåller sin layout, så deras nästa varv hittar fortfarande rutorna där du skrev.
  - `rmink workbook relayout <name>`, eller "Större svarsrutor" på `/rounds`, skickar en äldre arbetsbok igen i den nya layouten som nästa revision, med svaren hittills.
- Ritningar:
  - En ritning som ritats liten förstoras så att den fyller sidbredden, högst 60 % av sidhöjden, uppifrån. Textstorlekarna står kvar, och texterna håller sig på sidan. Måtten behåller sina värden, så skala och mått är oförändrade. En ritning som redan fyller sidan lämnas som den är.
  - Varje öppen anmärkning har tre rader att skriva svaret på i stället för en.
  - rmink bygg: nya ritningar läggs under `rmink/Bygg/<name>/`, bredvid `rmink/Skola/`. En handritning i en egen mapp (`rmink/Garage/skiss`) får fortfarande sina revisioner i den mappen.
  - `rmink upgrade <name>`, eller "Till Bygg, större ritning" på `/rounds`, flyttar en äldre ritning in i `rmink/Bygg/` och skickar den igen ritad på det nya sättet. Den vägrar när den aktuella revisionen har markeringar som inget varv har läst.

## 2.12.1 — 2026-10-30

- `/rounds`: en arbetsbok utan grupp har "Flytta till grupp…" på sitt kort. Den flyttar arbetsboken, med dess tidigare revisioner, in i `rmink/Skola/<group>/` och uppdaterar det webbläsaren sparar, som `rmink workbook move` gör för arbetsböcker sparade på datorn.

## 2.12.0 — 2026-10-30

- rmink skola: arbetsböcker för skolan, grupperade efter område. De första grupperna är "Plus och minus" (9 moment, från tiokamrater till negativa tal) och "Bråk och division" (12 moment, från delning till bråk, decimaltal och procent), varje moment med de årskurser det passar.
  - En arbetsbok i en grupp hamnar i `rmink/Skola/<group>/<name>/` på plattan, med `Tidigare/` som förut. Arbetsböcker utan grupp ligger kvar i `rmink/<name>/`.
  - `/rounds`: "Ny arbetsbok" har väljare för grupp, moment och årskurs, och listan över ritningar och arbetsböcker har en rubrik per grupp.
  - Kommandoraden: `rmink workbook new --group brak-division --topic-id forlanga-forkorta --grade 5`, och `rmink workbook catalog` listar grupperna och momenten.
  - MCP: `list_school_topics`, och `create_workbook` tar en `group`.
  - Katalogen är data i `src/rmink/workbook/data/skola.toml`, så nya grupper behöver ingen kod.
  - `rmink workbook move Bråktest --group brak-division` flyttar en befintlig arbetsbok, med dess tidigare revisioner, in i en grupp; nästa varv fortsätter där.
- Rättning: en molnsökväg där en mapp på vägen saknas ("entry 'X' doesnt exist" från rmapi) räknas nu som saknad, så rmink skapar mapparna i stället för att misslyckas.

## 2.11.0 — 2026-10-30

- Arbetsböcker får flervalsfrågor, blandade med de skrivna: "Välj ett" (ett rätt val) eller "Välj alla som stämmer".
  - Varje val har en ruta att kryssa. Ta tillbaka ett kryss genom att fylla i rutan eller stryka över raden.
  - rmink läser kryssen självt och rättar dem, så ett varv med bara kryss gör inget anrop till Claude. Otydligt bläck, som en ring runt ett val, går till Claude.
  - Poäng: ett rätt val ger frågans poäng. Med flera rätta val ger varje rätt kryss en poäng och varje fel kryss tar bort en, aldrig under 0.
  - Övning: ett fel svar får en ledtråd i nästa revision ("Försök 2 av 3. Du valde B. B: …"). Ledtråden säger varför det valda är fel utan att nämna det rätta, och rutorna är tomma för ett nytt försök, upp till tre försök. Lösningen, en ring runt varje rätt ruta och förklaringen, kommer i lagret "Facit" när frågan är rätt eller efter sista försöket.
  - Prov: en fråga är låst när den är rättad. Bläck på en låst fråga ligger kvar som en anteckning.
  - Resultatsidan visar poängen för de första försöken bredvid slutpoängen, och försöken för varje fråga.


## 2.10.0 — 2026-10-30

- Arbetsböcker får lösningar och rättning.
  - Claude skriver en lösning och poäng för varje fråga. Lösningen ritas under rutan i rminks enlinjiga versaler, i det dolda lagret "Facit" som kan visas i lagerpanelen.
  - Två lägen: i en övningsbok (standard) finns lösningarna på plattan från början. I ett prov (`--mode test`, eller "Prov" på `/rounds`) kommer de med den första rättade revisionen.
  - Varven rättar varje svar mot lösningen: rätt, delvis rätt eller fel, med poäng och en kort kommentar när det inte är rätt. Likvärdiga svar räknas som rätt, och rätt metod med ett räknefel är delvis rätt. Bedömningen visas i rutan.
  - En resultatsida sist visar poängen och en rad per fråga. Varje rad länkar till sin fråga, och sidan står i innehållet och i dispositionen. Revisionen heter t.ex. "Procent r02 · 3 av 5 p".
  - Arbetsböcker utan lösningar, som de från 2.9.0, fungerar som förut.

## 2.9.0 — 2026-10-30

- Arbetsböcker: Claude skriver en arbetsbok om ett ämne, och du svarar för hand på plattan.
  - Arbetsboken är en PDF i plattans sidformat: ett omslag med länkad innehållsförteckning, avsnitt som länkar tillbaka till innehållet och vidare till nästa avsnitt, och linjerade svarsrutor. Dispositionen syns i plattans innehållspanel.
  - Nästa varv läser varje ruta med nytt bläck. Claude skriver av det ord för ord, utan att rätta det, och den nya revisionen har svaren satta som PDF-text i rutorna. Den hamnar i `rmink/<name>/` som en ritning, och den föregående revisionen flyttas till `Tidigare`.
  - Handstilen som lästes tas antingen bort eller ligger kvar i ett dolt lager, "Handskrift", som kan visas i lagerpanelen. Bläck utanför rutorna, och bläck Claude inte kunde läsa, ligger kvar som det är.
  - Ett svar som Claude är osäker på får ett "?" i marginalen, och revisionen heter t.ex. "Bråk r02 · 1 att kolla". En bock i rutan bekräftar texten. Att skriva i en besvarad ruta rättar den.
  - Sätt att använda det: `rmink workbook new` / `rmink workbook round`, MCP-verktygen `create_workbook`, `read_workbook` och `save_workbook_answers`, och ägarens sida `/rounds`. Se `docs/workbook.md`.
- `write_rmdoc` kan skriva PDF-dokument (`pdf=`), och skrivaren kan skriva dolda lager (`Page.hidden_layers`).

## 2.8.0 — 2026-10-29

- Väggar i en handritning möts i 90°. `rectify` rätar linjer inom 12° från vågrätt eller lodrätt (det var 4°), så en vägg som ritats lite snett blir rak.
  - Ett hörn där en vågrät och en lodrät linje går förbi eller stannar före varandra sluts.
  - Den slutande kanten på en sluten form rätas också, så en låda som ritats sned blir en rektangel.
  - En linje med ett vinkelmått vid en av sina ändar behåller sin lutning om den inte ligger inom 4°. Ge en låg taklutning eller en ramp ett vinkelmått för att behålla den.
- Varven kontrollerar förhandsbilden innan de sparar: väggar räta, lådor rektangulära, öppningar och inredning längs sina väggar. Claude rättar det som avviker och gör en ny förhandsbild. MCP-skillen och `docs/sketch-to-drawing.md` beskriver samma regler.

## 2.7.7 — 2026-10-29

- Den första listningen efter en kallstart får inte längre tidsgränsfel. Med tom cache läser rmapi metadata för varje anteckningsbok, och 2 anrop åt gången hann inte klart inom 90 s, så ingen cache sparades och varje försök började om. En rmapi-körning utan cache får nu 270 s och 6 parallella anrop, en gång. Körningar med cache behåller 2 anrop och 90 s.

## 2.7.6 — 2026-10-29

- På Vercel överlever rmapi:s trädcache kallstarter. Ägarens cache sparas gzippad i ett privat Vercel Blob-lager och hämtas när en ny instans startar utan den, så en kallstart gör ett anrop till Blob i stället för cirka 2 900 till reMarkable Cloud. Den laddas bara upp när rmapi har ändrat den. Det kräver ett Blob-lager kopplat till projektet (`BLOB_STORE_ID` eller `BLOB_READ_WRITE_TOKEN`) och `vercel-blob`, som nu ingår i tillägget `rounds`. Utan dem, eller om Blob misslyckas, fungerar rmink som förut.

## 2.7.5 — 2026-10-29

- Ännu färre anrop till reMarkable Cloud:
  - rmapi gör nu högst 2 anrop åt gången i stället för 20 (`RMAPI_CONCURRENT`, som du fortfarande kan sätta själv). En synk med tom cache hämtar metadata för varje anteckningsbok, och på ett stort konto utlöste den skuren molnets begränsning.
  - Ägarens rmapi-konfiguration sparas med cachen, så användartoken återanvänds. Förut hämtade varje körning en ny från token-adressen, som tillåter minst antal anrop.

  På ett konto med cirka 1 000 anteckningsböcker gör en listning cirka 2 870 anrop med tom cache och 1 med varm.

## 2.7.4 — 2026-10-28

- Färre anrop till reMarkable Cloud. Varje rmapi-körning började förut med tom cache och hämtade metadata för varje anteckningsbok på kontot, så några varv i rad gjorde att kontot begränsades (HTTP 429). Ägarens token (`RMINK_CLOUD_TOKEN` på servern, eller den token som sparats för kommandoraden och MCP-servern) behåller nu rmapi:s cache mellan körningarna. Andra användares uppladdningar får fortfarande en ny tillfällig cache för varje anrop.
- En 429 från molnet säger att man ska vänta några minuter och försöka igen, i stället för rmapi:s interna fel.
- Knappen Glöm namnger ritningen i sitt andra steg: "Glöm Altan? Tryck igen".

## 2.7.3 — 2026-10-28

- Varvsidan når bara mappen `rmink` och det som ligger i den. Servern nekar alla andra sökvägar innan rmapi körs, och sidans mappsökväg börjar vid rmink utan väg upp till plattans rot. "Annan anteckningsbok…" heter nu "Mappar i rmink…".
- En knapp "Glöm" på varje ritningskort på varvsidan. Två tryck tar bort ritningen från den här webbläsaren; anteckningsböckerna ligger kvar på plattan.

## 2.7.2 — 2026-10-28

- En handritning som du lägger i en mapp under `rmink/` (till exempel `rmink/Bastu/Bastuskiss`) ligger nu kvar i den mappen. Ritningen får namn efter mappen ("Bastu r01"), och handritningen flyttas till `Tidigare/` som "Bastu r00 skiss". Förut döpte varvet ritningen efter anteckningsboken och gjorde en ny mapp `rmink/Bastuskiss/`.

## 2.7.1 — 2026-10-28

- Öppna anmärkningar på ett stort mål, som en lång text eller en hel vägg, markeras med hörnmarkeringar runt det i stället för en stor ring som går genom andra texter. Numret hamnar vid det första hörn där inget är ritat. Små mål behåller sin lilla ring.

## 2.7.0 — 2026-10-28

- Alternativ. Fråga "hur tjock?" eller "alternativ?" på en ritning, så lägger varvet 2–4 lösningar på en egen sida efter ritningen. Var och en visar:
  - en liten skrafferad sektion med en text för varje skikt
  - tjocklek, ett uppskattat U-värde, vikt per m² och en kostnadsnivå
  - för- och nackdelar

  Du väljer genom att skriva bokstaven på anmärkningens SVAR-rad. Nästa varv sätter `chosen` och ritar det alternativets skikt.
- Varianter av typiska konstruktioner i `assemblies.toml`:
  - platta på mark: standard, lågenergi, förstärkt, XPS, skumglas
  - yttervägg: standard, tjockare, utvändig isolering, PIR invändigt
  - altan: tryckimpregnerad, värmebehandlad, lärk, komposit

  `lookup_knowledge` listar en konstruktions varianter och returnerar var och en som ett färdigt alternativ.
- `calculate` har `u_value(layers, kind)`: ett uppskattat U-värde med λ-värdesmetoden, där reglar och isolering räknas som en zon och skikt utanför en ventilerad spalt bortses från. Material har typiska λ-värden, och det finns ett nytt material, skumglas (cellglasgranulat).
- Ritningstypsnittet har · och ett litet λ.
- Mått säger sin enhet: "4800" ritas som "4800 mm", och namnrutan säger "Mått i mm". Ett mått som redan har en enhet eller text ("2,1 m", "45°", "c600") ritas som det skrevs. `show_units: false` på en ritning lämnar bara noten i namnrutan. Varven skriver enheter vid varje tal i anmärkningar.
- En vinkels gradtal flyttas längs bågen, eller ut från den, när en linje går där det skulle stå, t.ex. en hängstolpe mitt i en nockvinkel. Det hamnar inte längre ovanpå linjen.

## 2.6.0 — 2026-10-28

- Vinklar på ritningar. Ett vinkelmått ritas som en båge med pilar mellan två ben och sitt gradtal ("38,7°"). Skriv "visa vinklarna" på en ritning, så sätter varvet ut hörnvinklarna. En skriven vinkel som skiljer sig från ritningen med mer än 2° blir en fråga.
- Tal kommer från kod, inte från Claudes huvud. Två nya verktyg, i varven och över MCP:
  - `measure` (MCP: `measure_drawing`) läser längder, areor och hörnvinklar från ritningen, i mm med skalan från de skrivna måtten.
  - `calculate` räknar ut ett uttryck på ett säkert sätt. Det täcker:
    - trigonometri i grader, hypotenusa och kateter, vilken triangel som helst från tre sidor
    - taklutning som grader, 1:x och procent
    - areor och volymer
    - vikt från de ungefärliga densiteter som nu finns i `materials.toml`
    - antal vid c/c-avstånd, längder att köpa, spill
    - mängdoperationer
- Ritningstypsnittet har √, så en uträknad längd som "√(3600² + 1800²) ≈ 4025 mm" ritas i sin helhet.
- En handritning som arkiverats som "Altan r00 skiss" ger sin ritning namnet "Altan" när ett varv körs på den.
- 18 nya ritningssymboler för småhusplaner, 33 sammanlagt:
  - el: elcentral, dubbeluttag, brandvarnare
  - VVS: WC, tvättställ, dusch, radiator, fallriktning
  - ventilation: tilluft och frånluft
  - kök: spis och kylskåp
  - bygg: trappa med gångriktning, plint, räcke
  - ritning: detaljhänvisning, revisionsmärke och revisionsmoln
- En symbolkatalog, `symbols.toml`, säger för varje symbol:
  - vad den betyder och vilka fack och ritningstyper som använder den
  - när en ritning behöver den
  - texten som skrivs bredvid den
  - hur den brukar se ut när den ritas för hand
  - vilka granskningsregler som gäller

  Varven läser handritade symboler med den ("N-pil", "GB", "fall 1:50"), och `lookup_knowledge` hittar dem.

## 2.5.1 — 2026-10-28

- Windows: ett varv på en lokal anteckningsbok som `C:\ritningar\Altan.rmdoc` ger nu ritningen namnet "Altan". Förut blev hela sökvägen namnet, och nästa varv misslyckades med "'NoneType' object has no attribute 'sketch'".

## 2.5.0 — 2026-10-28

- Revisionsvarven kan svensk byggpraxis. Claudes cachade referens innehåller nu:
  - termer och förkortningar, också handskrivna varianter ("gips 13" → Gips typ A 12,5)
  - material med de kvalitetsklasser en ritning måste ange (C24, NTR A/AB, gips typ A/F/H, betong C25/30 + XC2, EPS 100 …)
  - typiska småhuskonstruktioner (YV1, IV1, PL1, ALT1 …)
  - granskningsregler med källa: BFS 2024 (som ersatte BBR), PBL/PBF och elsäkerhetslagen. Praxisvärden och lovregler tas upp som frågor, aldrig som fel.
- Ett nytt verktyg, `lookup_knowledge`, returnerar hela poster med exakta värden och källor, både i varven och över MCP; `drawing_reference` innehåller sammanfattningen. Datan ligger i `src/rmink/knowledge/data/*.toml`; se `docs/knowledge.md`.
- Långa anmärkningar och ändringsrader i namnrutan radbryts i stället för att kapas vid 70 tecken.
- Ritningstypsnittet har §, –, ;, …, ≤, ≥, ≈, λ och É, så regelhänvisningar som "(BFS 2024:9 2 kap. 11 §)" ritas i sin helhet.

## 2.4.1 — 2026-10-27

- `/rounds`: filbläddraren öppnas i mappen `rmink`, och "Välj anteckningsbok" på en ritning öppnar den ritningens egen mapp.
- `/rounds`: bara en fel nyckel leder tillbaka till nyckelfrågan. En utgången reMarkable-anslutning visas nu som ett fel i stället för att logga ut i en slinga.
- `/rounds`: en långsam listning av en mapp du redan lämnat ersätter inte längre den mapp du öppnade.

## 2.4.0 — 2026-10-27

- Revisionsvarven arkiveras som en ritningspärm i ett byggprojekt:
  - varje ritning får sin egen mapp, `rmink/<ritning>/`, som bara innehåller revisionen att markera i
  - tidigare revisioner och den ursprungliga handritningen flyttas till `Tidigare/`
  - revisioner heter `Altan r03 · 2 frågor`: tvåsiffriga revisionsnummer gör att namnordning och tidsordning blir desamma, och antalet visar vilka revisioner som väntar på svar
  - rmink flyttar bara anteckningsböcker som ligger i mappen `rmink`
- Varje öppen anmärkning under ANMÄRKNINGAR får en SVAR-rad att skriva svaret på, och namnrutan visar revisionens datum.
- `/rounds` listar dina ritningar, var och en med sin senaste revision, öppna frågor, historik och "Kör nästa varv" med ett tryck. Nya handritningar väljs från mappen `rmink`, med hela filbläddraren som reserv.
- `rmink round Altan` kör nästa varv på ritningens senaste revision. `rmink draw --send` och MCP-verktyget `save_revision(send=True)` arkiverar revisioner på samma sätt.

## 2.3.1 — 2026-10-27

- `/rounds` sparar ritningar mellan varven i webbläsaren, så en driftsatt server behöver ingen databas. Upstash Redis används fortfarande när det är inställt.

## 2.3.0 — 2026-10-27

- Från handritning till digital ritning (experimentellt, ännu inte kontrollerat på en platta): läs tillbaka en handritad sida från en anteckningsbok eller reMarkable Cloud, låt Claude tolka den och få en digital revision med raka linjer, måttlinjer, symboler, teckenförklaring och namnruta. Markera i revisionen på plattan, så tar nästa varv bara upp dina nya markeringar. Färgplattor visar kategorier i färg; rm2 och Paper Pure använder linjetyper. MCP-verktyg: `read_sketch`, `drawing_reference`, `render_drawing_preview`, `save_revision`, `get_drawing`. Kommandoraden: `rmink sketch` och `rmink draw`. Se `docs/sketch-to-drawing.md`.
- `rmink cloud connect|ls|get|put`, och MCP-verktygen `cloud_connect` och `cloud_list`. Kommandoraden och MCP-servern sparar token i `~/.config/rmink/cloud.toml`.
- Anteckningsböcker kan ha mer än ett lager per sida. Utdata med ett lager är oförändrad.
- Revisionsvarv med Claude (experimentellt): `rmink round DOCUMENT` och, på en driftsatt server som är inställd för det, sidan `/rounds` bara för ägaren. Välj en anteckningsbok med markeringar, så skickas nästa digitala revision till plattan, med frågor som öppna anmärkningar på ritningen. Kräver `rmink[rounds]` och en Anthropic API-nyckel; ritningarna sparas i `~/.config/rmink/drawings` eller Upstash Redis.

## 2.2.1 — 2026-10-24

- Webbsidan: förhandsbilderna av skuggningen går ungefär dubbelt så fort, så de visas också för kamerafoton i Safari på iPhone. Om de ändå misslyckas säger remsan varför i stället för att försvinna.

## 2.2.0 — 2026-10-24

- Webbsidan: "Skicka till reMarkable" laddar upp anteckningsboken direkt till reMarkable Cloud, så att den synkas till plattan utan USB. Den använder [rmapi](https://github.com/ddvk/rmapi) (sätt `RMINK_RMAPI` eller ha `rmapi` i PATH; annars är knappen dold). Första gången frågar den efter en engångskod från my.remarkable.com; anslutningen sparas bara i webbläsaren. Anteckningsböckerna hamnar i *My files*, och ett upptaget namn får `_2`, `_3` och så vidare.

## 2.1.1 — 2026-10-11

- Webbsidan på mobilen: knappen "Ta ett foto" öppnar kameran, och fotot hamnar i fillistan som vilken uppladdning som helst. Det får namn efter datum och tid, eftersom iOS kallar varje kamerabild image.jpg.
- Webbsidan på mobilen: uppladdningsytan säger "Välj filer" i stället för "Släpp filer här".

## 2.1.0 — 2026-10-11

- Skuggning: foton och porträtt kan behålla sina gråtoner som prickar, ett raster, skraffering, korsskraffering eller blyertsstreck vars tryck följer tonen (`--shading`, `--shade-density`, `--shade-contrast`; samma inställningar på webbsidan och i MCP-verktygen).
- Webbsidan: remsan "Skuggning" visar det första fotot i varje stil sida vid sida; klicka på en för att se förhandsbilden och ladda ner den.
- Webbsidan: penna och linjetjocklek syns nu bredvid de andra inställningarna (tjockleken gick inte att ställa in förut).
- `rmink preview` tar `--pen`; MCP-verktygen tar `pen` och `width`.
- Streck kan bära tryck per punkt; förhandsbilden ritar blyerts ljusare vid lågt tryck.

## 2.0.6 — 2026-10-10

- Webbsidan: länkförhandsvisning. Startsidan har en titel, en beskrivning och en delningsbild (`/og.jpg`), så en länk till rmink på LinkedIn och andra sajter visar ett kort i stället för bara "rmink".

## 2.0.5 — 2026-10-10

- Webbsidan: en knapp bredvid stödknappen öppnar filmen i en dialogruta (i dag "Se filmen"). `/?demo` öppnar den när sidan laddas. Sätt `RMINK_DEMO_URL=""` för att dölja den.
- Webbsidan på mobilen: en ensam förhandsbild använder hela bredden.

## 2.0.4 — 2026-10-10

- Webbsidan på mobilen: förhandsbilden kommer direkt efter fillistan i stället för under alla inställningar, med ett mindre tomt läge och två förhandsbilder per rad.

## 2.0.3 — 2026-10-10

- Stöd rmink med 100 kr: en Stripe-länk på webbsidan (knapp, en not som går att stänga efter nedladdningar, sidfot), i `rmink web` och i README. Sätt `RMINK_SUPPORT_URL=""` för att dölja den, till exempel i en fork.

## 2.0.2 — 2026-10-10

- Rättning: nedladdningar från webbsidan serveras som `application/octet-stream` i stället för `application/zip`. Safari på macOS packade upp anteckningsboken till en mapp, och när den mappen zippats igen kunde plattan inte ta emot den.
- Nytt kommando `rmink repair` och valet "Laga en anteckningsbok" på webbsidan. De gör en sådan omzippad mapp till en fungerande `.rmdoc` igen.

## 2.0.1 — 2026-10-10

- Webbsidan: stora foton krymps i webbläsaren före uppladdningen (högst 3200 px, som JPEG). Uppladdningarna går fortare, och fotona ryms inom storleksgränsen för anrop i driftsatta installationer.
- Webbsidan: ett tydligt meddelande när uppladdningen är över serverns gräns.
- Färdig Vercel-driftsättning i `deploy/vercel/`; se `docs/hosting.md`.

## 2.0.0 — 2026-10-10 — rmink

Omskrivet som `rmink`, en omvandlare i ren Python.

- Skriver riktiga `.rm` **v6**-sidor via rmscene. drawj2d och Java behövs inte längre.
- Ny indata: foton och bilder i PNG/JPG/WebP/TIFF/HEIC, och SVG. Skannade PDF:er upptäcks automatiskt.
- Mittlinjeföljning: handstil blir enkla streck, med linjebredden bevarad.
- Färgstöd för Paper Pro och Paper Pro Move: färgerna grupperas och läggs på pennpaletten.
- Profiler för rM2, Paper Pure, Paper Pro och Paper Pro Move, plus kommandot `calibrate`. Utdatan provades på en reMarkable 2: anteckningsböckerna öppnas, och suddning, lasso och streckbredd fungerar. Pure, Pro och Move är fortfarande märkta beta.
- Nya kommandon: `convert`, `preview`, `inspect`, `devices`, `calibrate`, `mcp`.
- MCP-server och Claude-skill.
- Licensierat under AGPL-3.0-or-later. En valfri stödlänk (Stripe-betalningslänk via `RMINK_SUPPORT_URL`) visas på webbsidan och i README.
- Webbsida (`rmink web`) med dra och släpp, direkt förhandsbild och nedladdning. Den levereras med en Dockerfile och inställbara gränser för drift.
- Rättningar: filnamn förstörs inte längre av `strip(".pdf")`; `sizeInBytes` fylls nu i; författar-UUID:t i `.content` stämmer med sidorna; inga relativa sökvägar till mallar eller utdata längre.

## 1.1.0

- Stöd för Windows tillagt
- pdf2image ersatt med PyMuPDF

## 1.0.0

- Första utgåvan (bara Linux)
