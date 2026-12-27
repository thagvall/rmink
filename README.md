# rmink

**Gör bilder, foton av handstil, SVG-filer, logotyper och PDF:er till riktigt,
redigerbart reMarkable-bläck.**

De flesta verktyg lägger en bild *bakom* dina anteckningar. rmink skriver riktiga
pennstreck (`.rm` v6, formatet i firmware 3.x) i en `.rmdoc`-anteckningsbok. På
plattan kan du därför sudda en del av en omvandlad ritning, ringa in ett ord och
flytta det, eller färga om ett diagram.

| Indata | Vad som händer |
|---|---|
| Foto eller skanning av handstil, handritningar, whiteboardtavlor | Skuggor i papperet tas bort, bläcket tunnas till ett skelett och varje linje blir **ett streck längs sin mitt**, med linjens bredd |
| Logotyper, ikoner, illustrationer (PNG/JPG) | Färgerna grupperas och läggs på plattans pennfärger. Tunna linjer följs; fyllda ytor får kontur och skraffering |
| Vektor-PDF / SVG | Banorna blir streck direkt. Textens tecken får kontur och fylls |
| Skannad PDF | Upptäcks automatiskt och följs som ett foto |

Plattor som stöds: **reMarkable 2**, **Paper Pure**, **Paper Pro** (färg)
och **Paper Pro Move** (färg).

## Installera

```bash
pip install rmink            # eller kör utan att installera: uvx rmink ...
pip install 'rmink[mcp]'     # + MCP-server för Claude och andra agenter
pip install 'rmink[heic]'    # + HEIC-foton från iPhone
```

Alla kommandon fungerar också utan att något installeras: `uvx rmink convert notes.jpg`
(kräver [uv](https://docs.astral.sh/uv/)).

## Använda

```bash
rmink convert notes.jpg                          # -> notes.rmdoc för reMarkable 2
rmink convert logo.png -d pro --preview logo.png # färg, plus en förhandsbild i PNG
rmink convert paper.pdf --pages 1-3 --fit width -o paper.rmdoc
rmink convert a.jpg b.jpg c.pdf --name "Vecka 41" # flera filer -> en anteckningsbok
rmink preview ritning.jpg -o preview.png         # bara förhandsbild, ingen anteckningsbok
rmink inspect paper.rmdoc                        # sidor, streck, pennor, färger
rmink repair broken.rmdoc.zip                    # laga en anteckningsbok som en Mac packat upp och zippat om
rmink devices                                    # plattornas profiler
rmink calibrate -d pro                           # linjalsida för att kontrollera skalan
```

Användbara flaggor: `--mode auto|vector|centerline|outline`,
`--colors auto|mono|N`, `--pen fineliner|ballpoint|marker|pencil`,
`--width <px>`, `--fill hatch|outline|none`, `--threshold auto|0-255`,
`--simplify <px>`, `--max-points <n>`.

**Skuggning.** Foton och porträtt kan behålla sina gråtoner:
`--shading stipple` (prickar, tätare där det är mörkare), `halftone` (ett raster
med växande prickar), `hatch` (linjer, tätare där det är mörkare), `crosshatch`
(fler linjeriktningar där det är mörkare) eller `pencil` (blyertsstreck vars tryck
följer tonen). Justera med `--shade-density` och `--shade-contrast`. Webbsidan
visar en liten förhandsbild av varje stil sida vid sida, så att du kan välja en
innan du laddar ner. Kör `rmink convert --help` för hela listan.

### Webbsidan

```bash
pip install 'rmink[web]'
rmink web                     # öppnar http://localhost:8765
```

Släpp filer på sidan, välj platta och inställningar, så uppdateras förhandsbilden
medan du ändrar. När det ser rätt ut laddar du ner `.rmdoc`-filen.

Vill du köra den åt andra driftsätter du `deploy/vercel/` på Vercel (se [drift](https://github.com/thagvall/rmink/blob/main/docs/hosting.md)), eller använder den medföljande `Dockerfile`
(`docker build -t rmink . && docker run -p 8765:8765 rmink`). Gränserna per
anrop kan skärpas med `RMINK_MAX_UPLOAD_MB`, `RMINK_MAX_FILES`,
`RMINK_MAX_PAGES`, `RMINK_TIMEOUT_S` och `RMINK_CONCURRENCY`; se
`src/rmink/web/__init__.py`. Uppladdade filer raderas så snart anropet är klart.

**Få över den till plattan:** anslut plattan med USB, slå på
*Settings → Storage → USB web interface*, öppna <http://10.11.99.1> och dra in
`.rmdoc`-filen (gräns 100 MB). Du kan också dra in den i reMarkables datorapp.

**Eller skicka den genom reMarkable Cloud:** om
[rmapi](https://github.com/ddvk/rmapi) är installerat (eller `RMINK_RMAPI` pekar
på det) visar webbsidan knappen *Skicka till reMarkable*. Första gången frågar
den efter en engångskod från <https://my.remarkable.com/device/browser/connect>;
anslutningen sparas i din webbläsare. Anteckningsböckerna hamnar överst i
*My files*.

Om en Mac gjorde nedladdningen till en mapp eller en `.zip` och plattan inte
vill ta emot den kör du `rmink repair` på den, eller använder *Laga en
anteckningsbok* på webbsidan.

## Använda med Claude

**MCP-server** (Claude Code, Claude Desktop, vilken MCP-klient som helst):

```bash
claude mcp add rmink -- uvx --from 'rmink[mcp]' rmink mcp
```

Verktyg:

- `preview_ink` ger en PNG, så att modellen kan titta på resultatet och justera inställningarna före omvandlingen.
- `convert_to_rmdoc` skriver anteckningsboken.
- `inspect_rmdoc`, `list_devices` och `calibration_sheet`.

**Skill:** kopiera `skills/rmink/` till `~/.claude/skills/`. Den tar upp val av
läge, varvet förhandsbild → justera → omvandla, och hur filen förs över.

## Arbetsböcker

Claude skriver en arbetsbok om ett ämne: en PDF i plattans sidformat med länkad
innehållsförteckning, korta avsnitt och linjerade svarsrutor. Du skriver svaren
för hand. Nästa varv läser varje ruta, låter Claude skriva av den ord för ord,
rättar mot Claudes lösning och skickar en ny revision med svaren satta som
PDF-text och en resultatsida sist. Handstilen tas antingen bort eller ligger
kvar i ett dolt lager. Lösningarna ligger i det dolda lagret "Facit", från
början i övningsläge eller efter rättningen i ett prov. Frågor kan också vara
flervalsfrågor ("välj ett" eller "välj alla som stämmer"). rmink läser och
rättar kryssen självt. I övningsläge ger ett fel svar en ledtråd och ett nytt
försök, upp till tre sammanlagt.

```bash
rmink workbook new "Bråk för årskurs 5" --name Bråk --mode test   # kräver rmink[rounds]
rmink workbook round Bråk --ink keep
```

MCP-verktygen är `create_workbook`, `read_workbook` och `save_workbook_answers`.
Ägarens sida `/rounds` kan göra samma sak. Detaljerna står i
[docs/workbook.md](https://github.com/thagvall/rmink/blob/main/docs/workbook.md).

## Ark och fältrundor

Lägg en PDF av vilken storlek som helst på plattan, skriv på den och få tillbaka bläcket på originalfilen:

```bash
rmink sheet send plan.pdf --send                       # översikt och rutor i rmink/Ark/
rmink sheet pull "/rmink/Ark/plan" plan.pdf            # plan med bläck.pdf, bläcket som anteckningar

rmink sheet points "/rmink/Ark/plan" "plan med bläck.pdf" -o punkter   # numrerade punkter, bilder
# fyll i texten i punkter/points.json, eller låt en assistent göra det genom MCP
rmink sheet punch punkter/points.json "plan med bläck.pdf"             # kommentarer och en CSV-lista

rmink sheet status-send punkter/points.json "plan med bläck med punkter.pdf" --ansvariga "El,VVS" --send
rmink sheet status-pull "/rmink/Ark/plan status" punkter/points.json "plan med bläck med punkter.pdf"
```

En digital ritning kan gå åt andra hållet, ut på ett ark i sann skala, med alternativ som lager att växla mellan:

```bash
rmink sheet drawing garage.json --paper a3     # garage.pdf, största standardskala som får plats
```

Skalan kommer från de skrivna måtten, så arket är lika exakt som de är. Arket förklarar sina symboler och linjetyper i en teckenförklaring bredvid namnrutan.

På ett ark med skala mäter pennan: ett rakt streck är en längd, ett litet kryss eller en ring är ett av något.

```bash
rmink sheet measure "/rmink/Ark/garage" "garage med bläck.pdf"   # mått, antal och en CSV-lista
```

På en ritning från `rmink sheet drawing` får en längd längs en vägg väggens kategori, och ett kryss på en symbol räknas som den symbolen, med symbolens id i Open PDF Studios bibliotek och dess IFC-klass i listan. Längderna är som de ritades för hand; på rm2 blev en vägg på 6000 mm, ritad på översikten, 6043 mm.

Plattans sidor ligger som arken gör, så en liggande ritning fyller den vridna plattan och behöver färre rutor; tomma marginaler får inga. Namnrutan eller teckenförklaringen i nedre högra hörnet klistras in bredvid varje ruta, eller får en egen sida när den skulle bli för liten att läsa där. Översikten visar med en streckad linje vad som togs för den; `--legend x0,y0,x1,y1` (mm) eller `--legend none` ersätter gissningen, och `--orientation` riktningen.

PDF:en förblir en vanlig PDF. Bläck, lager, kommentarer, status, mått och antal öppnas i [Open PDF Studio](https://github.com/OpenAEC-Foundation/open-pdf-studio) (provat med 2026.45.0), som kan ta arket vidare till DXF. Bara rm2 är provad på en platta. Att läsa kryssen kräver ingen modell; handstilen behöver någon som läser den.

## Formulär för intervjuer (rmink konsult)

Ett formulär är en länkad PDF där markeringens plats är svaret: ett kryss på en skala är läget i dag, en ring är dit man vill. Skalor för pengar, tid och resurser, en matris för värde mot insats, ett radardiagram och en tidslinje läses tillbaka som tal utan modell; bara handstil behöver någon som läser den. Nästa revision visar svaren som diagram att bekräfta eller rätta.

```bash
rmink form selftest                    # ritar kända värden som bläck och läser tillbaka dem
rmink form catalog --send              # Metodkatalogen: alla sätt att fråga, med ett exempel och en kopia att prova
rmink --via usb form new KUND saljpipeline --ai-doctor ~/ai-doctor --send
rmink --via usb form read KUND -o las/ # värden, bilder av handstilen och r02
rmink form save las/ --ai-doctor ~/ai-doctor
```

En kunds formulär tar sina frågor och branschens referensvärden från en [ai-doctor](docs/forms.md#ai-doctor)-mapp och skriver tillbaka svaren dit som filer. Det skickas aldrig genom reMarkable Cloud: bara över kabeln eller till en mapp. Metodkatalogen är provad på en rm2 över kabeln; en hel kundrunda är det inte. Se [docs/forms.md](docs/forms.md).

## En kalender att skriva i (rmink kalender)

En års-, månads-, vecko- och dagsida för de månader du ber om, länkade till varandra: bakåt, framåt och uppåt längs toppen, och flikar för grannarna längs högerkanten. Skriv en bokning på en dags timrad, så trycks den i nästa revision; ett streck nedåt i den smala kolumnen bredvid timmarna ger dess längd. Uppgifter har en ruta att kryssa när de är klara, och ett rakt streck genom tryckt text tar bort den. Kryss, längder och strykningar läses utan modell; bara handstil behöver någon som läser den. Bläck som inte läses ligger kvar på sin sida.

```bash
rmink planner selftest
rmink --via usb planner new --from 2026-12 --to 2027-02 --send   # 108 sidor
rmink --via usb planner read -o las/                             # markeringar och bilder av handstilen
rmink --via usb planner read -o las/ --texts texter.json --send  # nästa revision, och kalender.json
```

Bokningar på samma tid står sida vid sida som ramar på dagen: hel ram när den är bekräftad, streckad när den är preliminär, blek när den är avböjd. Provat på en rm2 över kabeln, utom de ramarna, ett streck genom en bokning och veckans streck. Synk med andra kalendrar är inte byggd. Se [docs/planner.md](docs/planner.md).

## En karta att fråga (rmink karta)

En karta att rita på: dra ett streck mellan två punkter och få fågelvägen och två vägar längs gatorna tillbaka på plattan. Frågan, med ditt eget bläck, och svaret blir ett eget dokument, och kartan är en master som aldrig ändras. Ringa in den väg du väljer. En ritad väg får sin längd, och kryss, rutor och pilar blir poster med plats. Avstånden räknas på datorn från en kartfil med OpenStreetMap-data.

```bash
rmink --via usb karta ny Kungsholmen --kartdata kungsholmen.pmtiles --send
rmink --via usb karta sverige --send     # hela landet; en ring hämtar en detaljkarta
rmink --via usb karta svara --vakta      # rita, så kommer svaren
```

Se [docs/karta.md](docs/karta.md).

## En arkitekturmodell som pärm (rmink sigurd)

En modell ur [Sigurd](https://app.eaops.se/), sparad som JSON, blir en länkad pärm: Start, vyerna som bilder, typerna och relationstyperna, en sida per nod, A–Ö, taggar och status. En nod i en vy leder till nodens sida; där står vad den hänger ihop med och en rad per relation som leder till noden i andra änden. En vy som är större än sidan får en översikt och en sida per del. Gråtoner och mönster står för Sigurds färger.

```bash
rmink sigurd ny modell.json -o parm.pdf        # titta på datorn
rmink --via usb sigurd ny modell.json --send   # till rmink/Sigurd/<modell>/ på plattan
```

Pärmen går över kabeln eller till en mapp, och till reMarkables moln bara med `--moln`. Den är till för att läsa: att markera med pennan och få ändringarna tillbaka till Sigurd är inte byggt. Inte provat på en platta. Se [docs/sigurd.md](docs/sigurd.md).

## En planritning i 3D (rmink 3d)

En sparad planritning blir en 3D-modell med väggar, dörrar, fönster och golv i ritningens mått. Det ritningen inte säger, som vägghöjden, antas och skrivs ut. Modellen är till för att titta på, inte att bygga efter.

```bash
rmink 3d Bastu        # en OBJ-fil, och samma modell för 3D Builds i Claude
```

Se [docs/3d.md](docs/3d.md).

## Teckna från många vinklar (rmink konst)

En 3D-modell blir en bok att teckna i: huvudet, kroppen, ställningar, djur, växter och fåglar, ritade från många håll. Varje vy är pennstreck som går att sudda, flytta och rita om, med konturer, skuggor och hjälplinjer på egna lager.

```bash
rmink konst bok --pdf                          # huvudet, och en PDF att titta på
rmink konst bok --bok rorelser --poser faglar  # femton fåglar
```

Se [docs/konst.md](docs/konst.md).

## Utan reMarkable Cloud, och plugins

Varven ovan (ritningar, arbetsböcker, ark) behöver någonstans att lämna en anteckningsbok
och hitta den igen. Som standard är det reMarkable Cloud. Utan abonnemang kan det vara
plattan själv över USB-kabeln, eller en mapp på din dator:

```bash
rmink transport use usb                          # plattans USB-gränssnitt, med kabeln i
rmink transport use folder:~/Documents/rmink     # eller, för ett kommando: rmink --via folder:PATH ...
rmink sheet send ritning.pdf --send              # hamnar i ~/Documents/rmink/rmink/Ark/
```

Över USB läser och skriver rmink direkt på plattan, men gränssnittet kan inte skapa eller
flytta mappar: du skapar `rmink/Ark` och varje ritnings mapp på plattan för hand, och
tidigare revisioner ligger kvar där de är. En mapp är bara en överlämningsplats: du bär
själv `.rmdoc`-filerna mellan den och plattan (USB-gränssnittet, ett synkverktyg, en egen
server), eller installerar en transport som gör det.

Andra paket kan ge rmink delar: transporter, innehållspaket (kunskap, symboler
och arbetsboksgrupper som TOML, ingen kod), filformat in och ut, kommandon och MCP-verktyg.
`rmink plugins` listar det som är installerat. Dina egna kunskapsfiler i
`~/.config/rmink/knowledge/` läses ovanpå de inbyggda. Se
[docs/plugins.md](https://github.com/thagvall/rmink/blob/main/docs/plugins.md) och
exemplet i [examples/rmink-plugin-exempel](https://github.com/thagvall/rmink/tree/main/examples/rmink-plugin-exempel).

## Så fungerar det

```
indata ─► inläsning ─┬─ vektor (PDF→SVG med text som banor, SVG) ─► banor → streck, fyllningar → kontur + skraffering
                     └─ raster (foton, skanningar, bilder)
                           bakgrundsutjämning + Otsu/Sauvola → bläckmask
                           färggruppering (CIELAB k-means) → plattans palett
                           per del: tunn → skelettgraf → mittlinjestreck (+ bredd)
                                    tjock → konturer + skraffering
                           valfri skuggning: tonkarta → prickar / raster / skraffering / blyertstryck
        ─► förenkla (RDP), jämna ut (Chaikin), kedja, läsordning, punktbudget
        ─► .rm v6 via rmscene ─► .rmdoc (content/metadata/thumbnails)
```

Diagram över hela appen och kunskapsbasen för bygg (byggda från koden) finns i
[`docs/diagrams/`](docs/diagrams/README.md).

Kodens upplägg: `src/rmink/` innehåller `ingest/`, `extract/`, `geometry/`,
`color/`, `writer/rm_v6.py`, `package/rmdoc.py`, `render/preview.py`, `api.py`,
`cli.py`, `mcp_server.py` och `web/` (FastAPI plus statiska sidor).

## Om plattorna

Koordinatsystemet i reMarkable 2 är välkänt: 1404×1872, med x mätt från sidans
mitt. De andra profilerna antar samma scenenhet på en större yta och är märkta
*beta* tills det är bekräftat på en riktig platta. Skriv ut
`rmink calibrate -d <device>` och mät; om det avviker ersätter du profilen i
`~/.config/rmink/devices.toml`:

```toml
[pro]
ink_scale = 0.99
```

Se [docs/device-acceptance.md](https://github.com/thagvall/rmink/blob/main/docs/device-acceptance.md) för checklistan på plattan.

## Utveckling

```bash
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest            # enhets-, tur-och-retur-, trohets-, CLI- och MCP-tester
python examples/make_examples.py
```

Utgåvor: se [docs/releasing.md](https://github.com/thagvall/rmink/blob/main/docs/releasing.md).

Trohetstesterna ritar upp den *inlästa* utdatan och jämför den med källans
bläck, med kontroll av precision och täckning inom 3 px. På så sätt täcker
testerna både skrivaren och linjeföljningen.

## Stöd

rmink är gratis, och det kommer inte att ändras. Om det sparar tid åt dig och du
vill säga tack kan du [stödja det med 100 kr](https://buy.stripe.com/7sY4gy4b1aQo0iI0SB1sQ00) via Stripe.
Pengarna betalar webbtjänsten och fortsatt utveckling. Att stjärnmärka
repot och berätta hur det fungerar på din platta i ett
[ärende](https://github.com/thagvall/rmink/issues) hjälper också mycket.

## Licens

rmink är fri programvara under [GNU AGPL-3.0](https://github.com/thagvall/rmink/blob/main/LICENSE) eller senare. Det
krävs av PyMuPDF, som är AGPL. Om du kör en ändrad version som webbtjänst
måste du erbjuda dess källkod till dem som använder den.
Driftsatta instanser sätter `RMINK_SOURCE_URL` så att sidfoten länkar till källkoden.

Inte knutet till eller godkänt av reMarkable AS. "reMarkable" är ett varumärke
som tillhör reMarkable AS.

## Historik

Projektet började som [`pdf2rmnotebook`](https://github.com/simon-rechermann/py_pdf2rmnotebook) av Simon Rechermann, ett skal runt drawj2d som skrev
v5-sidor med enbart svart fineliner. Den versionen lever kvar under taggen `v1.1.0`.
rmink 2.0 ersätter den med ett flöde i ren Python: ingen Java, v6-utdata, färg,
bildindata, mittlinjeföljning och ett gränssnitt för agenter.
