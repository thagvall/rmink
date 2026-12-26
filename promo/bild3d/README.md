# Bild till 3D-modell till bläck

1. **Läs av.** Claude ser vad bilden föreställer, delar upp motivet i delar och läser av punkter (`tempel_las.py`).
2. **Räkna.** `kamera.py` löser kamerans plats och motivets mått så att punkterna hamnar rätt i bilden.
3. **Bygg.** `tempel_bygg.py` bygger delarna i Blender med material och ljus.
4. **Jämför.** Renderingen läggs bredvid bilden, från samma plats. Rätta och kör om.
5. **Rita.** `tempel_bygg.py ... linjer` ger modellens synliga kanter, `black.py` gör dem till bläck.

Blender är Python-modulen i `output/verktyg/bpyenv`. Allt som skapas hamnar i `output/bild3d/`.
Kör högst två renderingar samtidigt, annars tar grafikminnet slut.

`kamera.py` och `black.py` är allmänna. Själva bygget skrivs för varje motiv.
