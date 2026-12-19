# Changelog

Releases are numbered `<series>.<build>`; the series is the `VERSION` file. Every release is on the
[releases page](https://github.com/Edx-X11/EDX-HEALTH/releases).

## 0.1

The first version.

- **Journals that merge.** Each device appends to its own `~/RBIHealth/sync/journal_<device>.jsonl`; today's
  numbers come from replaying all of them, so syncing is copying files and nothing is ever counted twice.
- **Desktop app and commands** in RBIScript: a window in E_DX Rose (summary, vitals, cycle, medications, sync,
  export) and `edx-health status`, `log`, `cycle`, `med`, `goal`, `id`, `import`, `inbox`, `export`, `backup`.
- **Hub** in Python with no dependencies: the phone app and JSON webhooks on port 8420, with a token for other
  devices.
- **Phone app** that keeps taps on the phone until the hub has them, and opens offline over HTTPS or localhost.
- **Tracking**: activity against goals, food and drink, nine kinds of vital reading, cycle days with a phase
  estimate worked out from logged periods, medications with supply and reminders, Medical ID.
- **Imports**: Apple Health `export.xml`, Gadgetbridge databases, CSV files and JSON payloads, through
  `~/RBIHealth/inbox`; one figure per day, safe to import twice.
- **Tools**: Bluetooth LE heart-rate streaming, an Android (Termux) step counter.
- **EDX Quill reports** as `.quill.json` and `quill-doc` `.rbicrate`, and `.rbicrate` backups.
- **Widgets**: Waybar, Rainmeter, Scriptable, KWGT and Termux:Widget.
- **Android app** in two editions, built onto every release: Full keeps its own journal on the phone (in a
  folder you can sync) and can trade events with a hub; Lite is a companion to the hub. The journal rules run on
  the phone in JavaScript, held to the same fixture as the other two implementations.
- **Installers** for Linux, macOS, Android (Termux) and Windows that check each download's SHA-256, and
  `edx-health update`.
