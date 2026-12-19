# Getting started

## Install

**Linux, macOS and Android (Termux)**

```sh
curl -fsSL https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.sh | sh
```

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/Edx-X11/EDX-HEALTH/main/installers/install.ps1 | iex
```

The installer downloads the newest [release](https://github.com/Edx-X11/EDX-HEALTH/releases/latest), checks it
against the release's `SHA256SUMS`, and unpacks it into `~/.local/share/edx-health` (Windows:
`%LOCALAPPDATA%\EDX-HEALTH`). Run it again, or run `edx-health update`, to get a newer release. Your data is kept
separately in `~/RBIHealth` and is never touched by installing or updating.

### What you need

| For | You need |
|---|---|
| The phone app and watch webhooks (`edx-health serve`) | Python 3.8 or newer |
| The desktop window and every other `edx-health` command | Java 21 and [RBIScript](https://script.etworks.xyz/) |

When Java is installed and RBIScript isn't, the installer installs RBIScript for you (set `EDX_HEALTH_NO_RBIS=1` to
skip that). With only Python you still get the full phone app.

- Java 21: `sudo pacman -S jre21-openjdk`, `winget install EclipseAdoptium.Temurin.21.JDK`, or [adoptium.net](https://adoptium.net/)
- Python: `sudo pacman -S python`, `winget install Python.Python.3.12`, `pkg install python` in Termux

## First run

```sh
edx-health                 # the desktop window
edx-health status          # today, in the terminal
```

Log a few things:

```sh
edx-health log steps 4200
edx-health log water 500
edx-health log heart_rate 68
edx-health log weight 61.5
edx-health med add "Vitamin D3" "2000 IU" 09:00 30
edx-health med take "Vitamin D3"
edx-health cycle Medium Cramps
edx-health goal steps 8000
```

The window has tabs for the day's summary, vitals, cycle, medications, sync and export. Its buttons log common
amounts; exact numbers (a weight, a blood pressure) go in from the phone app or the command line.

## On your phone

```sh
edx-health serve           # starts the hub on port 8420
edx-health url             # prints the address to open on your phone
```

Open the printed address on your phone (it must be on the same Wi-Fi, or on the same
[Tailscale](https://tailscale.com/) network) and add it to your home screen. See [[the phone app|Phone-App]].

## Keep it running

```sh
edx-health services install
```

This uses RBIScript's service support to start three things with your computer: the hub, a check of
`~/RBIHealth/inbox` every two minutes, and medication reminders every half hour. It makes systemd user units on
Linux, Task Scheduler tasks on Windows and LaunchAgents on macOS. `edx-health services status` lists them and
`edx-health services remove` takes them away.

## Where things are

| Path | What |
|---|---|
| `~/RBIHealth/sync/` | One journal per device: `journal_<device>.jsonl`. This is your data. |
| `~/RBIHealth/inbox/` | Drop watch exports here to import them |
| `~/RBIHealth/processed/` | Imported files end up here |
| `~/RBIHealth/backups/` | Reports and backups |
| `~/RBIHealth/hub.json` | The hub's token |

Set `RBIHEALTH_DIR` to keep it all somewhere else, and `EDX_HEALTH_DEVICE` to choose this device's name (it's the
computer's name otherwise). `edx-health where` prints the folders in use.
