# Demosidan: från handritning till digital ritning

Den animerade sidan som visar scenarierna för handritning till digital ritning
(se `docs/sketch-to-drawing.md`). Varje streck på den kommer från rmink:
skripten bygger handritningar, kör dem genom den riktiga koden för läsning,
gruppering, rendering och fotoomvandling, och skriver resultaten som JSON till
`template.html`.

Bygg om från repots rot med projektets virtualenv:

```bash
cd promo/sketch-demo
PY=../../.venv/bin/python
$PY photo.py forrad.jpg forrad.json   # syntetiskt mobilfoto av en ritning på papper
$PY gen.py data.json                  # handritning, grupper, r1, markeringar, r2
$PY gen2.py data2.json data.json      # varianterna A och B, r3
$PY gen3.py data3.json                # detaljvy, r4 och r5
$PY gen4.py data4.json                # pappersritning genom fotoomvandling
$PY gen5.py data5.json                # SVG-export, geometri i mm, DXF
python3 build.py .                    # skriver skiss-till-ritning.html
```

Varje skript kör om dem före det, så `gen5.py` ensamt uppdaterar också den
data som de tidigare stegen behöver. Varianterna, detaljvyn och PDF och DXF i
exportdemon är ritade för hand i ritningsmodellen; rmink gör dem inte än.
