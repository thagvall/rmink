# Modellerna

`huvud.obj`, `planhuvud.obj`, `kropp.obj`, `figur.obj` och `man.obj` kommer ur Blender Studios **Human Base Meshes**
(version 1.4.1), som är fria under **CC0** (ingen upphovsrätt förbehållen).

- Källa: https://www.blender.org/download/demo-files/ (Human Base Meshes)
- `huvud.obj`: "Head - Realistic (sculpting)" med ögonglober och iris.
- `planhuvud.obj`: "Head - Planar".
- `kropp.obj`: "Body - Female Realistic" med ögonglober.
- `figur.obj`: samma kropp som `kropp.obj`, lättare; den som ställs i ställningar.
- `man.obj`: "Body - Male Realistic" med ögonglober.
- Exporten görs med `tools/konst_modeller.py`.

`.toml`-filerna bredvid (var delarna sitter, hjälplinjer, skelett) är rminks egna.

## Djuren

Filerna i `djur/` kommer ur **Quaternius** paket *Farm Animals* och *Animal Pack Vol.2*,
som är fria under **CC0**.

- Källa: https://opengameart.org/content/lowpoly-animated-farm-animal-pack och
  https://opengameart.org/content/animated-animales-low-poly
- Varje fil är ett djur i en bild ur en av paketets rörelser, avrundat med två nivåer
  underdelning. Exporten görs med `tools/konst_djur.py`.
