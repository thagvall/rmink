# Läroboken man skriver i

Fyra provkapitel för plattan: förklaring, övning och svar i samma dokument.

| Kapitel | Fil | Dokument |
| --- | --- | --- |
| Bråk: lika stora delar | `brak.py` | Bråk |
| Vattnets resa | `vatten.py` | Vattnets resa |
| Var bor folk och varför? | `sverige.py` | Sverige |
| Läsa en ritning | `ritning.py` | Läsa en ritning |

Bygg: `.venv/bin/python promo/larobok/bygg.py [brak vatten sverige ritning]`. PDF, `.rmdoc` och två
översiktsbilder (med och utan facit) hamnar i `promo/out/larobok/`.

## Formen

En sida är en tanke, en stor bild och något att göra. Högst 60 ord, minst 12 pt.

- **Vägen**: stigen med stationerna. Tryck på en, bocka av när den är klar.
- **Undra**: gissa innan förklaringen kommer.
- **Se**: samma bild på samma plats, en sak till per sida. Bläddringen är animationen.
- **Prova**: rita i bilden. Facit är bläck i det dolda lagret *Facit*.
- **Kolla**: tre svar att trycka på. Varje fel svar har en egen sida om just det misstaget.
- **Berätta**: förklara för en kompis, och en självskattning med länkar tillbaka.

## Ett nytt kapitel

Gör en fil med `bygg() -> Bok`, som `brak.py`. `Bok.sida`, `serie`, `kolla` och `slut` lägger till
sidorna, `Bok.klar()` binder ihop dem. Facit läggs med `fstreck`, `fpil`, `ftext` och `fskugga`.
Räkna svaren i koden och kontrollera dem med `assert`. Fakta har sin källa överst i filen.

Bygget stannar om en text inte ryms, en länk saknar mål, en tryckyta är lägre än 12 mm, eller en
Kolla-fråga inte har exakt ett rätt svar.

## Gränser

Boken minns inte vad man tryckte på, och `rmink workbook round` rättar inte de här kapitlen.
