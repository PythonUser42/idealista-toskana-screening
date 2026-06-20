#!/usr/bin/env bash
# Wrapper fuer cron/launchd: venv aktivieren und Pipeline starten.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

python -m src.main >> "data/cron.log" 2>&1
