# Drift av webbsidan

## Vercel

Mappen `deploy/vercel/` är ett färdigt Vercel-projekt. Det kör den släppta
rmink-version som är låst i `requirements.txt` som en Python-funktion
(cirka 300 MB; gränsen är 500 MB), i Stockholmsregionen (`arn1`).

1. Vercels kontrollpanel: **Add New… → Project → Import** `thagvall/rmink`.
2. Sätt **Root Directory** till `deploy/vercel`. Låt den upptäckta
   ramverksinställningen stå kvar (FastAPI/Python) och klicka **Deploy**.
3. Valfritt, under *Settings → Environment Variables*:
   - `RMINK_SUPPORT_URL`: Stripe-betalningslänken; visar stödknappen
   - `RMINK_SOURCE_URL`: är GitHub-repot om inget anges
   - `RMINK_DEMO_URL`: filmen bakom "Se filmen"; är filmen på
     rmink.vercel.app om inget anges, `""` döljer den
4. Valfritt: lägg till en egen domän under *Settings → Domains*.

Hobby-planen räcker till att börja med. Den ger cirka 4 timmar aktiv
CPU i månaden, och en omvandling tar 1–6 s. Att be om gåvor är tillåtet
på Hobby; att sälja är det inte.

**Två delar, två sätt att uppdatera.** De publika sidorna är statiska filer i
`deploy/vercel/public/` och går live vid push. Startsidan, `/skola`,
`/bygg` och `/filmer` skapas av `promo/site/build.py`; `site.css` och `site.js` är
skrivna för hand. Verktyget på `/app` och `/rounds` kommer från rmink-paketet.
`vercel.json` skickar `/` till `home-sv.html`, så överallt annars (`rmink web`,
Docker) är `/` fortfarande verktyget. `/filmer` samlar filmerna med berättarröst i telefonformat; `python promo/site/build.py --films` kopierar dem från `promo/out` och tar en stillbild ur varje, och `/filmer?film=<id>` öppnar en film direkt.

**Uppdatera verktyget:** släpp en ny version till PyPI, höj versionen i
`deploy/vercel/requirements.txt` och pusha. Vercel driftsätter om automatiskt.
Projektet sätter `VERCEL_FORCE_NO_BUILD_CACHE=1`. Utan den återställer Vercel
uv:s cachade kopia av PyPI-indexet från förra bygget, och en nysläppt
version rapporteras som saknad ("no version of rmink[web]==X"). Om
ett bygge någon gång misslyckas på det sättet: kontrollera att variabeln
fortfarande är satt och driftsätt om.

**Länkar till filmen:** `deploy/vercel/public/` serveras som statiska filer.
`/video` (och den äldre adressen `/video/sv`, omskrivningar i `vercel.json`)
bär taggar för länkförhandsvisning på LinkedIn och andra sajter, och skickar
besökaren vidare till startsidan med filmen öppen (`/?demo=sv`). Skapa om
sidan med `python promo/make_share.py` (se `promo/README.md`).

**Från handritning till digital ritning:** en egen, statisk ingång för andra
hållet (handritning till digital ritning), bredvid appen. Appens startsida
påverkas inte.
- `/ritning` (och de äldre adresserna `/sketch`, `/sketch/sv` och `/skiss`) visar den
  interaktiva demon, där "Se videon" spelar filmen från YouTube i en dialogruta.
- `/ritning?demo` öppnar sidan med filmen igång.
- `/ritning/video` (och de äldre `/sketch/video` och `/sketch/video/sv`) är delningslänkar med
  taggar för länkförhandsvisning på LinkedIn och andra sajter. De skickar
  besökaren vidare till sidan med filmen öppen.
- Sajtens filmer ligger på YouTube, på kanalen Hegwaldr. De gamla filadresserna leds dit
  (`redirects` i `vercel.json`). Bara `/promo/rmink-promo-sv.mp4` ligger kvar som fil, för
  webbappen och installerade versioner spelar den direkt.

Sajten finns bara på svenska. De engelska sidorna och filerna är borttagna, och
deras gamla adresser leds om till de svenska (`redirects` i `vercel.json`).

Bygg om med `python promo/sketch-video/make_site.py` (se
`promo/sketch-video/README.md`).

**Revisionsvarv (bara för ägaren, experimentellt):** `/rounds` kör ett varv av
flödet från handritning till digital ritning med Claude. Sidan listar dina
ritningar, var och en med knappen "Kör nästa varv", och de nya handritningarna i
mappen `rmink` i din reMarkable Cloud. Varje revision hamnar i
`rmink/<ritning>/` och den föregående flyttas till `rmink/<ritning>/Tidigare/`.
Det är avstängt
om inte dessa är satta under *Settings → Environment Variables*:
- `RMINK_ROUNDS_SECRET`: en lång slumpad lösenfras; sidan frågar efter den en gång
- `ANTHROPIC_API_KEY`: din Claude API-nyckel (varje varv kostar ungefär
  0,3–0,6 USD; sidan visar kostnaden efter varje varv)
- `RMINK_CLOUD_TOKEN`: enhetstoken från `rmink cloud connect CODE`
  (den skrivs i `~/.config/rmink/cloud.toml`)
- `RMINK_ROUND_EFFORT` (valfri): `low`, `medium` (standard) eller `high`

Ritningar och arbetsböcker sparas på servern när projektet har ett **Vercel
Blob**-lager (`BLOB_READ_WRITE_TOKEN`, samma lager som molncachen): en
JSON-fil per sparning under `rmink/store/`, aldrig överskriven, så ett varv
läser alltid den nyaste och de äldre filerna är historiken. `/rounds` listar dem
därifrån, på vilken enhet som helst, och flyttar dit det som en webbläsare
sparade tidigare första gången den öppnas. Integrationen **Upstash for Redis**
(`KV_REST_API_URL`, `KV_REST_API_TOKEN`) används i stället när den är satt.
Utan någon av dem sparar sidan dem i webbläsaren du kör varven från.
`rmink store-push` kopierar ritningarna som är sparade på din dator till sajten.
Varven kräver `rmink[rounds]` i `requirements.txt`. Lokalt kör `rmink round Altan`
(ett ritningsnamn) eller `rmink round /rmink/Garage` (en ny handritning) samma
varv med ritningarna i `~/.config/rmink/drawings`.

**Gränser i den driftsatta versionen:**
- Vercel begränsar varje anrop och svar till 4,5 MB. Webbläsaren krymper
  stora foton (till högst 3200 px, som JPEG) före uppladdningen, vilket
  räcker gott för plattans upplösning.
- Stora PDF:er måste delas upp, eller omvandlas lokalt med
  `uvx --from 'rmink[web]' rmink web`.
- Uppladdade filer finns bara i funktionens tillfälliga lagring medan
  anropet körs.

**Skicka till reMarkable:** Linux-bygget av
[rmapi](https://github.com/ddvk/rmapi) är incheckat som
`deploy/vercel/bin/rmapi` (kör `deploy/vercel/fetch-rmapi.sh` för att byta
den låsta versionen) och följer med genom `includeFiles` i `vercel.json`.
Servern har inga konton: anslutningen gör användarens engångskod till en
enhetstoken som bara sparas i deras webbläsare och skickas med vid varje
uppladdning, där rmapi använder den från en tillfällig konfiguration per anrop.

## Docker (vilken server som helst)

```bash
docker build -t rmink .
docker run -p 8765:8765 -e RMINK_SUPPORT_URL=... rmink
```

Gränserna sätts med miljövariablerna `RMINK_*`; se
`src/rmink/web/__init__.py`.
