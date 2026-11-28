#!/bin/sh
# Construit un .dmg « glisser vers Applications » (ISO 9660 + Joliet + Rock Ridge, enveloppé en UDIF).
# Prérequis de packaging (Linux) : Python + pycdlib, et le binaire iso-to-dmg (voir pack_dmg.py).
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="${1:-$ROOT/../IA privée BF Alliance.app}"
OUT="${2:-$ROOT/../IA-privee-BF-Alliance-1.0.0.dmg}"
PY="${PYTHON:-python3}"
if ! "$PY" -c "import pycdlib" 2>/dev/null; then
  echo "pycdlib est requis. Ex. : python3 -m venv /tmp/dmg-venv && /tmp/dmg-venv/bin/pip install pycdlib" >&2
  exit 1
fi
exec "$PY" "$ROOT/macos/pack_dmg.py" --app "$APP" --out "$OUT" --volname "IA privée BF Alliance"
