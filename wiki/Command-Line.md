# Command line

```text
edx-health [COMMAND]
```

| Command | What it does | Needs |
|---|---|---|
| *(nothing)* | Open the desktop window (without RBIScript: start the hub) | RBIScript |
| `serve [--local] [--port N] [--verbose]` | Run the hub: the phone app and watch webhooks | Python |
| `url` | Print the address to open on your phone, with its token | Python |
| `widget` | Print the widget summary as JSON, with no hub running | Python |
| `services install` \| `remove` \| `status` | Run the hub, inbox and reminders in the background | RBIScript |
| `update` | Install the newest release | |
| `status` | Today's numbers | RBIScript |
| `json` | The whole state as JSON | RBIScript |
| `log KEY VALUE [NOTE]` | Log a reading or add to a total | RBIScript |
| `cycle FLOW [SYMPTOMS] [MOOD] [DAY]` | Log a cycle day | RBIScript |
| `med list` \| `add` \| `take` \| `undo` \| `refill` \| `remove` | [[Medications]] | RBIScript |
| `goal NAME VALUE` | Set a daily goal | RBIScript |
| `id FIELD TEXT` | Set a Medical ID field | RBIScript |
| `import FILE...` | Import an Apple Health `export.xml`, a CSV, a JSON payload or a Gadgetbridge database | RBIScript |
| `inbox` | Import everything in `~/RBIHealth/inbox` | RBIScript |
| `export [--open] [--no-crate]` | Write a report for EDX Quill | RBIScript |
| `backup` | Pack every journal into one `.rbicrate` | RBIScript |
| `screenshot FILE.png [TAB]` | Save a picture of the window (works with no screen) | RBIScript |
| `where` | The folders and files in use | RBIScript |
| `version`, `help` | | |

## Keys for `log`

Totals that add up over the day:

| Key | Unit | Counts towards |
|---|---|---|
| `steps` | steps | Steps |
| `calories` | kcal | Move |
| `exercise` | min | Exercise |
| `stand` | hr | Stand |
| `water` | ml | Water |
| `caffeine` | mg | Caffeine |
| `protein` | g | Protein |
| `food` | kcal | Food |

Readings where the newest one is shown, with the range that's accepted:

| Key | Unit | Range |
|---|---|---|
| `heart_rate` | bpm | 25 to 250 |
| `spo2` | % | 50 to 100 |
| `weight` | kg | 1 to 500 |
| `sleep` | hr | 0 to 24 |
| `bp_sys`, `bp_dia` | mmHg | 40 to 300, 20 to 200 |
| `temp` | °C | 30 to 45 |
| `mood` | 1 to 5 | 1 to 5 |
| `hrv` | ms | 1 to 400 |

A value outside its range is refused with a message and nothing is written.

## Goals

`steps`, `move_kcal`, `exercise_min`, `stand_hrs`, `water_ml`, and `cycle_len` (your usual cycle length, used
until two periods are logged).

## Medical ID fields

`name`, `blood_type`, `allergies`, `conditions`, `emergency_contact`.

## Environment variables

| Variable | What it does |
|---|---|
| `RBIHEALTH_DIR` | Where the data lives (default `~/RBIHealth`) |
| `EDX_HEALTH_DEVICE` | This device's name in the journal (default: the computer's name) |
| `EDX_HEALTH_PORT` | The hub's port (default 8420) |
| `EDX_HEALTH_DIR` | Where EDX-HEALTH itself is installed |
| `NO_COLOR=1` | Plain output |

## Exit codes

`0` done, `1` it couldn't be done (the message says why), `2` the command was written wrongly.
