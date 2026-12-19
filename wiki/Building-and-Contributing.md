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
server/         the hub (Python, no dependencies) and the phone app it serves (pwa/)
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
```

CI runs these on Linux, Windows and macOS on every push, checks the shell scripts and JavaScript parse, builds
the release files, runs the installer against them, and builds the website.

### The two implementations must agree

The journal rules exist twice, in RBIScript and in Python. `tests/fixtures/sync` is a pair of journals with the
awkward cases in them (a duplicated event, junk lines, unknown kinds, three periods, a medication taken and
untaken), and `tests/fixtures/expected_state.json` is the state they must fold to. Both test suites check it.
When you change a rule, change both implementations, [[Journal format|Journal-Format]], and the fixture.

## Releases

Every change on `main` to the app, hub, tools, widgets, launchers or installers becomes a release
automatically: `<series>.<build>`, where the series is the `VERSION` file and the build is the workflow's run
number. A release has the app as `.tar.gz`, `.zip` and `.rbicrate`, the installers, and `SHA256SUMS`. The wiki
and website are published from `wiki/` and `site/` the same way.

## Style

- RBIScript is laid out by `rbis fmt`. Python has no dependencies and targets 3.8+.
- Public text only claims what's true and tested; say what isn't.
- Anything that shows health data must not send it anywhere.
