# Sync between devices

## How it works

Each device writes its own journal, `~/RBIHealth/sync/journal_<device>.jsonl`: one event per line, added at the
end, never edited. Today's numbers are worked out by replaying every journal in the folder.

That makes syncing simple: **copy the files**. Two devices can't overwrite each other, because each only ever
writes its own file. An event that reaches the folder twice (in two files, or sent twice by a phone) counts once,
because every event has its own id. Devices can be offline for as long as you like; when their files meet, the
result is the same on every device.

## Ways to sync

**The phone app.** A phone using the hub's web app doesn't need file sync at all: its taps are written to the
hub computer's journal.

**Syncthing.** Share `~/RBIHealth/sync` between your computers (and an Android phone running EDX-HEALTH in
Termux, using Syncthing-Fork). Syncthing copies files directly between your devices with no server.

**Anything else that copies files.** A USB stick, rsync, a NAS folder. Copying journals in either direction is
always safe.

**Git.** The journals are append-only text, so they version well: `git add sync && git commit`.

## Device names

A device's name comes from the computer's name, or `EDX_HEALTH_DEVICE`. Two devices must not share a name, or
they would write to the same file. `edx-health where` shows the journal a device writes to, and the Sync tab
lists every device that has contributed.

## Clocks and days

Each event records the local day it belongs to at the device that made it, so a drink logged at 23:50 counts
for that day whatever time zone another device is in. Events are replayed in the order of their timestamps; a
device with a badly wrong clock can put its events in the wrong order relative to others, which matters only for
things where order matters (taking then un-taking a medication within moments, on two devices).

## Backups

`edx-health backup` packs every journal into one `.rbicrate` in `~/RBIHealth/backups`: a self-checking archive
with a SHA-256 for each file. Restore by unpacking it into `~/RBIHealth/sync`; merging is automatic. See
[[EDX Quill export and backups|EDX-Quill-Export]].
