# Watches and imports

There are three ways for a device's readings to reach EDX-HEALTH:

1. **Post to the hub** while it's running: automations on a phone, the Bluetooth heart-rate tool.
2. **Drop a file in the inbox** (`~/RBIHealth/inbox`): Apple Health exports, Gadgetbridge databases, CSV files.
3. **Write a journal directly**: the Android step counter script does this, with no hub or network needed.

Totals a watch reports are treated as "the day's total so far": only what that source hasn't already reported
today is added, so a watch can send the same number as often as it likes. See [[Hub API|Hub-API]].

Steps from different sources add together. If your phone and your watch both report steps for the same walk,
send only one of them.

## Apple Watch and iPhone

### Every day, with Shortcuts

The Shortcuts app can read Health data and post it to the hub. The iPhone must be able to reach the hub (the same
Wi-Fi, or Tailscale).

1. Shortcuts → **Automation** → new automation → **Time of Day** (for example 21:00, daily), set to run without asking.
2. Add **Find Health Samples**: type *Steps*, start date *is today*. Then **Calculate Statistics**: *Sum*.
3. Add **Find Health Samples**: type *Heart Rate*, sorted by start date, latest first, limit 1.
4. Add **Get Contents of URL**:
   - URL: `http://<hub address>:8420/api/ingest/apple`
   - Method: `POST`
   - Headers: `Authorization` = `Bearer <your token>`
   - Request Body: JSON, with `source` = `Apple Watch`, `steps` = the sum from step 2 (as a number) and `bpm` = the
     value from step 3 (as a number)

Action names differ a little between iOS versions. `edx-health url` shows the hub address and token.

### Your history, from an export

Health app → your picture → **Export All Health Data**. Unzip it and put `export.xml` in `~/RBIHealth/inbox`
(or run `edx-health import export.xml`).

What's imported, as one figure per day: steps, active energy, exercise minutes, stand hours, water, and the last
heart rate, HRV, weight, blood oxygen and temperature of each day. Units are converted (kJ, lb, st, L, °F).

- A phone and a watch both count the same steps, so each day's figure is the largest single source, not their sum.
- Today is left out, since its totals aren't final. Importing a newer export later adds the days that are new.
- Sleep stages and workouts aren't imported yet.
- Big exports take a while: the file is read a line at a time.

## Heart rate over Bluetooth

Anything that offers the standard Bluetooth LE Heart Rate service works: chest straps (Polar, Wahoo, Coospo),
Garmin watches with *Broadcast Heart Rate* turned on, and an Apple Watch running an app that broadcasts heart
rate over Bluetooth LE.

```sh
pip install bleak
python3 ~/.local/share/edx-health/tools/ble_hr.py
```

It finds the sensor, connects, and sends a reading to the hub every 10 seconds (`--every 5` for more often,
`--name Polar` to pick a sensor, `--url` and `--token` when the hub is on another computer). It reconnects when
the sensor drops.

## Garmin, Amazfit, Mi Band and others, through Gadgetbridge

[Gadgetbridge](https://gadgetbridge.org/) is an open-source Android app that talks to many watches and bands
without the maker's cloud. It can export its database automatically.

1. In Gadgetbridge: Settings → **Auto export** → turn it on and choose where the database is written.
2. Get that file into `~/RBIHealth/inbox` on a computer with EDX-HEALTH and Python. A file-sync app such as
   Syncthing-Fork can share the export folder with the inbox.
3. The inbox service imports it (or run `edx-health inbox`).

Each day becomes one steps total and the day's last heart rate. Re-importing a newer export adds only new days.
This reads every table whose name ends in `_ACTIVITY_SAMPLE` with `TIMESTAMP`, `STEPS` and `HEART_RATE` columns,
which is how Gadgetbridge stores most devices. It's tested against a database built to that layout, not against
every device Gadgetbridge supports; sleep isn't imported.

## Android

- **Steps with no watch**: `tools/android_termux.sh` reads the phone's own step sensor in
  [Termux](https://termux.dev/) (with the Termux:API app and `pkg install termux-api`) and appends to the phone's
  journal. Run it from cron every 15 minutes. It needs no hub and no network.
- **Automation apps** (Tasker, MacroDroid, Automate): anything that can send an HTTP POST with JSON can post
  values it has to `/api/ingest/android`. See [[Hub API|Hub-API]].
- **One-tap buttons**: see [[Widgets]].

## CSV files

A CSV with a header row imports when it has a column for the day or time (`date`, `day`, `timestamp`, `time`,
`datetime`, `start`) and any of `steps`, `calories`, `heart_rate` (or `hr`, `bpm`), `weight`, `spo2`, `sleep`,
`water`, `exercise`, `hrv`. Rows of the same day are combined. The file's name becomes the source.

## JSON files

A `.json` file in the inbox is read as a hub payload (or a list of them), exactly as if it had been posted to
`/api/watch`.
