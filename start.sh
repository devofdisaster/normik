#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PATH="$SCRIPT_DIR/.venv/bin/activate"

if [[ ! -f "$VENV_PATH" ]]; then
  echo "Brak virtualenv: $VENV_PATH" >&2
  echo "Utworz .venv i zainstaluj zaleznosci przed uruchomieniem serwera." >&2
  exit 1
fi

cd "$SCRIPT_DIR"
source "$VENV_PATH"
exec python -m app.main serve
