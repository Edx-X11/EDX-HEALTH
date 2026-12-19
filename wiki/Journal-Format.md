# Journal format

This is the whole data format, version 1. Three programs implement it: the RBIScript app (`src/journal.rbis`,
`src/cycle.rbis`), the Python hub (`server/edx_health_server.py`) and the JavaScript engine the Android app uses
(`server/pwa/engine.js`). A shared test journal (`tests/fixtures`) makes sure they give exactly the same state.

## Files

`~/RBIHealth/sync/journal_<device>.jsonl`: UTF-8, one JSON object per line. A device only ever **appends** to its
own file. Files in the folder not named `journal_*.jsonl` are ignored. `<device>` uses only letters, digits,
`_` and `-`.

## Events

```json
{"id":"1773572400000_desk_steps_a1b2c3","t":1773572400000,"day":"2026-03-15","device":"desk","kind":"metric","key":"steps","val":1200,"unit":"steps","note":""}
```

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique. By convention `<t>_<device>_<key>_<random>`; imports use `import_<source>_<day>_<key>`. |
| `t` | number | When it was recorded, in milliseconds since 1970 (UTC). A device never uses the same `t` twice. |
| `day` | string | The local day it counts for, `YYYY-MM-DD` |
| `device` | string | Who recorded it (a computer, a phone, a watch's name) |
| `kind` | string | See below |
| `key` | string | Depends on the kind |
| `val` | number | Depends on the kind (0 when unused) |
| `unit` | string | Depends on the kind (may be empty) |
| `note` | string | Depends on the kind (may be empty) |

A line that isn't a JSON object with a string `id`, a string `kind`, a valid `day` and numeric `t` and `val` is
skipped. So are events of a kind or key a reader doesn't know: newer writers don't break older readers.

### Kinds

| `kind` | `key` | `val` | `unit` | `note` |
|---|---|---|---|---|
| `metric` | a total (`steps`, `calories`, `exercise`, `stand`, `water`, `caffeine`, `protein`, `food`) or a reading (`heart_rate`, `spo2`, `weight`, `sleep`, `bp_sys`, `bp_dia`, `temp`, `mood`, `hrv`) | the amount or reading | its unit | free text |
| `cycle` | `None`, `Spotting`, `Light`, `Medium` or `Heavy` | 0 | mood | symptoms |
| `med_add` | the name | doses in hand (30 when 0) | dose, e.g. `400 mg` | schedule, e.g. `21:30` |
| `med_take` | the name | ≥ 0 taken, < 0 un-taken | | |
| `med_refill` | the name | doses to add | | |
| `med_remove` | the name | 0 | | |
| `setting` | a goal (`steps`, `move_kcal`, `exercise_min`, `stand_hrs`, `water_ml`, `cycle_len`) | the goal | | |
| `setting` | `id.name`, `id.blood_type`, `id.allergies`, `id.conditions`, `id.emergency_contact` | 0 | | the text |

Writers refuse readings outside the ranges on the [[Command line|Command-Line]] page; readers don't check ranges.

## From events to state

1. Read every `journal_*.jsonl` in the folder. Keep the first event seen with each `id`.
2. Sort by `t`, then by `id`.
3. Start from an empty state for *today* (the reader's local date) and apply each event in order:

| Event | Effect |
|---|---|
| `metric`, a total | Added to today's total **only when `day` is today** |
| `metric`, a reading | Becomes the latest reading of that key (with its `unit`, `day`, `t`, `device`). `heart_rate` is also appended to `hr_history`, which keeps the last 24. |
| `cycle` | Replaces any entry for the same `day` |
| `med_add` | Adds the medication; for a name that exists (ignoring case), updates dose, schedule and supply where given |
| `med_take`, `val` ≥ 0 | Supply − 1 (not below 0); taken today becomes true when `day` is today |
| `med_take`, `val` < 0 | Supply + 1; taken today becomes false when `day` is today |
| `med_refill` | Supply + `val` |
| `med_remove` | Removes the medication |
| `setting` | Sets the goal or the Medical ID field |

Events for a medication that doesn't exist at that point are ignored. Whole numbers are written without a
decimal point (`12`, not `12.0`).

4. Work out the cycle from the entries, as described on [[Cycle tracking|Cycle-Tracking]]: period starts, average
   length (rounded half up), cycle day, phase and days until the next period.

## State

```json
{
  "version": 1, "today": "2026-03-15",
  "totals": {"steps": 0, "move_kcal": 0, "exercise_min": 0, "stand_hrs": 0, "water_ml": 0, "caffeine_mg": 0, "protein_g": 0, "calories_in": 0},
  "goals": {"steps": 10000, "move_kcal": 600, "exercise_min": 30, "stand_hrs": 12, "water_ml": 2500, "cycle_len": 28},
  "latest": {"heart_rate": {"val": 66, "unit": "bpm", "day": "2026-03-15", "t": 1773576480000, "device": "Garmin"}},
  "hr_history": [61, 64, 70],
  "medications": [{"name": "Magnesium", "dosage": "400 mg", "schedule": "21:30", "stock": 30, "taken_today": false}],
  "cycle": {"entries": [{"day": "2026-03-04", "flow": "Heavy", "symptoms": "Headache", "mood": "Fatigued"}],
            "starts": ["2026-03-04"], "cycle_len": 28, "cycle_day": 12, "phase": "Ovulatory", "next_period_in": 17},
  "medical_id": {"name": "", "blood_type": "", "allergies": "", "conditions": "", "emergency_contact": ""},
  "events": 53, "devices": ["Garmin", "desk", "phone"]
}
```

## Writing your own events

Anything that can append a line can log to EDX-HEALTH. From a shell:

```sh
t="$(date +%s)000"
echo "{\"id\":\"${t}_script_water_$RANDOM\",\"t\":$t,\"day\":\"$(date +%F)\",\"device\":\"script\",\"kind\":\"metric\",\"key\":\"water\",\"val\":250,\"unit\":\"ml\",\"note\":\"\"}" \
  >> ~/RBIHealth/sync/journal_script.jsonl
```

Use your own journal file (your own device name) and never edit another device's.
