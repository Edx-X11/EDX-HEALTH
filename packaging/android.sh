#!/bin/sh
# Builds the Android app's two editions:  sh packaging/android.sh 0.1.42 42 dist
#   edx-health-lite-<version>.apk   a companion to the hub on your computer
#   edx-health-full-<version>.apk   keeps its own journal on the phone; needs no hub
# Needs JDK 17+, the Android SDK (ANDROID_HOME) and Gradle 8.7+. Signed with your key when EDX_KEYSTORE_FILE,
# EDX_KEYSTORE_PASSWORD, EDX_KEY_ALIAS and EDX_KEY_PASSWORD are set; otherwise with this machine's debug key.
set -eu

VERSION="${1:?usage: packaging/android.sh VERSION BUILD_NUMBER [OUT_DIR]}"
BUILD="${2:?usage: packaging/android.sh VERSION BUILD_NUMBER [OUT_DIR]}"
OUT="${3:-dist}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
case "$OUT" in /*) ;; *) OUT="$ROOT/$OUT" ;; esac
mkdir -p "$OUT"

gradle -p "$ROOT/android" --no-daemon --console=plain -q assembleLiteRelease assembleFullRelease "-PappVersion=$VERSION" "-PappBuild=$BUILD"
for edition in lite full; do
  apk="$ROOT/android/app/build/outputs/apk/$edition/release/app-$edition-release.apk"
  [ -s "$apk" ] || { echo "The $edition APK wasn't built." >&2; exit 1; }
  cp "$apk" "$OUT/edx-health-$edition-$VERSION.apk"
  cp "$apk" "$OUT/edx-health-$edition.apk"
done
ls -l "$OUT"/*.apk
