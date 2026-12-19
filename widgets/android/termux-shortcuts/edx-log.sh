#!/data/data/com.termux/files/usr/bin/sh
# Adds an amount to today's totals on the EDX-HEALTH hub:  edx-log.sh water 250
# Keys: steps, calories, exercise, stand, water. Set HUB and TOKEN to what "edx-health url" prints on your computer.
HUB="${EDX_HEALTH_URL:-http://100.64.0.1:8420}"
TOKEN="${EDX_HEALTH_TOKEN:-PASTE-YOUR-TOKEN}"

key="${1:-}"
amount="${2:-}"
case "$key" in steps|calories|exercise|stand|water) ;; *) echo "usage: edx-log.sh steps|calories|exercise|stand|water AMOUNT" >&2; exit 2 ;; esac
case "$amount" in ''|*[!0-9.]*) echo "The amount must be a number." >&2; exit 2 ;; esac

if curl -fsS --max-time 8 -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" \
    -d "{\"source\": \"Phone\", \"mode\": \"add\", \"$key\": $amount}" "$HUB/api/watch" >/dev/null; then
  command -v termux-toast >/dev/null 2>&1 && termux-toast "EDX-HEALTH: +$amount $key"
  echo "+$amount $key"
else
  command -v termux-toast >/dev/null 2>&1 && termux-toast "EDX-HEALTH: can't reach the hub"
  echo "Can't reach the hub at $HUB" >&2
  exit 1
fi
