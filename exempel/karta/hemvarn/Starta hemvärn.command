#!/bin/bash
# Dubbelklicka: en karta för att planera och följa en övning, som rmink vaktar och svarar på.
# Fungerar i en klon av rmink på en Mac. På Linux: bash "Starta hemvärn.command".

# Vill du ha kartan över en annan plats? Byt namnet, mitten (LAT,LON) och radien i km (högst 5).
NAME="Övning Kungsholmen"
MITT="59.333,18.025"
RADIE="1.9"

set -e
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
HERE="$(cd "$(dirname "$0")" && pwd)"
TREE="$(cd "$HERE/../../.." && pwd)"
PY="$TREE/.venv/bin/python"
trap 'echo; echo "Något gick fel, se raderna ovan. Du kan stänga fönstret."; read -r -p ""' ERR
cd "$TREE"

# Python-miljön ligger i klonen, i .venv. Första gången skapas den.
if ! "$PY" -c "import pymupdf, rmscene, numpy, typer, pydantic" 2>/dev/null; then
  if [ ! -x "$PY" ]; then
    NEW=""
    for p in python3.13 python3.12 python3.14 python3.11 python3; do
      if "$p" -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>/dev/null; then NEW="$p"; break; fi
    done
    if [ -z "$NEW" ]; then
      echo "rmink behöver Python 3.11 eller nyare. Hämta det på python.org och starta igen."
      read -r -p "Tryck på retur för att stänga. "
      exit 1
    fi
  fi
  echo "rmink behöver installeras i $TREE/.venv. Några hundra MB hämtas från PyPI, en gång."
  read -r -p "Tryck på retur för att fortsätta, eller stäng fönstret. "
  [ -x "$PY" ] || "$NEW" -m venv "$TREE/.venv"
  "$PY" -m pip install --quiet -e "$TREE"
fi
rmink() { PYTHONPATH="$TREE/src" "$PY" -c "from rmink.cli import app; app(prog_name='rmink')" "$@"; }

# Platserna ur Excel-arket i den här mappen. Arket läses här och skickas aldrig någonstans.
export RMINK_EGNA_PLATSER="$HERE"
rmink karta platser

SENT="$HOME/.config/rmink/karta/$NAME.skickad"
if [ ! -f "$SENT" ]; then
  # En egen kartfil i exempel/karta används om den finns. Annars hämtas kartan från nätet, en gång.
  DATA=()
  for f in "$HERE"/../*.pmtiles; do [ -f "$f" ] && DATA=(--kartdata "$f"); done
  echo "Lägger kartan $NAME i rmink/Karta på plattan ..."
  mkdir -p output "$(dirname "$SENT")"
  until rmink karta ny "$NAME" --tema "$HERE/hemvarn.toml" ${DATA[@]+"${DATA[@]}"} \
      --mitt "$MITT" --radie "$RADIE" -o "output/$NAME.rmdoc" --send --via usb; do
    read -r -p "Rätta det som står ovan (eller väck plattan och sätt i kabeln igen). Tryck sedan på retur. "
  done
  touch "$SENT"
fi
trap - ERR
rmink karta svara --vakta --via usb --utan-claude || true
read -r -p "Klart. Tryck på retur för att stänga. "
