#!/bin/bash
# Dubbelklicka: en karta för att planera och följa en övning, som rmink vaktar och svarar på.
# Koden är grenen "karta" i ~/rmink-karta, Python-miljön den i ~/rmink. Inget ändras i ~/rmink.
set -e
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
TREE="$(cd "$HERE/../../.." && pwd)"
PY="$HOME/rmink/.venv/bin/python"
DATA="$HOME/ClaudeProjects/trygghetspunkt/mobile/assets/kungsholmen.pmtiles"
trap 'echo; echo "Något gick fel, se raderna ovan. Du kan stänga fönstret."; read -r -p ""' ERR
rmink() { PYTHONPATH="$TREE/src" "$PY" -c "from rmink.cli import app; app(prog_name='rmink')" "$@"; }
cd "$TREE"

# Platserna ur Excel-arket i den här mappen. Arket läses här och skickas aldrig någonstans.
export RMINK_EGNA_PLATSER="$HERE"
rmink karta platser

NAME="Övning Kungsholmen"
SENT="$HOME/.config/rmink/karta/$NAME.skickad"
if [ ! -f "$SENT" ]; then
  echo "Lägger kartan $NAME i rmink/Karta på plattan ..."
  mkdir -p output "$(dirname "$SENT")"
  until rmink karta ny "$NAME" --tema "$HERE/hemvarn.toml" --kartdata "$DATA" \
      --mitt 59.333,18.025 --radie 1.9 -o "output/$NAME.rmdoc" --send --via usb; do
    read -r -p "Rätta det som står ovan (eller väck plattan och sätt i kabeln igen). Tryck sedan på retur. "
  done
  touch "$SENT"
fi
trap - ERR
rmink karta svara --vakta --via usb --utan-claude || true
read -r -p "Klart. Tryck på retur för att stänga. "
