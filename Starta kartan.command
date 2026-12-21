#!/bin/bash
# Dubbelklicka: rmink vaktar kartan på plattan och svarar på det du ritar.
# Grenen "karta" ligger i en egen mapp bredvid, ~/rmink-karta. ~/rmink ändras inte.
set -e
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
REPO="$(cd "$(dirname "$0")" && pwd)"
TREE="${REPO}-karta"
DATA="$HOME/ClaudeProjects/trygghetspunkt/mobile/assets/kungsholmen.pmtiles"
trap 'echo; echo "Något gick fel, se raderna ovan. Du kan stänga fönstret."; read -r -p ""' ERR

# Python-miljön är den som redan finns i ~/rmink; koden är grenens.
PY="$REPO/.venv/bin/python"
"$PY" -c "import pymupdf, rmscene, numpy, typer, pydantic" || {
  echo "Python-miljön i $REPO/.venv går inte att använda."; false; }
rmink() { PYTHONPATH="$TREE/src" "$PY" -c "from rmink.cli import app; app(prog_name='rmink')" "$@"; }
cd "$REPO"
if ! git show-ref --verify --quiet refs/heads/karta; then
  git fetch --quiet "$REPO/output/karta.bundle" karta:karta
fi
[ -d "$TREE" ] || git worktree add --quiet "$TREE" karta
cd "$TREE"
# Hämta det som är nytt i grenen sedan sist; det du själv har ändrat där står kvar.
git fetch --quiet "$REPO/output/karta.bundle" karta
git merge --quiet --ff-only FETCH_HEAD 2>/dev/null || git merge-base --is-ancestor FETCH_HEAD HEAD \
  || echo "Obs: rmink-karta har egna ändringar och uppdaterades inte."

# Nyckeln gör att Claude kan läsa handstilen: en bild av sidan du ritat på skickas dit.
if [ -z "$ANTHROPIC_API_KEY" ] && [ -f "$REPO/.env" ]; then
  KEY="$(sed -n 's/^ANTHROPIC_API_KEY=//p' "$REPO/.env" | head -1 | tr -d "\"'")"
  [ -n "$KEY" ] && export ANTHROPIC_API_KEY="$KEY"
fi

# Egna platser ur Excel. Arken läses här och skickas aldrig någonstans.
export RMINK_EGNA_PLATSER="$HOME/rmink platser"
if [ ! -d "$RMINK_EGNA_PLATSER" ]; then  # första gången: en mall och listan för Kungsholmen
  mkdir -p "$RMINK_EGNA_PLATSER"
  cp "$REPO/output/Kungsholmen platser.xlsx" "$RMINK_EGNA_PLATSER/" 2>/dev/null || true
  rmink karta platser --mall
else
  rmink karta platser
fi

# Kungsholmen, med skyddsrum och platserna ur Excel. Görs en gång.
NAME="Kungsholmen"
SENT="$HOME/.config/rmink/karta/$NAME hela.skickad"  # ett tidigare test hade kartans eget namn
if [ ! -f "$SENT" ]; then
  echo "Lägger kartan $NAME i rmink/Karta på plattan ..."
  until rmink karta ny "$NAME" --tema trygghet --kartdata "$DATA" \
      --mitt 59.333,18.025 --radie 1.9 -o "output/$NAME.rmdoc" --send --via usb; do
    read -r -p "Rätta det som står ovan (eller väck plattan och sätt i kabeln igen). Tryck sedan på retur. "
  done
  touch "$SENT"
fi

# Sverigekartan görs en gång. Går det inte nu provas det nästa gång, och resten fungerar ändå.
NAME="Sverige med städer"
SENT="$HOME/.config/rmink/karta/$NAME.skickad"
if [ ! -f "$SENT" ]; then
  echo "Gör kartan $NAME. Första gången hämtas kartdata från nätet, och det kan ta flera minuter ..."
  if rmink karta sverige "$NAME" --tema trygghet -o "output/$NAME.rmdoc" --send --via usb; then
    touch "$SENT"
    echo "Klar. Den gamla kartan Sverige kan du ta bort på plattan."
  else
    echo "$NAME kom inte på plattan. Det provas igen nästa gång du startar."
  fi
fi
trap - ERR
rmink karta svara --vakta --via usb || true
read -r -p "Klart. Tryck på retur för att stänga. "
