#!/data/data/com.termux/files/usr/bin/bash
# EDX-HEALTH on Android, in Termux: counts steps with the phone's own step sensor and writes them to this phone's
# journal, with no PC or network needed. Syncthing (or anything that copies ~/RBIHealth/sync) carries them over.
#
#   pkg install termux-api          (and the Termux:API app, from the same store as Termux)
#   bash tools/android_termux.sh    run it once, or every 15 minutes:  crontab -e
#                                   */15 * * * * bash ~/edx-health/tools/android_termux.sh
#
# With Python and the rest of EDX-HEALTH on the phone, it also shows a notification when medications are due.
set -u

BASE="${RBIHEALTH_DIR:-$HOME/RBIHealth}"
DEVICE="$(printf '%s' "${EDX_HEALTH_DEVICE:-Android}" | tr -c 'A-Za-z0-9_-' '_')"
JOURNAL="$BASE/sync/journal_$DEVICE.jsonl"
STATE="$BASE/.termux_steps"
SENSOR="${EDX_STEP_SENSOR:-step counter}"
mkdir -p "$BASE/sync"

command -v termux-sensor >/dev/null 2>&1 || { echo "termux-sensor not found: pkg install termux-api" >&2; exit 1; }

# The sensor counts steps since the phone started, so what's new is the difference from last time.
raw="$(timeout 20 termux-sensor -s "$SENSOR" -n 1 2>/dev/null)"
now="$(printf '%s' "$raw" | tr -d ' \n\r\t' | sed -n 's/.*"values":\[\([0-9]*\).*/\1/p')"
if [ -z "$now" ]; then
  echo "No reading from the '$SENSOR' sensor (termux-sensor -l lists this phone's sensors)." >&2
  exit 1
fi

last="$(cat "$STATE" 2>/dev/null || true)"
printf '%s\n' "$now" > "$STATE"
case "$last" in ''|*[!0-9]*) echo "First run: counting from $now steps."; exit 0 ;; esac

if [ "$now" -lt "$last" ]; then delta="$now"; else delta=$((now - last)); fi     # smaller means the phone restarted
if [ "$delta" -gt 0 ] && [ "$delta" -le 100000 ]; then
  t="$(date +%s)000"
  day="$(date +%Y-%m-%d)"
  id="${t}_${DEVICE}_steps_$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n')"
  printf '{"id":"%s","t":%s,"day":"%s","device":"%s","kind":"metric","key":"steps","val":%s,"unit":"steps","note":"phone step sensor"}\n' \
    "$id" "$t" "$day" "$DEVICE" "$delta" >> "$JOURNAL"
  echo "+$delta steps"
fi

# Medication reminder, once a day, when the hub's code and Python are here too.
SERVER="$(cd "$(dirname "$0")/.." 2>/dev/null && pwd)/server/edx_health_server.py"
if [ -f "$SERVER" ] && command -v python3 >/dev/null 2>&1 && command -v termux-notification >/dev/null 2>&1; then
  due="$(RBIHEALTH_DIR="$BASE" python3 "$SERVER" --widget 2>/dev/null | sed -n 's/.*"meds_due_count": \([0-9]*\).*/\1/p')"
  stamp="$BASE/.termux_reminded"
  if [ "${due:-0}" -gt 0 ] && [ "$(date +%H)" -ge 9 ] && [ "$(cat "$stamp" 2>/dev/null)" != "$(date +%Y-%m-%d)" ]; then
    termux-notification --id edx-health-meds --title "EDX-HEALTH" --content "$due medication(s) still to take today"
    date +%Y-%m-%d > "$stamp"
  fi
fi
