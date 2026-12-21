#!/bin/bash
# Dubbelklicka: en karta där ett kryss på en bostad ger gångavståndet till det som ligger nära.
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

# Inga egna platser: bara det du ritar och det som finns i kartan.
export RMINK_EGNA_PLATSER="$HERE"

NAME="Läget Kungsholmen"
SENT="$HOME/.config/rmink/karta/$NAME.skickad"
if [ ! -f "$SENT" ]; then
  echo "Lägger kartan $NAME i rmink/Karta på plattan ..."
  mkdir -p output "$(dirname "$SENT")"
  until rmink karta ny "$NAME" --tema "laget" --kartdata "$DATA" \
      --mitt 59.333,18.030 --radie 1.0 -o "output/$NAME.rmdoc" --send --via usb; do
    read -r -p "Rätta det som står ovan (eller väck plattan och sätt i kabeln igen). Tryck sedan på retur. "
  done
  touch "$SENT"
fi
trap - ERR
rmink karta svara --vakta --via usb || true
read -r -p "Klart. Tryck på retur för att stänga. "
