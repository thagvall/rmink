# Plugins, innehållspaket och transporter

rmink kan byggas ut utifrån på två sätt:

- **Ett innehållspaket** är en mapp med TOML-filer: kunskap, symboler och arbetsboksgrupper. Det behöver ingen kod.
- **En plugin** är ett Python-paket som ger en eller flera delar: en transport, ett innehållspaket, ett filformat in eller ut, ett kommando eller MCP-verktyg.

Diagrammet [docs/diagrams/teknik/20-plugin-och-transporter](diagrams/teknik/20-plugin-och-transporter.svg) visar delarna, var de fäster och tre exempel.

Det finns ett fungerande exempel på varje del i [`examples/rmink-plugin-exempel`](../examples/rmink-plugin-exempel). Kopiera det och behåll det du behöver.

```bash
rmink plugins                 # vad som är installerat, och om varje del går att läsa in
rmink plugins check FOLDER    # kontrollera ett innehållspaket
RMINK_NO_PLUGINS=1 rmink ...  # kör utan någon av dem
```

## Utan reMarkable Cloud: transporter

En transport är stället där rmink lämnar anteckningsböcker och hämtar dem: ett träd av mappar med en `.rmdoc` per anteckningsbok. Ritningar, arbetsböcker och ark går sina varv på samma sätt över vilken som helst av dem, med samma sökvägar `rmink/...`.

| Transport | Anges som | Vad det är |
|---|---|---|
| reMarkable Cloud | `cloud` | Standard när `rmink cloud connect` har körts. Kräver [rmapi](https://github.com/ddvk/rmapi). |
| Kabeln | `usb` | Plattans USB-gränssnitt på 10.11.99.1. Inget abonnemang. Det kan inte skapa eller flytta mappar; se nedan. |
| En mapp | `folder:PATH` | `/rmink/Bygg/Altan/Altan r02` är `PATH/rmink/Bygg/Altan/Altan r02.rmdoc`. |
| Från en plugin | `NAME:ARG` | Det som pluginen ger. |

Välj en för gott, eller för ett kommando:

```bash
rmink transport use folder:~/Documents/rmink    # sparas i ~/.config/rmink/config.toml
rmink --via folder:~/Documents/rmink sheet send ritning.pdf --send
RMINK_TRANSPORT=folder:~/Documents/rmink rmink mcp
rmink transport list                            # de transporter som finns, och den som används
rmink transport ls /rmink
```

`--via` står före kommandot. Ordningen är `--via` eller `$RMINK_TRANSPORT`, sedan det sparade valet, sedan molnet när det är anslutet.

**Mappen är en överlämningsplats, inte en anslutning till plattan.** rmink lägger `Altan r02.rmdoc` i mappen och räknar med att hitta anteckningsboken du skrev i där igen under samma namn. Vad som bär filerna mellan mappen och plattan avgör du: ett synkverktyg, en egen server eller att dra in dem i USB-gränssnittet. Vill du att rmink pratar med plattan själv utan molnet använder du `usb`.

### Över kabeln: `usb`

Koppla in plattan, väck den och slå på *Settings → Storage → USB web interface* (heter *USB connection* i nyare systemprogramvara). Sedan:

```bash
rmink --via usb transport check     # svarar den, och kan den lämna ut anteckningsböcker?
rmink transport use usb             # använd den till allt; usb:HOST för en annan adress
```

Gränssnittet listar mappar, lämnar ut en anteckningsbok som `.rmdoc` (systemprogramvara 3.9 och senare) och tar emot en uppladdning till en mapp. Det kan inte skapa, flytta, döpa om eller ta bort något, så:

- **Skapa mapparna på plattan själv.** När en saknas stannar rmink och säger vilken (`Make the folder "/rmink/Ark" on the tablet`). En ritning behöver `rmink/Bygg/<namn>`, ett ark `rmink/Ark`.
- **Inget flyttas till `Tidigare`.** Efter ett varv ligger anteckningsboken som lästes kvar bredvid den nya revisionen, och rmink loggar att den inte kunde flyttas.
- **Två anteckningsböcker kan ha samma namn** på plattan; rmink läser den som ändrades senast.
- Filer över 100 MB nekas, precis som gränssnittet gör.

Uppmätt på en rm2: en uppladdning hamnar i den mapp som listades senast, och plattan döper den efter namnet inuti arkivet, som rmink sätter. En ritning gick två varv där över kabeln: handritningen upp, r01 tillbaka med handstil, r02 upp. Gränssnittet är dokumenterat av sina användare, inte av reMarkable, och kan ändras med plattans programvara.

Webbappen på nätet skickar bara genom molnet. Transporter är till för kommandoraden och MCP-servern, som körs på din egen dator.

### Skriva en transport

En transport är ett objekt med sex metoder. Sökvägarna är absoluta, med `/` mellan mapparna, och en anteckningsboks sökväg har inget filnamnstillägg.

```python
from pathlib import Path
from rmink.transport import Entry, ExistsError, NotFoundError, TransportError

class MyTransport:
    name = "mine"

    def ls(self, path: str = "/") -> list[Entry]: ...   # Entry(name, folder); NotFoundError när sökvägen saknas
    def get(self, path: str) -> bytes: ...              # anteckningsboken som .rmdoc-byte
    def put(self, file: Path, folder: str = "/", name: str | None = None) -> str: ...
    def mkdir(self, path: str) -> None: ...             # föräldern måste finnas; finns den redan är det bra
    def mv(self, src: str, dst: str) -> None: ...       # ExistsError när dst är upptaget
    def rmdir(self, path: str) -> None: ...             # bara tomma mappar

def open(arg: str) -> MyTransport:                      # det som följer efter "mine:"
    return MyTransport(arg)
```

```toml
[project.entry-points."rmink.transports"]
mine = "rmink_mine:open"
```

Det rmink räknar med:

- `put` returnerar namnet som användes. När namnet är upptaget används `name_2`, `name_3` och så vidare; inget skrivs över.
- `ls` på en mapp som inte finns ger `NotFoundError`; rmink skapar då mapparna en i taget med `mkdir`.
- `mv` flyttar en anteckningsbok eller en hel mapp och ger `ExistsError` när målnamnet är upptaget; rmink provar då nästa namn.
- Fel är `TransportError` eller en underklass, med ett meddelande som kan visas för användaren. Allt annat är ett fel i transporten.
- En transport får filerna, aldrig användarens reMarkable-token.

`rmink.transport.FolderTransport` gör allt detta för en katalog. En transport som kan montera eller packa upp sitt träd någonstans kan lämna arbetet till den, som exemplets `zip:`-transport gör på trettio rader.

## Innehållspaket

```
my-pack/
  pack.toml            name, version, description, api = 1
  knowledge/*.toml     filnamnen och tabellerna i src/rmink/knowledge/data
  workbook/*.toml      [[group]]-tabeller som i src/rmink/workbook/data/skola.toml
```

Paket läses ovanpå det rmink levereras med, senare över tidigare:

1. paket med en ingångspunkt `rmink.packs`,
2. mapparna i `~/.config/rmink/packs/`,
3. dina egna lösa filer i `~/.config/rmink/knowledge/` och `~/.config/rmink/workbook/` (ingen `pack.toml` behövs).

En post med samma `id` som en som redan finns ersätter den; alla andra läggs till. Varje post från ett paket bär fältet `pack` med paketets namn, som `lookup_knowledge` visar, så att det syns var ett faktum kom ifrån.

**Kunskap.** Filerna är `terms`, `drawing_standard`, `symbols`, `materials`, `assemblies`, `rules`, `markup`, `hatches` och `process`. En post behöver alla fält som samtliga rminks egna poster i den tabellen har, och det den hänvisar till (ett materials skraffering, en konstruktions material, en symbols regler) måste finnas. `rmink plugins check` rapporterar vad som saknas. Vid körning utelämnas en felaktig post med en varning, så ett trasigt paket stoppar aldrig ett varv.

**Symboler.** En `[[symbol]]` i `knowledge/symbols.toml` med `paths` ritas som en inbyggd: på sidan, i teckenförklaringen och som SVG för Open PDF Studios bibliotek. `paths` är en lista med polylinjer i enhetsrutan, x och y från -0.5 till 0.5 med y nedåt:

```toml
[[symbol]]
id = "sauna_heater"
name = "Bastuaggregat"
# ... de övriga fälten i symbols.toml ...
paths = [
    [[-0.4, 0.0], [0.4, 0.0], [0.4, 0.5], [-0.4, 0.5], [-0.4, 0.0]],
    [[0.0, -0.1], [0.1, -0.25], [0.0, -0.4], [0.1, -0.5]],
]
```

**Arbetsboksgrupper.** En `[[group]]` med sina `[[group.topic]]`-tabeller blir en grupp i rmink skola: en mapp under `rmink/Skola/` och moment med beskrivningar för Claude.

Vill du leverera ett innehållspaket som ett Python-paket pekar du ingångspunkten på paketet som innehåller `pack.toml`:

```toml
[project.entry-points."rmink.packs"]
exempel = "rmink_exempel"
```

## Filformat

**In.** En importör läser en filtyp som rmink inte känner till och returnerar sidor. Den får namn efter filnamnstillägget.

```python
from rmink.ingest import RasterSource, VectorShape, VectorSource

def load(path, mode, pages=None) -> list[VectorSource | RasterSource]: ...
```

```toml
[project.entry-points."rmink.importers"]
geojson = "rmink_exempel:load_geojson"
```

En `VectorSource` har bredd och höjd och former med y nedåt; `px_per_unit_at_dpi` säger hur stor en enhet är (standard är punkter, 1/72 tum). Därefter tar `rmink convert file.geojson`, webbsidan och MCP-verktygen den nya typen. Ge `ValueError` med ett meddelande till användaren när filen inte går att läsa.

**Ut.** En exportör gör om en digital ritning (`rmink.drawing.model.Drawing`) till ett annat programs format. Den får namn efter formatet och returnerar `bytes` eller `str`.

```toml
[project.entry-points."rmink.exporters"]
geojson = "rmink_exempel:export_geojson"
```

```bash
rmink export Altan --format geojson -o altan.geojson
```

`pdf` och `svg` är inbyggda. MCP-verktyget är `export_drawing`.

## Kommandon och MCP-verktyg

```toml
[project.entry-points."rmink.commands"]
exempel = "rmink_exempel:app"          # en typer.Typer, eller en vanlig funktion: `rmink exempel`

[project.entry-points."rmink.mcp_tools"]
exempel = "rmink_exempel:register"     # register(server) lägger till verktyg med @server.tool()
```

## Regler för alla plugins

- **Inbyggda namn står kvar.** En plugin kan inte ersätta `cloud`, `folder` eller `usb`, `.pdf`, exporten `pdf` eller `rmink convert`. Paketdata är undantaget: samma `id` ersätter med avsikt.
- **Inget importeras förrän det används.** `rmink convert` importerar inte din transport. Håll importer av tunga bibliotek inne i de funktioner som behöver dem.
- **En plugin som misslyckas hoppas över** med en varning; `rmink plugins` säger varför.
- **`rmink.plugins.API_VERSION` är 1.** Det täcker ingångspunkternas grupper, metoderna i `Transport`, paketens upplägg och importörernas och exportörernas signaturer ovan. De ändras inte utan att numret ändras; ett paket säger vilken version det skrevs för med `api = 1`. Allt annat i `rmink.*` är internt och kan ändras mellan utgåvor.
- **Döp paket till `rmink-<namn>`** på PyPI så att de går att hitta.
- **En plugin är kod som körs som du.** Installera bara det du litar på, som med alla Python-paket. Ett innehållspaket i `~/.config/rmink/packs/` är data och kör ingenting.
