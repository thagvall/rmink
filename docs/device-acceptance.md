# Checklista för godkännande på plattan

Kör detta per platta och firmwareversion och anteckna sedan resultatet i tabellen nedan.

1. `rmink calibrate -d <device> -o cal.rmdoc`, ladda sedan upp filen och öppna den.
   - De långa strecken ska ligga 10 mm isär och kvadraten ska mäta 50 mm. Tillåt ±1 mm på 100 mm.
   - Om skalan avviker sätter du `ink_scale` i `~/.config/rmink/devices.toml` och gör om.
2. Omvandla `examples/handwriting.jpg`, `examples/logo.svg` och `examples/document.pdf`
   till en anteckningsbok. Ladda upp den.
3. Kontrollera på plattan att:
   - [ ] anteckningsboken öppnas och alla sidor visas
   - [ ] suddgummit tar bort delar av omvandlade streck
   - [ ] lassot markerar och flyttar streck
   - [ ] omfärgning fungerar (Pro/Move), och logotypens färger ser rätt ut
   - [ ] sidorna bläddrar mjukt utan fördröjning
   - [ ] anteckningsboken synkar till molnet och öppnas i datorappen
4. Gör en ändring på plattan, exportera `.rmdoc`-filen och kör `rmink inspect` på den för att jämföra.

| Platta | Firmware | Skala OK | Redigering OK | Anmärkningar |
|---|---|---|---|---|
| reMarkable 2 | | inte mätt | öppnas, suddgummi, lasso, streckbredd OK (2026-10-10) | v6 + .rmdoc bekräftat |
| Paper Pure | | | | |
| Paper Pro | | | | |
| Paper Pro Move | | | | |
