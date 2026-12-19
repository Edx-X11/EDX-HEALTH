#!/usr/bin/env python3
"""Imports a Gadgetbridge database export into the EDX-HEALTH journal.

Gadgetbridge (Android) exports its activity data as an SQLite database called "Gadgetbridge"
(Settings → Auto export, or Data management → Export DB). Each kind of device has its own table ending in
_ACTIVITY_SAMPLE with a TIMESTAMP (Unix seconds), STEPS and HEART_RATE for every minute or so.

    python3 tools/gadgetbridge_import.py ~/RBIHealth/inbox/Gadgetbridge

Each day becomes one steps total and one last heart rate, with ids made from the day, so importing a newer
export again only adds the days that are new. Today is left out: it isn't over yet.
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import edx_health_server as hub  # noqa: E402

SOURCE = "Gadgetbridge"
NO_READING = (0, 254, 255)      # what bands store when they didn't measure a heart rate


def is_sqlite(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            return f.read(16) == b"SQLite format 3\x00"
    except OSError:
        return False


def read_days(path: Path) -> dict:
    """{day: {"steps": total, "heart_rate": last}} from every *_ACTIVITY_SAMPLE table."""
    days = {}
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%ACTIVITY_SAMPLE'")]
        for table in tables:
            columns = {r[1].upper() for r in db.execute(f'PRAGMA table_info("{table}")')}
            if "TIMESTAMP" not in columns or not columns & {"STEPS", "HEART_RATE"}:
                continue
            steps = "STEPS" if "STEPS" in columns else "0"
            heart = "HEART_RATE" if "HEART_RATE" in columns else "0"
            device = "DEVICE_ID" if "DEVICE_ID" in columns else "0"
            per_device = {}       # (day, device) -> steps: two bands worn on one day mustn't add up
            for stamp, st, hr, dev in db.execute(f'SELECT TIMESTAMP, {steps}, {heart}, {device} FROM "{table}" ORDER BY TIMESTAMP'):
                if not isinstance(stamp, (int, float)) or stamp <= 0:
                    continue
                if stamp > 100_000_000_000:       # some tables use milliseconds
                    stamp /= 1000
                day = datetime.fromtimestamp(stamp).strftime("%Y-%m-%d")
                entry = days.setdefault(day, {})
                if isinstance(st, (int, float)) and 0 < st < 100_000:
                    per_device[(day, table, dev)] = per_device.get((day, table, dev), 0) + st
                if isinstance(hr, (int, float)) and hr not in NO_READING and 25 <= hr <= 250:
                    entry["heart_rate"] = int(hr)
            for (day, _table, _dev), total in per_device.items():
                days[day]["steps"] = max(days[day].get("steps", 0), int(total))
    finally:
        db.close()
    return days


def import_database(path: Path, today: str = "") -> int:
    today = today or hub.today_iso()
    seen = {ev["id"] for ev in hub.read_all()}
    added = 0
    for day, values in sorted(read_days(path).items()):
        for key, value in sorted(values.items()):
            if day == today and key in hub.ADDITIVE:
                continue
            event_id = f"import_{SOURCE}_{day}_{key}"
            if event_id in seen or hub.problem("metric", key, value):
                continue
            hub.append_event({
                "id": event_id, "t": hub.day_number(day) * 86_400_000 + 43_200_000, "day": day, "device": SOURCE,
                "kind": "metric", "key": key, "val": value, "unit": hub.UNITS.get(key, ""), "note": "import",
            })
            added += 1
    return added


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = Path(args[0]).expanduser()
    if not is_sqlite(path):
        print(f"{path} isn't an SQLite database.", file=sys.stderr)
        return 1
    try:
        print(import_database(path))
    except sqlite3.Error as e:
        print(f"Couldn't read {path}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
