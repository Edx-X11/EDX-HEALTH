#!/bin/sh
# Builds EDX-HEALTH's release files into dist/:  sh packaging/build.sh 0.1.42
#   edx-health-<version>.tar.gz / .zip / .rbicrate   the app
#   edx-health.tar.gz / edx-health.zip               the same, under names the installers can always find
#   install.sh / install.ps1                         the installers
#   edx-health-lite-<version>.apk / -full-           the Android app (with EDX_BUILD_APK=1; see packaging/android.sh)
#   SHA256SUMS                                       checked by the installers before anything is unpacked
# The .rbicrate needs rbis on PATH (or RBIS="java -jar rbis.jar"); it's left out with a note when rbis isn't there.
set -eu

VERSION="${1:?usage: packaging/build.sh VERSION [OUT_DIR]}"
OUT="${2:-dist}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RBIS="${RBIS:-rbis}"

case "$OUT" in /*) ;; *) OUT="$ROOT/$OUT" ;; esac
rm -rf "$OUT"
mkdir -p "$OUT"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT INT TERM

cd "$ROOT"
cp -R src server tools widgets bin installers README.md LICENSE CHANGELOG.md "$STAGE/"
printf '%s\n' "$VERSION" > "$STAGE/VERSION"
find "$STAGE" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$STAGE" -name '.DS_Store' -delete
chmod +x "$STAGE/bin/edx-health" "$STAGE/installers/install.sh" "$STAGE/server/edx_health_server.py" \
  "$STAGE"/tools/*.py "$STAGE"/tools/*.sh "$STAGE/widgets/linux/waybar_health.sh" "$STAGE"/widgets/android/termux-shortcuts/*.sh

tar -czf "$OUT/edx-health-$VERSION.tar.gz" -C "$STAGE" .
(cd "$STAGE" && zip -qr "$OUT/edx-health-$VERSION.zip" .)
cp "$OUT/edx-health-$VERSION.tar.gz" "$OUT/edx-health.tar.gz"
cp "$OUT/edx-health-$VERSION.zip" "$OUT/edx-health.zip"
cp installers/install.sh installers/install.ps1 "$OUT/"

if $RBIS version >/dev/null 2>&1; then
  export STAGE VERSION CRATE="$OUT/edx-health-$VERSION.rbicrate"
  $RBIS -e \
    'crate.pack(path(env.get("STAGE")), path(env.get("CRATE")), name: "EDX-HEALTH " + env.get("VERSION"), kind: "project-archive", tags: ["edx-health", "release"], description: "EDX-HEALTH: the app, hub, tools and widgets")' >/dev/null
  $RBIS -e 'let r = crate.verify(path(env.get("CRATE"))); if !r.ok { print(r.problems); exit(1) }' >/dev/null || { echo "The crate didn't verify." >&2; exit 1; }
else
  echo "rbis isn't on PATH: no .rbicrate was made." >&2
fi

if [ "${EDX_BUILD_APK:-0}" = "1" ]; then
  sh "$ROOT/packaging/android.sh" "$VERSION" "${EDX_BUILD_NUMBER:-1}" "$OUT" >/dev/null
fi

(cd "$OUT" && { sha256sum -- * 2>/dev/null || shasum -a 256 -- *; } > "$STAGE/SHA256SUMS" && mv "$STAGE/SHA256SUMS" SHA256SUMS)
ls -l "$OUT"
