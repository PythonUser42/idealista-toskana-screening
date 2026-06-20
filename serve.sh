#!/usr/bin/env bash
# Dashboard im Browser oeffnen (oder lokal servieren).
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FILE="$DIR/data/dashboard.html"

if [ ! -f "$FILE" ]; then
  echo "Noch kein Dashboard. Erst einen Lauf starten: bash run.sh"
  exit 1
fi
open "$FILE"   # macOS: oeffnet die Datei im Standardbrowser
