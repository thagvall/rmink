# Släppa en version

Utgåvor publiceras till PyPI av `.github/workflows/release.yml` med
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/), så repot
innehåller inga token.

## Engångsinställning (görs på PyPI:s webbplatser)

Lägg till en **pending publisher** på båda sajterna. Det går innan projektet finns.

| Fält | pypi.org | test.pypi.org |
|---|---|---|
| PyPI project name | `rmink` | `rmink` |
| Owner | `thagvall` | `thagvall` |
| Repository name | `rmink` | `rmink` |
| Workflow name | `release.yml` | `release.yml` |
| Environment name | `pypi` | `testpypi` |

- pypi.org: Account → Publishing → *Add a new pending publisher*
- test.pypi.org: samma steg, med ett eget konto på test.pypi.org

GitHub-miljöerna `pypi` och `testpypi` finns redan. `pypi` tar bara emot
taggar som börjar med `v` och väntar på att en ansvarig godkänner driftsättningen.

## Prova flödet (TestPyPI)

GitHub → Actions → *Release* → *Run workflow*. Arbetsflödet bygger
paketet, kör ett röktest och laddar upp den aktuella versionen till TestPyPI.
Kontrollera så här:

```bash
# Ta bara rmink från TestPyPI. Dess kopior av scipy med flera är ofta trasiga,
# så beroendena kommer från riktiga PyPI.
uvx --from "https://test.pypi.org/packages/.../rmink-<version>-py3-none-any.whl" rmink devices
```

Adressen till wheel-filen står på https://test.pypi.org/project/rmink/#files.

TestPyPI tar aldrig emot samma version två gånger, så höj suffixet `.devN` i
`pyproject.toml` före varje ny provuppladdning.

## Släppa en version

1. Sätt `version` i `pyproject.toml` (t.ex. `2.0.0`) och uppdatera `CHANGELOG.md`.
2. Checka in och pusha till `main`. Då testar GitHub på Linux. Testa Windows för hand; det görs
   bara före en release:
   ```bash
   gh workflow run ci.yml --ref main
   ```
   macOS testas inte på GitHub: kör hela testsviten på en Mac.
3. Tagga när båda är gröna:
   ```bash
   git tag v2.0.0 && git push origin v2.0.0
   ```
4. Godkänn driftsättningen `pypi` i Actions-körningen.

Arbetsflödet kontrollerar att taggen stämmer med versionen, bygger paketet,
kör röktestet, publicerar till PyPI och skapar en GitHub-utgåva med
filerna. Taggar som `v2.0.0rc1` märks som förhandsutgåvor.

## Känd begränsning

rmscene 0.8 låser `packaging<24`. Isolerade installationer (`uvx`, `pipx`, Docker)
löser sig utan problem, men att installera rmink i en miljö som
behöver en nyare `packaging` ger en konflikt.
