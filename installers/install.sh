#!/bin/sh
# EDX-HEALTH installer for Linux, macOS and Android (Termux). Run it again any time to update.
#   curl -fsSL https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.sh | sh
#
# It downloads the newest release, checks it against the release's SHA256SUMS, unpacks it into
# ~/.local/share/edx-health and links the edx-health command into ~/.local/bin. Your data (~/RBIHealth) is
# never touched. Settings, as environment variables:
#   EDX_HEALTH_DIR=/some/folder        install somewhere else
#   EDX_HEALTH_BIN=/some/bin           put the command somewhere else
#   EDX_HEALTH_NO_RBIS=1               don't install RBIScript when it's missing
#   EDX_HEALTH_SERVICES=1              also start the hub, inbox and reminders in the background
set -eu

REPO="Edx-X11/EDX-HEALTH"
DEST="${EDX_HEALTH_DIR:-$HOME/.local/share/edx-health}"
BIN="${EDX_HEALTH_BIN:-$HOME/.local/bin}"
BASE="${EDX_HEALTH_DOWNLOAD_BASE:-https://github.com/$REPO/releases/latest/download}"
ASSET="edx-health.tar.gz"

say() { printf '\033[38;2;231;163;173m%s\033[0m\n' "$*"; }
note() { printf '%s\n' "$*"; }
fail() { printf '\033[38;2;236;122;152m%s\033[0m\n' "$*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || fail "This installer needs curl."
command -v tar >/dev/null 2>&1 || fail "This installer needs tar."
if command -v sha256sum >/dev/null 2>&1; then SHA="sha256sum"
elif command -v shasum >/dev/null 2>&1; then SHA="shasum -a 256"
else fail "This installer needs sha256sum or shasum."; fi

say "EDX-HEALTH  ·  installing into $DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT INT TERM

curl -fsSL "$BASE/SHA256SUMS" -o "$TMP/SHA256SUMS" || fail "Couldn't download the release's checksums. Is there a release yet? https://github.com/$REPO/releases"
curl -fsSL "$BASE/$ASSET" -o "$TMP/$ASSET" || fail "Couldn't download $ASSET."
want="$(grep "  $ASSET\$" "$TMP/SHA256SUMS" | cut -d' ' -f1)"
[ -n "$want" ] || fail "$ASSET isn't listed in SHA256SUMS. Nothing was installed."
got="$($SHA "$TMP/$ASSET" | cut -d' ' -f1)"
[ "$want" = "$got" ] || fail "Checksum mismatch for $ASSET: the download was damaged or changed. Nothing was installed."

mkdir -p "$TMP/new"
tar -xzf "$TMP/$ASSET" -C "$TMP/new"
[ -f "$TMP/new/server/edx_health_server.py" ] && [ -f "$TMP/new/bin/edx-health" ] || fail "The release doesn't look right. Nothing was installed."

# swap the new files in, keeping the old ones until the new ones are in place
mkdir -p "$(dirname "$DEST")" "$BIN"
if [ -d "$DEST" ]; then
  [ -f "$DEST/server/edx_health_server.py" ] || [ -z "$(ls -A "$DEST")" ] || fail "$DEST exists and isn't an EDX-HEALTH install. Move it away, or set EDX_HEALTH_DIR."
  rm -rf "$DEST.old"
  mv "$DEST" "$DEST.old"
fi
if mv "$TMP/new" "$DEST"; then rm -rf "$DEST.old"; else mv "$DEST.old" "$DEST" 2>/dev/null || true; fail "Couldn't write to $DEST."; fi
chmod +x "$DEST/bin/edx-health" "$DEST"/tools/*.sh "$DEST"/tools/*.py "$DEST/server/edx_health_server.py" "$DEST/widgets/linux/waybar_health.sh" 2>/dev/null || true
ln -sf "$DEST/bin/edx-health" "$BIN/edx-health"
mkdir -p "$HOME/RBIHealth/sync" "$HOME/RBIHealth/inbox" "$HOME/RBIHealth/processed" "$HOME/RBIHealth/backups"
say "Installed EDX-HEALTH $(cat "$DEST/VERSION" 2>/dev/null || true). Checksum OK."

# what each part needs
PYTHON="$(command -v python3 || command -v python || true)"
[ -n "$PYTHON" ] || note "Next: install Python 3 for the phone app and watch webhooks (Arch: sudo pacman -S python; Termux: pkg install python)."

if ! command -v rbis >/dev/null 2>&1 && [ -x "$HOME/.rbis/bin/rbis" ]; then PATH="$HOME/.rbis/bin:$PATH"; fi
if ! command -v rbis >/dev/null 2>&1; then
  if [ "${EDX_HEALTH_NO_RBIS:-0}" = "1" ]; then
    note "RBIScript isn't installed: the desktop window and the edx-health commands need it (https://script.etworks.xyz/)."
  elif command -v java >/dev/null 2>&1; then
    say "Installing RBIScript (the desktop window and commands run on it)..."
    if curl -fsSL https://script.etworks.xyz/install.sh | sh; then PATH="$HOME/.rbis/bin:$PATH"; else note "RBIScript didn't install; see https://script.etworks.xyz/"; fi
  else
    note "For the desktop window and the edx-health commands, install Java 21 (Arch: sudo pacman -S jre21-openjdk; others: https://adoptium.net/) and run this installer again."
    note "The phone app and watch webhooks work without it."
  fi
fi

if [ "${EDX_HEALTH_SERVICES:-0}" = "1" ]; then
  if command -v rbis >/dev/null 2>&1; then
    rbis service install "$DEST/src/daemon.rbis" || note "The background services didn't install; try: edx-health services install"
  else
    note "The background services need RBIScript: once it's installed, run: edx-health services install"
  fi
fi

echo
case ":$PATH:" in
  *":$BIN:"*) note "Run:  edx-health" ;;
  *) note "Add edx-health to your PATH (then open a new terminal):"
     note "  echo 'export PATH=\"$BIN:\$PATH\"' >> ~/.bashrc    # or ~/.zshrc"
     note "Or run it directly: $BIN/edx-health" ;;
esac
note "Phone app:  edx-health serve   then open the address from:  edx-health url"
[ "${EDX_HEALTH_SERVICES:-0}" = "1" ] || note "Background:  edx-health services install   (hub, inbox and reminders start with your computer)"
