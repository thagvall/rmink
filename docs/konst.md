# Konst: en 3D-modell ritad från många vinklar

Status: byggd (modulen `rmink.konst`, CLI `rmink konst prov` och `rmink konst bok`) och finns i
källkoden, men är inte släppt än. Böckerna har skickats till en reMarkable 2 och går att öppna där.
Att rita i dem med pennan är inte provat.

![Tre sidor: huvudet i ett rutnät av vinklar, huvudet i stor storlek och en tulpan](images/konst/sidor.png)

## Idé

En bok att teckna efter och teckna i. Varje motiv finns ritat från många håll: en sida med små
vyer i ett rutnät av vinklar, och varje ruta leder till vyn i stor storlek. Den stora vyn är
vanliga pennstreck som går att sudda, flytta och rita om. Rubriker, rutnät och flikar ligger
fast på sidan och leder mellan sidorna.

Linjerna räknas ut ur modellens form, inte ur en bild av den. Konturen går där ytan vänder sig
bort från betraktaren, och det som ligger bakom något annat ritas inte.

## Kom igång

Modellerna och ställningarna följer med i paketet. I källkoden ligger de i `exempel/konst/`.
Tills nästa utgåva körs konst från en klon:

```bash
git clone https://github.com/thagvall/rmink.git
cd rmink
pip install -e .
rmink konst bok --pdf                     # Huvudet r01.rmdoc, och en PDF att titta på
rmink konst bok --send --via cloud        # till rmink/Konst på plattan
```

En bok tar från under en minut till några minuter att räkna fram.

Med `--send` får boken nästa varvnummer efter det nyaste i `rmink/Konst`, och äldre varv flyttas
till `Tidigare` där vägen kan flytta. Över kabeln (`--via usb`) måste mappen `rmink/Konst` finnas
på plattan först.

## Böckerna

| Bok | Kommando | Innehåll | Sidor |
|---|---|---|---|
| Huvudet | `rmink konst bok` | Huvudet, planhuvudet, ögat, näsan, munnen, örat | 95 |
| Kroppen | `rmink konst bok --bok kroppen` | En kvinnas kropp, bålen, huvudet, armen, handen, benet, foten | 113 |
| Rörelser | `rmink konst bok --bok rorelser` | Balett, wushu, tai chi, yoga | 161 |
| Rörelser 2 | `--bok rorelser --poser poser_vardag` | Sitta, huka, gå och springa, hoppa, stretch | 397 |
| Pardans | `--bok rorelser --poser poser_dans` | En kvinna och en man i vals, tango, rumba, bugg | 122 |
| Djur | `--bok rorelser --poser djur` | Tolv djur i 30 ställningar | 395 |
| Blommor och växter | `--bok rorelser --poser vaxter` | Blommor, bladväxter, träd och en svamp | 148 |
| Fåglar | `--bok rorelser --poser faglar` | Femton fåglar, sittande, simmande och flygande | 200 |

`rmink konst prov` gör ett provark på 18 sidor: samma huvud i olika stilar och pennor, för att
välja hur en bok ska se ut.

## En egen modell

`--modell` byter huvudet mot en egen 3D-modell i formatet OBJ, i Huvudet och i provarket:

```bash
rmink konst bok --modell hast.obj --pdf
```

Boken får då modellen i ett rutnät av vinklar, och planhuvudet. En `.toml` med samma namn bredvid
filen kan säga var ögat, näsan, munnen och örat sitter, som `exempel/konst/modeller/huvud.toml`.
De delar som inte står där lämnas ute, och kommandot säger vilka.

## Lagren

| Lager | Innehåll |
|---|---|
| Konturer | Formens linjer |
| Skuggor | Tonen, efter hur ljuset faller |
| Hjälplinjer | Till exempel ansiktets mittlinje och ögonens höjd, där modellen har dem. Släckt tills du tänder det |
| Hår | Hårstrån, bara i vyer av personer som har hår |

Lagren tänds och släcks i plattans lagerpanel. Det går alltså att släcka skuggorna och lägga
egna, eller att bara ha konturen kvar som stöd.

## Välja uttryck

| Flagga | Värden | Standard |
|---|---|---|
| `--stil` | `kontur`, `skraffering`, `blyerts`, `formlinjer` | `blyerts` |
| `--skugga` | Hur tät skuggan är: 0 är ingen, 0.6 en aning, 1.5 mycket | 0.6 |
| `--penna` | `fineliner`, `pencil` | `fineliner` |
| `--device` | `rm2`, `pure`, `pro`, `move` | `rm2` |

## Egna ställningar

En ställning är några rader i en TOML-fil. Varje ben i kroppen får en riktning `[x, y, z]`: x åt
figurens vänstra sida, y uppåt och z framåt. Ett ben som inte nämns följer det ben det sitter
på. Ett namn utan `v_` (vänster) eller `h_` (höger) gäller båda sidorna, speglat.

```toml
titel = "Mina ställningar"

[vinka]
namn = "Vinka"

[vinka.stallning.hej]
namn = "Hej"
text = "Höger arm uppsträckt."
[vinka.stallning.hej.ben]
h_overarm = [-0.6, 0.8, 0]
h_underarm = [0, 1, 0.1]
```

```bash
rmink konst bok --bok rorelser --poser mina.toml --pdf
```

Benen heter `backen`, `rygg`, `brost`, `hals`, `huvud`, `nyckel`, `overarm`, `underarm`, `hand`,
`lar`, `vad` och `fot`. `exempel/konst/poser.toml` är en bra mall, och `poser_dans.toml` visar hur
två figurer ställs tillsammans.

## Personer (prov)

Figuren kan bytas mot en person gjord med MakeHuman, med eget ansikte, hår och kroppsbyggnad.
Personerna beskrivs i `exempel/konst/personer.toml` och byggs med `tools/konst_manniska.py`, som
behöver Blenders Python-modul och tillägget MPFB; det står först i filen hur. De färdiga
personerna följer inte med i källkoden.

```bash
rmink konst bok --bok rorelser --person ung_kvinna --personer output/personer
rmink konst bok --bok rorelser --poser exempel/konst/manniskan.toml   # ansikten, frisyrer, uttryck
```

## Begränsningar

- Ställningarna är satta för hand efter beskrivningar och är inte granskade av någon som utövar
  dansen eller träningen. Axlar och höfter kan se ihoptryckta ut i ytterlägen.
- Djuren är förenklade figurer utan ögon, päls och mönster. Växterna saknar bladnerver, taggar och
  hår, och fåglarna saknar fjäderdräkt.
- I Pardans möts händerna inte alltid.
- Vyerna är ritade utan perspektiv: det som är längre bort blir inte mindre.
- En bok med en egen modell heter ändå Huvudet.
- Håret följer huvudet stelt och hänger inte när en person lutar sig.

## Modellerna

Huvudena och kropparna kommer ur Blender Studios Human Base Meshes och djuren ur Quaternius
paket. Alla är fria under CC0; källorna står i
[`exempel/konst/modeller/LICENS.md`](../exempel/konst/modeller/LICENS.md). Växterna och fåglarna
byggs av rmink självt.
