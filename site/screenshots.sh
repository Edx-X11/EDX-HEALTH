#!/bin/sh
# Remakes the website's and README's pictures from made-up data (site/demo_data.py).
#   sh site/screenshots.sh
# The window pictures need rbis; the phone pictures need Python's playwright package and Chrome or Chromium
# (CHROME=/path/to/chrome when it isn't found by itself). Nothing here touches ~/RBIHealth.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEMO="$(mktemp -d)"
trap 'kill "$HUB" 2>/dev/null || true; rm -rf "$DEMO"' EXIT INT TERM
export RBIHEALTH_DIR="$DEMO" EDX_HEALTH_DEVICE=desktop RBIS_STATE_DIR="$DEMO/state"
IMG="$ROOT/site/static/img"
mkdir -p "$IMG"

python3 "$ROOT/site/demo_data.py" "$DEMO"
rbis "$ROOT/src/main.rbis" screenshot "$IMG/window-summary.png"
rbis "$ROOT/src/main.rbis" screenshot "$IMG/window-meds.png" Meds
rbis "$ROOT/src/main.rbis" screenshot "$IMG/window-cycle.png" Cycle

python3 "$ROOT/server/edx_health_server.py" --local --port 8429 &
HUB=$!
sleep 1
python3 "$ROOT/site/phone_shots.py" http://127.0.0.1:8429/ "$IMG"
