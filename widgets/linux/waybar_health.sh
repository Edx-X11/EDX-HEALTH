#!/bin/sh
# EDX-HEALTH module for Waybar. It asks the hub for its widget summary; when the hub isn't running it works the
# same numbers out from the journals itself, so the bar still shows today.
#
# ~/.config/waybar/config:
#   "custom/edx-health": {
#       "exec": "~/.local/share/edx-health/widgets/linux/waybar_health.sh",
#       "return-type": "json", "interval": 60, "on-click": "edx-health"
#   }
# ~/.config/waybar/style.css:
#   #custom-edx-health { color: #e7a3ad; }
#   #custom-edx-health.done { color: #8fd6a5; }
#   #custom-edx-health.due { color: #f0a359; }
URL="${EDX_HEALTH_URL:-http://127.0.0.1:8420}/api/widget"
APP="${EDX_HEALTH_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
PY="$(command -v python3 || command -v python || true)"

data=""
if command -v curl >/dev/null 2>&1; then data="$(curl -fsS --max-time 2 "$URL" 2>/dev/null || true)"; fi
if [ -z "$data" ] && [ -n "$PY" ]; then data="$("$PY" "$APP/server/edx_health_server.py" --widget 2>/dev/null || true)"; fi
if [ -z "$data" ] || [ -z "$PY" ]; then
  printf '{"text": "♥ –", "tooltip": "EDX-HEALTH has no data yet", "class": "offline"}\n'
  exit 0
fi

printf '%s' "$data" | "$PY" -c '
import json, sys
w = json.load(sys.stdin)
text = "♥ " + (str(w["bpm"]) if w["bpm"] else "–") + "  👟 " + format(w["steps"], ",")
if w["meds_due_count"]:
    text += "  💊 " + str(w["meds_due_count"])
tip = [
    "Steps  %s / %s (%s%%)" % (format(w["steps"], ","), format(w["steps_goal"], ","), w["steps_pct"]),
    "Move  %s / %s kcal" % (w["move_kcal"], w["move_goal"]),
    "Exercise  %s / %s min" % (w["exercise_min"], w["exercise_goal"]),
    "Water  %s / %s ml" % (w["water_ml"], w["water_goal"]),
    "Heart rate  " + ("%s bpm (%s)" % (w["bpm"], w["bpm_source"]) if w["bpm"] else "no reading yet"),
    "Cycle  " + w["cycle"],
]
if w["meds_due"]:
    tip.append("Due  " + ", ".join(w["meds_due"]))
if w["meds_low"]:
    tip.append("Running low  " + ", ".join(w["meds_low"]))
cls = "due" if w["meds_due_count"] else ("done" if w["steps_pct"] >= 100 else "ok")
print(json.dumps({"text": text, "tooltip": "\n".join(tip), "class": cls, "percentage": w["steps_pct"]}, ensure_ascii=False))
'
