<div align="center">

<img src="docs/brand/edx-logo.png" alt="E_DX logo" width="96">

# EDX-HEALTH

**Health tracking that stays on your devices**

*Activity, vitals, cycle and medications in plain files you own. A desktop app, a phone app and your watch, merged without a server.*

[![Build](https://img.shields.io/github/actions/workflow/status/Edx-X11/EDX-HEALTH/ci.yml?branch=main&style=for-the-badge&label=build&labelColor=160c12&color=8fd6a5)](https://github.com/Edx-X11/EDX-HEALTH/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/Edx-X11/EDX-HEALTH?style=for-the-badge&labelColor=160c12&color=f0a359&label=latest)](https://github.com/Edx-X11/EDX-HEALTH/releases/latest)
[![RBIScript](https://img.shields.io/badge/made%20with-RBIScript-e7a3ad?style=for-the-badge&labelColor=160c12)](https://script.etworks.xyz/)
[![Python](https://img.shields.io/badge/hub-Python%203%2C%20no%20dependencies-8cb0e8?style=for-the-badge&labelColor=160c12)](server/edx_health_server.py)
[![Licence](https://img.shields.io/badge/licence-MIT-b9a0f0?style=for-the-badge&labelColor=160c12)](LICENSE)
[![Website](https://img.shields.io/badge/website-edx--x11.github.io%2FEDX--HEALTH-f3c1c9?style=for-the-badge&labelColor=160c12)](https://edx-x11.github.io/EDX-HEALTH/)

</div>

---

<p align="center">
  <img src="docs/window-summary.png" alt="The EDX-HEALTH desktop window, in E_DX Rose: today's steps, move, exercise, stand and water against their goals" width="520">
  <img src="docs/phone-today.png" alt="The phone app's Today card" width="190">
  <img src="docs/phone-meds.png" alt="The phone app's medications list" width="190">
</p>

<p align="center"><sub>Pictures made from made-up data.</sub></p>

EDX-HEALTH keeps your steps, heart rate, sleep, weight, cycle and medications in a folder of plain text files
(`~/RBIHealth`). There's no account and no cloud. Each device appends to its own journal, and today's numbers are
worked out by replaying all of them, so syncing is just copying files and nothing is ever counted twice.

## Contents

- [Install](#install)
- [Use it](#use-it)
- [What it tracks](#what-it-tracks)
- [Watches and phones](#watches-and-phones)
- [How it fits together](#how-it-fits-together)
- [Building and testing](#building-and-testing)
- [Licence](#licence)

## Install

```sh
# Linux, macOS and Android (Termux)
curl -fsSL https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.sh | sh
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.ps1 | iex
```

The installer downloads the newest [release](https://github.com/Edx-X11/EDX-HEALTH/releases/latest), checks it
against the release's SHA-256 sums and puts an `edx-health` command on your PATH. `edx-health update` gets a newer
one. Your data is never touched by either.

| For | You need |
| --- | --- |
| The phone app and watch webhooks | Python 3.8+ |
| The desktop window and the `edx-health` commands | Java 21 and [RBIScript](https://script.etworks.xyz/) (the installer adds RBIScript when Java is there) |

## Use it

```sh
edx-health                          # the desktop window
edx-health status                   # today, in the terminal
edx-health log steps 4200
edx-health log weight 61.5
edx-health med add "Vitamin D3" "2000 IU" 09:00
edx-health med take "Vitamin D3"
edx-health cycle Medium Cramps
edx-health export --open            # a report, opened in EDX Quill

edx-health serve                    # the phone app and watch webhooks, on port 8420
edx-health url                      # the address to open on your phone
edx-health services install         # keep the hub, inbox and reminders running in the background
```

Full guide: **[Getting started](https://github.com/Edx-X11/EDX-HEALTH/wiki/Getting-Started)**.

## What it tracks

| | |
| --- | --- |
| **Activity** | Steps, active energy, exercise minutes and stand hours, against goals you set |
| **Food and drink** | Water, caffeine, protein, food energy |
| **Vitals** | Heart rate (with a chart of recent readings), blood oxygen, blood pressure, weight, sleep, temperature, mood, HRV |
| **Cycle** | Flow, symptoms and mood by day; cycle day, average length and a phase estimate, [worked out from what you logged](https://github.com/Edx-X11/EDX-HEALTH/wiki/Cycle-Tracking) |
| **Medications** | Doses, times, a daily tick, supply left, low-supply warnings and reminders |
| **Medical ID** | Name, blood type, allergies, conditions, emergency contact |

Reports export as [EDX Quill](https://quill.etworks.xyz/) documents (`.quill.json`) and self-checking
[`.rbicrate`](https://github.com/Edx-X11/rbicrate) archives, and from EDX Quill to Word or PDF.

## Watches and phones

| From | How |
| --- | --- |
| **Any phone** | The hub's web app: add it to your home screen. Taps are kept on the phone until the hub has them. |
| **Android** | An [APK in two editions](https://github.com/Edx-X11/EDX-HEALTH/wiki/Android-App): **Full** keeps its own journal on the phone and needs no hub; **Lite** is a companion to the hub |
| **Apple Watch and iPhone** | A daily Shortcuts automation posting to the hub; your history from Apple Health's `export.xml` |
| **Garmin, Amazfit, Mi Band and more** | [Gadgetbridge](https://gadgetbridge.org/) database exports, dropped into `~/RBIHealth/inbox` |
| **Chest straps and watches that broadcast heart rate** | `tools/ble_hr.py`, over Bluetooth LE |
| **An Android phone with no watch** | `tools/android_termux.sh` reads the phone's step sensor in Termux |
| **Anything else** | A CSV file, or a JSON `POST` to `/api/watch` |

Widgets for Waybar, Rainmeter, Scriptable and KWGT read one small summary from the hub. Details:
**[Watches and imports](https://github.com/Edx-X11/EDX-HEALTH/wiki/Watches-and-Imports)** and
**[Widgets](https://github.com/Edx-X11/EDX-HEALTH/wiki/Widgets)**.

## How it fits together

```
~/RBIHealth/sync/journal_<device>.jsonl      one append-only journal per device: this is your data
        ▲                    ▲                     ▲
 desktop app and        hub (Python):         tools: Bluetooth heart rate,
 commands (RBIScript)   phone app, webhooks   Gadgetbridge, Android steps
```

```
src/         the RBIScript app: journal, cycle, imports, EDX Quill export, window, services
server/      the hub and the phone app it serves
android/     the Android app: the phone app in an APK, Lite and Full
tools/       Bluetooth heart rate, Gadgetbridge import, Android step counter
widgets/     Waybar, Rainmeter, Scriptable, KWGT, Termux:Widget
bin/         the edx-health launchers          installers/   install.sh, install.ps1
tests/       RBIScript and Python tests, and the fixtures both must agree on
wiki/        the guide (also the website)      site/         the website builder
```

The journal rules are implemented three times (RBIScript, Python, and JavaScript for the Android app), and a shared
test journal makes sure all three give exactly the same state. The format is one page:
**[Journal format](https://github.com/Edx-X11/EDX-HEALTH/wiki/Journal-Format)**.

The hub asks other devices for a token and should stay on networks you trust:
**[Privacy and security](https://github.com/Edx-X11/EDX-HEALTH/wiki/Privacy-and-Security)**.

## Building and testing

```sh
rbis check src/*.rbis tests/*.rbis        # mistakes, without running anything
rbis test tests/                          # the RBIScript tests
python3 -m unittest discover -s tests     # the hub and the Python tools
node tests/test_engine.js                 # the JavaScript engine the Android app uses
python3 site/build.py --out _site         # the website (pip install markdown)
```

CI runs these on Linux, Windows and macOS on every push. Every change to the app on `main` becomes a
[release](https://github.com/Edx-X11/EDX-HEALTH/releases) with the app as `.tar.gz`, `.zip` and `.rbicrate`, the
Android APKs, the installers and SHA-256 sums; the [website](https://edx-x11.github.io/EDX-HEALTH/) and the
[wiki](https://github.com/Edx-X11/EDX-HEALTH/wiki) update from `wiki/` automatically.

## Licence

[MIT](LICENSE). Made by Maddie/Matta (E_DX) for RBIndustries. Questions and ideas:
[open an issue](https://github.com/Edx-X11/EDX-HEALTH/issues).

EDX-HEALTH is a personal tracker. It isn't a medical device and nothing it shows is medical advice.
