#!/bin/sh
# Runs both Android editions on a connected emulator or phone (adb) and checks they really work:
#   sh tests/android_smoke.sh DIR_WITH_APKS [SCREENSHOT_DIR]
# Each must start without crashing and show the app; the Full edition must turn a button press into a line in its journal.
set -eu
APKS="${1:?usage: tests/android_smoke.sh DIR_WITH_APKS [SCREENSHOT_DIR]}"
SHOTS="${2:-.}"
mkdir -p "$SHOTS"

ui() { adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 || true; adb shell cat /sdcard/ui.xml 2>/dev/null || true; }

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

# Full: a button press must become an event in this phone's journal
# Press the first quick button, "+1,000 steps", with the keyboard: Tab to the sync badge, Tab to the button, Enter.
# (Screen positions reported for things inside a web view aren't dependable enough to tap by.)
ui | grep -qF "+1,000 steps" || { echo "The +1,000 steps button isn't on screen." >&2; exit 1; }
adb shell input keyevent 61
adb shell input keyevent 61
adb shell input keyevent 66
sleep 3
if ! ui | grep -qF "1,000 / 10,000"; then
  echo "After pressing the button the screen shows:" >&2
  ui | tr '>' '>\n' | grep -o 'text="[^"]\{1,60\}"' | head -12 >&2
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
