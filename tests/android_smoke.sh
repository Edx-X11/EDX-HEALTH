#!/bin/sh
# Runs both Android editions on a connected emulator or phone (adb) and checks they really work:
#   sh tests/android_smoke.sh DIR_WITH_APKS [SCREENSHOT_DIR]
# Each must start without crashing and show the app; the Full edition must turn a tap into a line in its journal.
set -eu
APKS="${1:?usage: tests/android_smoke.sh DIR_WITH_APKS [SCREENSHOT_DIR]}"
SHOTS="${2:-.}"
mkdir -p "$SHOTS"

ui() { adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true; adb shell cat /sdcard/ui.xml 2>/dev/null || true; }

# the centre of the first thing on screen whose text is $1, as "x y"
centre_of() {
  ui | tr '>' '>\n' | grep -F "text=\"$1\"" | head -1 |
    sed -n 's/.*bounds="\[\([0-9]*\),\([0-9]*\)\]\[\([0-9]*\),\([0-9]*\)\]".*/\1 \2 \3 \4/p' |
    awk '{ print int(($1 + $3) / 2), int(($2 + $4) / 2) }'
}

wait_for_text() {
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    if ui | grep -qF "$1"; then return 0; fi
    sleep 3
  done
  echo "Never saw \"$1\" on screen." >&2
  return 1
}

run_edition() {
  edition="$1"; package="$2"; expect="$3"
  adb install -r "$APKS/edx-health-$edition.apk" >/dev/null
  adb logcat -c
  adb shell am start -W -n "$package/xyz.etworks.edxhealth.MainActivity" >/dev/null
  wait_for_text "EDX-HEALTH"
  wait_for_text "$expect"
  adb exec-out screencap -p > "$SHOTS/android-$edition.png"
  # a crash of the app itself names its process (the screen reader used above has crashes of its own to ignore)
  if adb logcat -d | grep -F -B 2 -A 14 "Process: $package,"; then echo "The $edition edition crashed." >&2; return 1; fi
  adb shell pidof "$package" >/dev/null || { echo "The $edition edition isn't running." >&2; return 1; }
  echo "ok  $edition starts and shows \"$expect\""
}

run_edition lite xyz.etworks.edxhealth.lite "No hub yet"
run_edition full xyz.etworks.edxhealth "Saved on this phone"

# Full: a tap must become an event in this phone's journal
height="$(adb shell wm size | sed -n 's/.*: [0-9]*x\([0-9]*\).*/\1/p' | tail -1)"
spot="$(centre_of "+1,000 steps")"
[ -n "$spot" ] || { echo "Couldn't find the +1,000 steps button." >&2; ui | tr '>' '>\n' | grep -o 'text="[^"]\{1,40\}"' | head -40 >&2; exit 1; }
# nudge the page until the button is clear of the header and the bottom edge
for _ in 1 2 3 4 5 6 7 8; do
  y="${spot#* }"
  if [ "$y" -gt $((height - 120)) ]; then adb shell input swipe 200 $((height / 2)) 200 $((height / 2 - 140)) 900
  elif [ "$y" -lt 140 ]; then adb shell input swipe 200 $((height / 2)) 200 $((height / 2 + 140)) 900
  else break; fi
  sleep 2
  spot="$(centre_of "+1,000 steps")"
  [ -n "$spot" ] || { echo "Lost the +1,000 steps button while scrolling." >&2; exit 1; }
done
echo "screen height $height, tapping +1,000 steps at $spot"
# shellcheck disable=SC2086
adb shell input tap $spot
sleep 3
if ! ui | grep -qF "1,000 / 10,000"; then
  echo "After the tap the screen shows:" >&2
  ui | tr '>' '>\n' | grep -o 'text="[^"]\{1,60\}"' | head -30 >&2
fi
wait_for_text "1,000 / 10,000"
adb exec-out screencap -p > "$SHOTS/android-full-after-tap.png"
adb root >/dev/null 2>&1 || true
sleep 2
journal="$(adb shell 'cat /sdcard/Android/data/xyz.etworks.edxhealth/files/sync/journal_*.jsonl 2>/dev/null || cat /data/media/0/Android/data/xyz.etworks.edxhealth/files/sync/journal_*.jsonl 2>/dev/null' || true)"
echo "$journal" | grep -F '"key":"steps","val":1000' >/dev/null || { echo "The tap isn't in the journal:" >&2; echo "$journal" >&2; exit 1; }
echo "ok  full: a tap is in the phone's journal"

# and it must still be there after the app is closed and opened again
adb shell am force-stop xyz.etworks.edxhealth
adb shell am start -W -n xyz.etworks.edxhealth/xyz.etworks.edxhealth.MainActivity >/dev/null
wait_for_text "1,000 / 10,000"
echo "ok  full: the journal is read back after a restart"
