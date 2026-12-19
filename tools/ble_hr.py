#!/usr/bin/env python3
"""Streams heart rate from any Bluetooth LE heart-rate sensor to the EDX-HEALTH hub.

Works with anything that offers the standard Heart Rate service (0x180D): chest straps (Polar, Wahoo, Coospo),
Garmin watches with "Broadcast Heart Rate" on, and an Apple Watch running a broadcast app.

    pip install bleak
    python3 tools/ble_hr.py                       # the first sensor found, to the hub on this computer
    python3 tools/ble_hr.py --name Polar          # a sensor whose name contains "Polar"
    python3 tools/ble_hr.py --url http://100.x.y.z:8420/api/live/bpm --token TOKEN

One reading is sent every --every seconds (10 by default), so an hour's workout is a few hundred journal lines,
not thousands. The sensor is reconnected when it drops.
"""

import argparse
import asyncio
import json
import sys
import time
import urllib.error
import urllib.request

HR_SERVICE = "0000180d-0000-1000-8000-00805f9b34fb"
HR_MEASUREMENT = "00002a37-0000-1000-8000-00805f9b34fb"


def parse_heart_rate(data: bytes) -> int:
    """Beats a minute from a Heart Rate Measurement value: flags bit 0 says whether it's one byte or two."""
    if len(data) < 2:
        raise ValueError("too short to be a heart-rate measurement")
    if data[0] & 0x01:
        if len(data) < 3:
            raise ValueError("a 16-bit heart rate needs three bytes")
        return int.from_bytes(data[1:3], "little")
    return data[1]


def post_bpm(url: str, token: str, bpm: int, source: str) -> bool:
    body = json.dumps({"bpm": bpm, "source": source}).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=4) as res:
            return res.status == 200
    except (urllib.error.URLError, OSError):
        return False


async def stream(args) -> None:
    from bleak import BleakClient, BleakScanner      # imported here so --help works without bleak

    last_sent = 0.0
    while True:
        print("Looking for a heart-rate sensor...", flush=True)
        devices = await BleakScanner.discover(timeout=8.0, service_uuids=[HR_SERVICE])
        if args.name:
            devices = [d for d in devices if args.name.lower() in (d.name or "").lower()]
        if not devices:
            print("None found. Is heart-rate broadcast on, and the sensor being worn? Trying again in 10 s.", flush=True)
            await asyncio.sleep(10)
            continue
        target = devices[0]
        source = (target.name or "BLE sensor")[:40]
        dropped = asyncio.Event()
        try:
            async with BleakClient(target, disconnected_callback=lambda _client: dropped.set()) as client:
                print(f"Connected to {source} ({target.address})", flush=True)

                def on_measurement(_sender, data: bytearray) -> None:
                    nonlocal last_sent
                    try:
                        bpm = parse_heart_rate(bytes(data))
                    except ValueError:
                        return
                    now = time.monotonic()
                    if not 25 <= bpm <= 250 or now - last_sent < args.every:
                        return
                    last_sent = now
                    ok = post_bpm(args.url, args.token, bpm, source)
                    print(f"{bpm} bpm" + ("" if ok else "  (the hub didn't take it)"), flush=True)

                await client.start_notify(HR_MEASUREMENT, on_measurement)
                await dropped.wait()
                print("The sensor disconnected.", flush=True)
        except Exception as e:      # bleak raises several kinds across platforms; all mean "try again"
            print(f"Connection problem: {e}", flush=True)
        await asyncio.sleep(3)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Stream Bluetooth LE heart rate to the EDX-HEALTH hub.")
    ap.add_argument("--url", default="http://127.0.0.1:8420/api/live/bpm", help="the hub's /api/live/bpm address")
    ap.add_argument("--token", default="", help="the hub's token, when the hub is on another computer (edx-health url shows it)")
    ap.add_argument("--name", default="", help="only use a sensor whose name contains this")
    ap.add_argument("--every", type=float, default=10.0, help="seconds between readings sent (default 10)")
    args = ap.parse_args(argv)
    try:
        import bleak  # noqa: F401
    except ImportError:
        print("This needs the bleak package: pip install bleak", file=sys.stderr)
        return 1
    try:
        asyncio.run(stream(args))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
