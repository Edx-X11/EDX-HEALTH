#!/usr/bin/env python3
"""Writes a made-up journal for screenshots:  python3 site/demo_data.py /tmp/demo
Then: RBIHEALTH_DIR=/tmp/demo edx-health screenshot window.png  (see site/screenshots.sh)
"""

import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import edx_health_server as hub  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    os.environ["RBIHEALTH_DIR"] = sys.argv[1]
    os.environ["EDX_HEALTH_DEVICE"] = "desktop"
    hub.init_dirs()
    today = date.today()

    def ago(days):
        return (today - timedelta(days=days)).isoformat()

    for key, value in (("steps", 8000), ("move_kcal", 500), ("water_ml", 2000)):
        hub.record("setting", key, value)
    hub.record("med_add", "Vitamin D3", 28, "2000 IU", "09:00")
    hub.record("med_add", "Magnesium", 3, "400 mg", "21:30")
    hub.record("med_add", "Iron", 41, "14 mg", "13:00")
    hub.record("med_take", "Vitamin D3", 1)
    hub.record("med_take", "Iron", 1)
    for start in (66, 37, 9):                                   # three periods, about four weeks apart
        for offset, flow in enumerate(("Medium", "Heavy", "Medium", "Light")):
            hub.record("cycle", flow, 0, "Steady" if offset else "Fatigued", "Cramps" if offset < 2 else "", day=ago(start - offset))
    hub.record("cycle", "Spotting", day=ago(5))
    hub.ingest_payload({"source": "Garmin", "steps": 5240, "calories": 310, "exercise": 22, "stand": 7})
    hub.record("metric", "steps", 1000, device="Phone")
    for amount in (250, 500, 250, 250):
        hub.record("metric", "water", amount, device="Phone")
    hub.record("metric", "caffeine", 160, device="Phone")
    hub.record("metric", "protein", 50, device="Phone")
    hub.record("metric", "food", 1240, device="Phone")
    for bpm in (58, 61, 60, 72, 96, 124, 131, 118, 92, 76, 68, 64, 66, 71, 69, 63):
        hub.record("metric", "heart_rate", bpm, note="live", device="Polar_H10")
    hub.record("metric", "spo2", 98, device="Garmin")
    hub.record("metric", "bp_sys", 116, device="Phone")
    hub.record("metric", "bp_dia", 74, device="Phone")
    hub.record("metric", "weight", 61.4, device="Phone")
    hub.record("metric", "sleep", 7.5, device="Garmin")
    hub.record("metric", "mood", 4, device="Phone")
    state = hub.load()
    print(f"{state['events']} events in {hub.sync_dir()}: {hub.describe_cycle(state)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
