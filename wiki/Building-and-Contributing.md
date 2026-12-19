# Building and contributing

## Layout

```
src/            the RBIScript app
  journal.rbis    events, journals and the fold from events to state
  cycle.rbis      period starts, cycle length, phases
  wearables.rbis  Apple Health, CSV and JSON imports; the inbox
  quill_export.rbis  EDX Quill reports and .rbicrate backups
  main.rbis       the edx-health commands and the desktop window
  daemon.rbis     background services: hub, inbox, reminders
server/         the hub (Python, no dependencies) and the phone app it serves (pwa/, with engine.js)
android/        the Android app: the phone app in an APK, in Lite and Full editions
tools/          Bluetooth heart rate, Gadgetbridge import, Android step counter
widgets/        Waybar, Rainmeter, Scriptable, KWGT and Termux:Widget
bin/            the edx-health launchers
installers/     install.sh and install.ps1
packaging/      builds the release files
tests/          RBIScript and Python tests, and the fixtures both must agree on
wiki/           this guide (also the website's pages)
site/           the website builder
```

## Run it from a checkout

```sh
git clone https://github.com/Edx-X11/EDX-HEALTH
cd EDX-HEALTH
export RBIHEALTH_DIR=/tmp/edx-health-dev        # keep test data away from your own
rbis src/main.rbis status
python3 server/edx_health_server.py
```

## Tests

```sh
rbis check src/*.rbis tests/*.rbis       # mistakes, without running anything
rbis fmt --check src tests               # layout
rbis test tests/                         # the RBIScript tests (and fuzz tests)
python3 -m unittest discover -s tests    # the hub and the Python tools
node tests/test_engine.js                # the JavaScript engine the Android app uses
```

CI runs these on Linux, Windows and macOS on every push, checks the shell scripts and JavaScript parse, builds
the release files, runs the installer against them, and builds the website.

### The three implementations must agree

The journal rules exist three times: in RBIScript, in Python, and in JavaScript for the Android app. `tests/fixtures/sync` is a pair of journals with the
awkward cases in them (a duplicated event, junk lines, unknown kinds, three periods, a medication taken and
untaken), and `tests/fixtures/expected_state.json` is the state they must fold to. All three test suites check it.
When you change a rule, change every implementation, [[Journal format|Journal-Format]], and the fixture.

## Releases

Every change on `main` to the app, hub, tools, widgets, launchers or installers becomes a release
automatically: `<series>.<build>`, where the series is the `VERSION` file and the build is the workflow's run
number. A release has the app as `.tar.gz`, `.zip` and `.rbicrate`, the two Android APKs, the installers, and `SHA256SUMS`. The wiki
and website are published from `wiki/` and `site/` the same way.

## The Android app

```sh
sh packaging/android.sh 0.1.0 1 dist      # needs JDK 17+, the Android SDK and Gradle 8.7+
sh tests/android_smoke.sh dist            # with an emulator or phone on adb
```

The Android workflow builds both editions on every change to `android/` or `server/pwa/`, and runs them on an
emulator: each must start, and the Full edition must turn a tap into a line in the phone's journal and read it
back after a restart.

## Style

- RBIScript is laid out by `rbis fmt`. Python has no dependencies and targets 3.8+.
- Public text only claims what's true and tested; say what isn't.
- Anything that shows health data must not send it anywhere.
