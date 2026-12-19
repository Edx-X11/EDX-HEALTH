# Hub API

The hub (`edx-health serve`) listens on port 8420. It's a small JSON API, meant for your own devices.

## Who may call it

- Requests made **on the computer running the hub** (to `localhost` or `127.0.0.1`) need nothing extra.
- **Every other request** needs the hub's token, from `~/RBIHealth/hub.json` or `edx-health url`, sent as any of:
  - `Authorization: Bearer TOKEN`
  - `X-EDX-Token: TOKEN`
  - `?token=TOKEN` on the address
  - the `edx_token` cookie (set when the phone app is opened with `?token=`)

  A request passed on by a proxy (one with an `X-Forwarded-For` header, such as Tailscale Serve) counts as
  "every other request".
- `POST` bodies must be JSON with `Content-Type: application/json`, at most 1 MB.

Errors are `{"ok": false, "error": "why"}` with status 400 (bad request), 401 (token needed), 404, 413 (too big)
or 415 (not JSON).

## Reading

### `GET /api/state`

Everything: `{"ok": true, "device": "...", "cycle_text": "...", "state": {...}}`. The state has `today`,
`totals`, `goals`, `latest` (the newest reading of each vital), `hr_history`, `medications`, `cycle`,
`medical_id`, `events` and `devices`. It's the same structure `edx-health json` prints.

### `GET /api/status`

`{"ok", "today", "steps", "move_kcal", "water_ml", "live_bpm", "cycle_day", "events", "devices"}`.

### `GET /api/widget`

A flat summary for widgets:

```json
{"today": "2026-03-15", "steps": 4500, "steps_goal": 8000, "steps_pct": 56,
 "move_kcal": 180, "move_goal": 600, "move_pct": 30, "exercise_min": 25, "exercise_goal": 30,
 "stand_hrs": 6, "stand_goal": 12, "water_ml": 500, "water_goal": 2500, "water_pct": 20,
 "bpm": 66, "bpm_source": "Garmin", "cycle_day": 12, "cycle_phase": "Ovulatory",
 "cycle": "Ovulatory phase, day 12 of about 29 (next period in about 18 day(s))",
 "meds_due": ["Magnesium"], "meds_due_count": 1, "meds_low": ["Vitamin D3"],
 "text": "4500 steps · 66 bpm · 1 med(s) due"}
```

### `GET /api/events`

`{"ok": true, "device": "...", "events": [...]}`: every [[journal event|Journal-Format]] the hub knows of, oldest
first. The Android app's Full edition uses this, with `POST /api/batch`, to trade whatever events each side lacks.

### `GET /api/export/edx-quill`

Writes today's report to `~/RBIHealth/backups` and sends it as a download (an EDX Quill JSON document). The
`X-Saved-To` header says where it was saved. See [[EDX Quill export and backups|EDX-Quill-Export]].

## Writing

### `POST /api/watch`, `/api/ingest/apple`, `/api/ingest/android`

The three take the same body and differ only in the source name used when the body doesn't give one (`Watch`,
`Apple_Watch`, `Android`).

```json
{"source": "Garmin", "steps": 8200, "calories": 310, "bpm": 64, "sleep_hr": 7.5}
```

| Field | Meaning |
|---|---|
| `source` | Who's reporting. Recorded as the event's device. |
| `day` | `YYYY-MM-DD`; today when left out |
| `steps`, `calories`, `exercise`, `stand`, `water` | **The day's total so far** from this source |
| `bpm` (or `heart_rate`), `spo2`, `sleep_hr` (or `sleep`), `weight`, `hrv`, `temp`, `bp_sys`, `bp_dia` | A reading |
| `mode` | `"add"` to treat the totals as amounts to add instead |

Because totals are "so far", posting `{"steps": 4000}` and later `{"steps": 4500}` from the same source adds 4000
and then 500; posting 4500 again adds nothing. `spo2` may be a fraction (0.98) or a percentage (98). Values out
of range are skipped. The answer is `{"ok": true, "imported": N}`.

```sh
curl -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" \
     -d '{"source": "Scale", "weight": 61.4}' http://192.168.1.20:8420/api/watch
```

### `POST /api/live/bpm`

`{"bpm": 72, "source": "Polar H10"}` records one heart-rate reading. This is what `tools/ble_hr.py` sends.

### `POST /api/batch`

`{"events": [...]}`, used by the phone app: up to 2000 [[journal events|Journal-Format]] (`kind`, `key`, `val`,
and optionally `unit`, `note`, `device`, `day`, `id`, `t`). An event whose `id` the hub already has is ignored, so
a batch can be sent again safely. The answer is `{"ok": true, "added": N, "refused": ["why", ...]}`.

## The app's own files

`/`, `/app.js`, `/engine.js`, `/app.css`, `/sw.js`, `/manifest.webmanifest`, `/icon.svg`, `/icon-192.png`, `/icon-512.png`.
Nothing else on disk is served.
