#!/usr/bin/env python3
"""EDX-HEALTH hub: the phone app and the watch webhooks, on port 8420.

Zero dependencies (Python 3.8+). It reads and writes the same append-only journals as the RBIScript app
(src/journal.rbis) in ~/RBIHealth/sync, following wiki/Journal-Format.md, so anything logged from a phone, a
watch or the desktop shows up everywhere. tests/fixtures holds a journal both implementations must agree on.

    python3 server/edx_health_server.py              # serve on every network interface, port 8420
    python3 server/edx_health_server.py --local      # this computer only
    python3 server/edx_health_server.py --url        # print the address (with its token) for your phone

Requests from this computer need no token. Requests from anywhere else need the token from
~/RBIHealth/hub.json: as ?token=..., a Bearer header, an X-EDX-Token header, or the cookie the page sets.
"""

import argparse
import hmac
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import uuid
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

FORMAT_VERSION = 1
PORT = 8420
MAX_BODY = 1_000_000

ADDITIVE = {
    "steps": "steps", "calories": "move_kcal", "exercise": "exercise_min", "stand": "stand_hrs",
    "water": "water_ml", "caffeine": "caffeine_mg", "protein": "protein_g", "food": "calories_in",
}
SAMPLES = {
    "heart_rate": (25, 250), "spo2": (50, 100), "weight": (1, 500), "sleep": (0, 24), "bp_sys": (40, 300),
    "bp_dia": (20, 200), "temp": (30, 45), "mood": (1, 5), "hrv": (1, 400),
}
UNITS = {
    "steps": "steps", "calories": "kcal", "exercise": "min", "stand": "hr", "water": "ml", "caffeine": "mg",
    "protein": "g", "food": "kcal", "heart_rate": "bpm", "spo2": "%", "weight": "kg", "sleep": "hr",
    "bp_sys": "mmHg", "bp_dia": "mmHg", "temp": "°C", "mood": "/5", "hrv": "ms",
}
GOALS = {"steps": 10000, "move_kcal": 600, "exercise_min": 30, "stand_hrs": 12, "water_ml": 2500, "cycle_len": 28}
FLOWS = ["None", "Spotting", "Light", "Medium", "Heavy"]
ID_FIELDS = ["name", "blood_type", "allergies", "conditions", "emergency_contact"]
MED_KINDS = ("med_add", "med_take", "med_refill", "med_remove")
HR_HISTORY = 24

BLEEDING = ("Light", "Medium", "Heavy")
NEW_PERIOD_GAP = 7
MIN_CYCLE, MAX_CYCLE = 15, 60
CYCLES_AVERAGED = 6
PERIOD_DAYS = 5
LUTEAL_DAYS = 14

# watch payload field -> journal key
PAYLOAD_KEYS = {
    "steps": "steps", "calories": "calories", "exercise": "exercise", "stand": "stand", "water": "water",
    "bpm": "heart_rate", "heart_rate": "heart_rate", "spo2": "spo2", "sleep_hr": "sleep", "sleep": "sleep",
    "weight": "weight", "hrv": "hrv", "temp": "temp", "bp_sys": "bp_sys", "bp_dia": "bp_dia",
}

DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NAME_RE = re.compile(r"[^A-Za-z0-9_-]")
PWA_DIR = Path(__file__).resolve().parent / "pwa"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/engine.js": ("engine.js", "text/javascript; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
}


# ---- where things live ---------------------------------------------------------------------------------------------

def base_dir() -> Path:
    return Path(os.environ.get("RBIHEALTH_DIR") or "~/RBIHealth").expanduser()


def sync_dir() -> Path:
    return base_dir() / "sync"


def backup_dir() -> Path:
    return base_dir() / "backups"


def init_dirs() -> None:
    for name in ("sync", "inbox", "processed", "backups"):
        (base_dir() / name).mkdir(parents=True, exist_ok=True)


def clean_name(text) -> str:
    return NAME_RE.sub("_", str(text).strip())


def device_id() -> str:
    return clean_name(os.environ.get("EDX_HEALTH_DEVICE") or socket.gethostname() or "device") or "device"


def journal_path(device: str = "") -> Path:
    return sync_dir() / f"journal_{clean_name(device or device_id())}.jsonl"


def today_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def is_day(text) -> bool:
    if not isinstance(text, str) or not DAY_RE.match(text):
        return False
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


def day_number(day: str) -> int:
    """Days since 1970-01-01."""
    return date.fromisoformat(day).toordinal() - 719163


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf")


def whole(n):
    """12.0 -> 12, 12.5 stays 12.5 (the same rule as journal.rbis)."""
    return int(n) if float(n).is_integer() else n


# ---- events ----------------------------------------------------------------------------------------------------------

def problem(kind: str, key: str, val):
    """What's wrong with an event before it's written, or None when it's fine."""
    if kind == "metric":
        if key in ADDITIVE:
            return None if 0 < val <= 1_000_000 else f"{key} must be between 0 and 1,000,000"
        if key in SAMPLES:
            lo, hi = SAMPLES[key]
            return None if lo <= val <= hi else f"{key} must be between {lo} and {hi}"
        return f"unknown metric '{key}'"
    if kind == "cycle":
        return None if key in FLOWS else "flow must be one of " + ", ".join(FLOWS)
    if kind in MED_KINDS:
        if not key.strip():
            return "a medication needs a name"
        if kind == "med_refill" and val <= 0:
            return "a refill must add at least one dose"
        return None
    if kind == "setting":
        if key in GOALS:
            return None if val > 0 else f"{key} must be more than 0"
        if key.startswith("id.") and key[3:] in ID_FIELDS:
            return None
        return f"unknown setting '{key}'"
    return f"unknown kind '{kind}'"


_clock_lock = threading.Lock()
_last_t = 0


def next_t() -> int:
    """The time in milliseconds, never the same twice: events made in one millisecond keep the order they were made in."""
    global _last_t
    with _clock_lock:
        _last_t = max(int(time.time() * 1000), _last_t + 1)
        return _last_t


def new_event(kind, key, val=0, unit="", note="", device="", day="") -> dict:
    t = next_t()
    dev = clean_name(device or device_id())
    return {
        "id": f"{t}_{dev}_{clean_name(key)}_{uuid.uuid4().hex[:6]}",
        "t": t,
        "day": day or today_iso(),
        "device": dev,
        "kind": kind,
        "key": key,
        "val": val,
        "unit": unit or UNITS.get(key, ""),
        "note": note,
    }


def parse_event(raw):
    """A parsed journal line as an event, or None for something that isn't one."""
    if not isinstance(raw, dict):
        return None
    if not isinstance(raw.get("id"), str) or not isinstance(raw.get("kind"), str) or not is_day(raw.get("day")):
        return None
    t, val = raw.get("t", 0), raw.get("val", 0)
    if not is_number(t) or not is_number(val):
        return None
    return {
        "id": raw["id"], "t": t, "day": raw["day"], "device": str(raw.get("device", "")), "kind": raw["kind"],
        "key": str(raw.get("key", "")), "val": val, "unit": str(raw.get("unit", "")), "note": str(raw.get("note", "")),
    }


_write_lock = threading.Lock()
_cache = {"signature": None, "events": []}


def append_event(ev: dict) -> None:
    init_dirs()
    with _write_lock:
        with journal_path().open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False, separators=(",", ":")) + "\n")


def record(kind, key, val=0, unit="", note="", device="", day="") -> dict:
    why = problem(kind, key, val)
    if why:
        raise ValueError(why)
    ev = new_event(kind, key, val, unit, note, device, day)
    append_event(ev)
    return ev


def read_all(folder: Path = None) -> list:
    """Every event from every journal in the folder: each id once, oldest first."""
    folder = folder or sync_dir()
    files = sorted(folder.glob("journal_*.jsonl"), key=lambda p: p.name) if folder.is_dir() else []
    signature = tuple((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in files)
    with _write_lock:
        if (str(folder), signature) == _cache["signature"]:
            return _cache["events"]
    seen, events = set(), []
    for path in files:
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            if not line.strip():
                continue
            try:
                ev = parse_event(json.loads(line))
            except (ValueError, RecursionError):
                continue
            if ev is None or ev["id"] in seen:
                continue
            seen.add(ev["id"])
            events.append(ev)
    events.sort(key=lambda e: (e["t"], e["id"]))
    with _write_lock:
        _cache["signature"], _cache["events"] = (str(folder), signature), events
    return events


# ---- the fold: events in, state out ------------------------------------------------------------------------------------

def empty_state(today: str) -> dict:
    return {
        "version": FORMAT_VERSION,
        "today": today,
        "totals": {name: 0 for name in ADDITIVE.values()},
        "goals": dict(GOALS),
        "latest": {},
        "hr_history": [],
        "medications": [],
        "cycle": {"entries": [], "starts": [], "cycle_len": 28, "cycle_day": None,
                  "phase": "No period logged yet", "next_period_in": None},
        "medical_id": {f: "" for f in ID_FIELDS},
        "events": 0,
        "devices": [],
    }


def find_med(state: dict, name: str):
    for med in state["medications"]:
        if med["name"].lower() == name.lower():
            return med
    return None


def apply_event(state: dict, ev: dict) -> None:
    kind, key, val = ev["kind"], ev["key"], ev["val"]
    if kind == "metric":
        if key in ADDITIVE:
            if ev["day"] == state["today"]:
                name = ADDITIVE[key]
                state["totals"][name] = whole(state["totals"][name] + val)
        elif key in SAMPLES:
            state["latest"][key] = {"val": whole(val), "unit": ev["unit"], "day": ev["day"], "t": ev["t"],
                                    "device": ev["device"]}
            if key == "heart_rate":
                state["hr_history"].append(whole(val))
                del state["hr_history"][:-HR_HISTORY]
    elif kind == "cycle":
        if key in FLOWS:
            entries = [e for e in state["cycle"]["entries"] if e["day"] != ev["day"]]
            entries.append({"day": ev["day"], "flow": key, "symptoms": ev["note"], "mood": ev["unit"]})
            state["cycle"]["entries"] = entries
    elif kind == "med_add":
        name = key.strip()
        if not name:
            return
        med = find_med(state, name)
        if med is None:
            state["medications"].append({
                "name": name, "dosage": ev["unit"] or "1 dose", "schedule": ev["note"] or "Daily",
                "stock": int(val) if int(val) > 0 else 30, "taken_today": False,
            })
        else:
            if ev["unit"]:
                med["dosage"] = ev["unit"]
            if ev["note"]:
                med["schedule"] = ev["note"]
            if int(val) > 0:
                med["stock"] = int(val)
    elif kind == "med_remove":
        state["medications"] = [m for m in state["medications"] if m["name"].lower() != key.strip().lower()]
    elif kind == "med_take":
        med = find_med(state, key.strip())
        if med is None:
            return
        if val >= 0:
            if med["stock"] > 0:
                med["stock"] -= 1
            if ev["day"] == state["today"]:
                med["taken_today"] = True
        else:
            med["stock"] += 1
            if ev["day"] == state["today"]:
                med["taken_today"] = False
    elif kind == "med_refill":
        med = find_med(state, key.strip())
        if med is not None and int(val) > 0:
            med["stock"] += int(val)
    elif kind == "setting":
        if key in GOALS:
            if val > 0:
                state["goals"][key] = whole(val)
        elif key.startswith("id.") and key[3:] in ID_FIELDS:
            state["medical_id"][key[3:]] = ev["note"]


def fold(events: list, today: str = "") -> dict:
    state = empty_state(today or today_iso())
    devices = set()
    for ev in events:
        apply_event(state, ev)
        if ev["device"]:
            devices.add(ev["device"])
    state["events"] = len(events)
    state["devices"] = sorted(devices)
    state["cycle"]["entries"].sort(key=lambda e: e["day"])
    return state


# ---- cycle maths (the same rules as src/cycle.rbis) -----------------------------------------------------------------

def half_up(x: float) -> int:
    return int(x + 0.5)


def period_starts(entries: list) -> list:
    starts, last_bleed = [], None
    for e in sorted(entries, key=lambda x: x["day"]):
        if e["flow"] not in BLEEDING:
            continue
        n = day_number(e["day"])
        if last_bleed is None or n - last_bleed > NEW_PERIOD_GAP:
            starts.append(e["day"])
        last_bleed = n
    return starts


def average_length(starts: list, fallback: int = 28) -> int:
    gaps = []
    for a, b in zip(starts, starts[1:]):
        gap = day_number(b) - day_number(a)
        if MIN_CYCLE <= gap <= MAX_CYCLE:
            gaps.append(gap)
    if not gaps:
        return fallback
    recent = gaps[-CYCLES_AVERAGED:]
    return half_up(sum(recent) / len(recent))


def phase_name(day: int, length: int) -> str:
    ovulation = length - LUTEAL_DAYS
    if day > length:
        return "Late"
    if day <= PERIOD_DAYS:
        return "Menstrual"
    if day < ovulation - 5:
        return "Follicular"
    if day <= ovulation + 1:
        return "Ovulatory"
    return "Luteal"


def summarise(state: dict) -> dict:
    c = state["cycle"]
    c["starts"] = period_starts(c["entries"])
    c["cycle_len"] = average_length(c["starts"], int(state["goals"]["cycle_len"]))
    c["cycle_day"], c["next_period_in"], c["phase"] = None, None, "No period logged yet"
    if not c["starts"]:
        return state
    day = day_number(state["today"]) - day_number(c["starts"][-1]) + 1
    if day < 1:
        return state
    if day > MAX_CYCLE * 2:
        c["phase"] = "No recent period logged"
        return state
    c["cycle_day"] = day
    c["phase"] = phase_name(day, c["cycle_len"])
    c["next_period_in"] = c["cycle_len"] + 1 - day
    return state


def describe_cycle(state: dict) -> str:
    c = state["cycle"]
    if c["cycle_day"] is None:
        return c["phase"]
    if c["phase"] == "Late":
        return (f"Day {c['cycle_day']}: period expected {-c['next_period_in']} day(s) ago "
                f"(cycle about {c['cycle_len']} days)")
    return (f"{c['phase']} phase, day {c['cycle_day']} of about {c['cycle_len']} "
            f"(next period in about {c['next_period_in']} day(s))")


def load(today: str = "", folder: Path = None) -> dict:
    return summarise(fold(read_all(folder), today))


def percent(current, goal) -> int:
    if goal <= 0:
        return 0
    return min(100, half_up(current * 100.0 / goal))


# ---- watch payloads --------------------------------------------------------------------------------------------------

def ingest_payload(data: dict, default_source: str = "Watch") -> int:
    """Records a payload such as {"source": "Garmin", "steps": 8200, "bpm": 64}.

    Steps, calories and the other running totals are the day's total so far: only the part this source hasn't
    already reported today is added, so a watch can send the same total as often as it likes.
    "mode": "add" treats them as amounts to add instead.
    """
    if not isinstance(data, dict):
        return 0
    source = clean_name(data.get("source") or default_source) or default_source
    day = data["day"] if is_day(data.get("day")) else today_iso()
    adding = data.get("mode", "total") == "add"
    already = {}
    if not adding:
        for ev in read_all():
            if ev["kind"] == "metric" and ev["day"] == day and ev["device"] == source and ev["key"] in ADDITIVE:
                already[ev["key"]] = already.get(ev["key"], 0) + ev["val"]
    count = 0
    for name, key in PAYLOAD_KEYS.items():
        raw = data.get(name)
        if isinstance(raw, str):
            try:
                raw = float(raw)
            except ValueError:
                continue
        if not is_number(raw):
            continue
        value = raw
        if key in ADDITIVE and not adding:
            value = raw - already.get(key, 0)
        if key == "spo2" and value <= 1.0:
            value = value * 100.0
        if problem("metric", key, value):
            continue
        record("metric", key, whole(value), "", "", source, day)
        count += 1
    return count


def accept_client_event(item: dict, seen: set):
    """One event from the phone app's queue. Returns (event or None, error or None)."""
    if not isinstance(item, dict):
        return None, "not an event"
    kind, key = str(item.get("kind", "")), str(item.get("key", ""))
    val = item.get("val", 0)
    if not is_number(val):
        return None, "val must be a number"
    why = problem(kind, key, val)
    if why:
        return None, why
    ev = new_event(kind, key, whole(val), str(item.get("unit", ""))[:60], str(item.get("note", ""))[:500],
                   str(item.get("device", "") or "Phone")[:40], item["day"] if is_day(item.get("day")) else "")
    # the phone names the event when it's tapped, so sending the same queue twice adds nothing
    if isinstance(item.get("id"), str) and re.fullmatch(r"[A-Za-z0-9_-]{8,120}", item["id"]):
        ev["id"] = item["id"]
    if is_number(item.get("t")) and 0 < item["t"] <= ev["t"] + 86_400_000:
        ev["t"] = int(item["t"])
    if ev["id"] in seen:
        return None, None
    return ev, None


# ---- views of the state ------------------------------------------------------------------------------------------------

def widget(state: dict) -> dict:
    """A small, flat summary for desktop and phone widgets."""
    t, g = state["totals"], state["goals"]
    hr = state["latest"].get("heart_rate")
    due = [m["name"] for m in state["medications"] if not m["taken_today"]]
    low = [m["name"] for m in state["medications"] if m["stock"] <= 3]
    c = state["cycle"]
    text = f"{t['steps']} steps"
    if hr:
        text += f" · {hr['val']} bpm"
    if due:
        text += f" · {len(due)} med(s) due"
    return {
        "today": state["today"],
        "steps": t["steps"], "steps_goal": g["steps"], "steps_pct": percent(t["steps"], g["steps"]),
        "move_kcal": t["move_kcal"], "move_goal": g["move_kcal"], "move_pct": percent(t["move_kcal"], g["move_kcal"]),
        "exercise_min": t["exercise_min"], "exercise_goal": g["exercise_min"],
        "stand_hrs": t["stand_hrs"], "stand_goal": g["stand_hrs"],
        "water_ml": t["water_ml"], "water_goal": g["water_ml"], "water_pct": percent(t["water_ml"], g["water_ml"]),
        "bpm": hr["val"] if hr else 0, "bpm_source": hr["device"] if hr else "",
        "cycle_day": c["cycle_day"] or 0, "cycle_phase": c["phase"], "cycle": describe_cycle(state),
        "meds_due": due, "meds_due_count": len(due), "meds_low": low,
        "text": text,
    }


def quill_document(state: dict) -> dict:
    """The report as an EDX Quill JSON document (format "edx-quill", version 1), like src/quill_export.rbis."""
    def run(text, marks=None):
        return {"text": str(text).replace("\n", " "), **({"marks": marks} if marks else {})}

    def para(text, style="Normal"):
        return {"type": "paragraph", "style": style, "runs": [run(text)]}

    def table(rows):
        return {"type": "table", "rows": [
            [[{"type": "paragraph", "style": "Normal", "runs": [run(cell, ["bold"] if i == 0 else None)]}] for cell in row]
            for i, row in enumerate(rows)]}

    def reading(key, label):
        r = state["latest"].get(key)
        return f"{label}: no reading yet" if r is None else f"{label}: {r['val']} {r['unit']} ({r['day']}, {r['device']})"

    t, g, ident = state["totals"], state["goals"], state["medical_id"]
    body = [
        para("EDX-HEALTH report", "Title"),
        {"type": "paragraph", "style": "Normal",
         "runs": [run(f"{state['today']}, made on {device_id()} at {datetime.now().strftime('%H:%M')}", ["italic"])]},
        para("Activity and hydration", "Heading1"),
        para(f"Steps: {t['steps']} of {g['steps']} ({percent(t['steps'], g['steps'])}%)", "ListBullet"),
        para(f"Move: {t['move_kcal']} of {g['move_kcal']} kcal", "ListBullet"),
        para(f"Exercise: {t['exercise_min']} of {g['exercise_min']} min", "ListBullet"),
        para(f"Stand: {t['stand_hrs']} of {g['stand_hrs']} hr", "ListBullet"),
        para(f"Water: {t['water_ml']} of {g['water_ml']} ml", "ListBullet"),
        para(f"Caffeine: {t['caffeine_mg']} mg, protein: {t['protein_g']} g, food: {t['calories_in']} kcal", "ListBullet"),
        para("Vitals", "Heading1"),
    ]
    for key, label in (("heart_rate", "Heart rate"), ("spo2", "Blood oxygen"), ("bp_sys", "Blood pressure (systolic)"),
                       ("bp_dia", "Blood pressure (diastolic)"), ("weight", "Weight"), ("sleep", "Sleep"), ("mood", "Mood")):
        body.append(para(reading(key, label), "ListBullet"))
    body += [para("Cycle", "Heading1"), para(describe_cycle(state))]
    recent = state["cycle"]["entries"][-10:]
    if recent:
        body.append(table([["Day", "Flow", "Symptoms", "Mood"]] + [[e["day"], e["flow"], e["symptoms"], e["mood"]] for e in recent]))
    body.append(para("Cycle phases are calendar estimates for personal tracking, not medical advice or contraception.", "Quote"))
    body.append(para("Medications and supplements", "Heading1"))
    if state["medications"]:
        body.append(table([["Name", "Dose", "Schedule", "Today", "Doses left"]] + [
            [m["name"], m["dosage"], m["schedule"], "Taken" if m["taken_today"] else "Due", m["stock"]]
            for m in state["medications"]]))
    else:
        body.append(para("None added."))
    if any(ident[f] for f in ID_FIELDS):
        body.append(para("Medical ID", "Heading1"))
        body.append(table([["Name", ident["name"]], ["Blood type", ident["blood_type"]], ["Allergies", ident["allergies"]],
                           ["Conditions", ident["conditions"]], ["Emergency contact", ident["emergency_contact"]]]))
    return {
        "format": "edx-quill", "version": 1,
        "meta": {"title": f"EDX-HEALTH report {state['today']}", "author": ident["name"] or "EDX-HEALTH",
                 "pageSize": "A4", "marginTwips": 1440},
        "body": body,
    }


def export_quill(state: dict) -> Path:
    init_dirs()
    out = backup_dir() / f"EDX-Health-Report-{state['today']}.quill.json"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(quill_document(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return out


# ---- the token -------------------------------------------------------------------------------------------------------

def hub_token() -> str:
    """The token other devices must send, made the first time it's needed and kept in ~/RBIHealth/hub.json."""
    path = base_dir() / "hub.json"
    try:
        token = json.loads(path.read_text(encoding="utf-8")).get("token", "")
        if isinstance(token, str) and len(token) >= 16:
            return token
    except (OSError, ValueError, AttributeError):
        pass
    base_dir().mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(18)
    path.write_text(json.dumps({"token": token}, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return token


def local_ips() -> list:
    """This computer's addresses on its networks: Tailscale's first when it has one."""
    found = []
    try:
        import subprocess
        out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=3).stdout.split()
        found += [ip for ip in out if ip]
    except (OSError, ValueError, Exception):  # tailscale isn't installed, or isn't running
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))     # no packet is sent; this only picks the outgoing interface
            ip = s.getsockname()[0]
            if ip not in found and not ip.startswith("127."):
                found.append(ip)
    except OSError:
        pass
    return found


# ---- HTTP --------------------------------------------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "EDX-HEALTH"
    protocol_version = "HTTP/1.1"
    token = ""
    verbose = False

    # -- helpers

    def log_message(self, fmt, *args):
        if self.verbose:
            sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def send_bytes(self, data: bytes, content_type: str, code: int = 200, headers: dict = None):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, obj, code: int = 200, headers: dict = None):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", code, headers)

    def fail(self, code: int, message: str):
        self.send_json({"ok": False, "error": message}, code)

    def from_this_computer(self) -> bool:
        """A request made on this computer itself, not passed on by a proxy (tailscale serve, nginx...)."""
        ip = self.client_address[0]
        if ip not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            return False
        if any(self.headers.get(h) for h in ("X-Forwarded-For", "Forwarded", "X-Real-IP", "Tailscale-User-Login")):
            return False
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return host in ("localhost", "127.0.0.1", "::1")

    def sent_token(self, query: dict) -> str:
        auth = self.headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        if self.headers.get("X-EDX-Token"):
            return self.headers["X-EDX-Token"].strip()
        if query.get("token"):
            return query["token"][0]
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == "edx_token":
                return value
        return ""

    def allowed(self, query: dict) -> bool:
        if self.from_this_computer():
            return True
        sent = self.sent_token(query)
        return bool(sent) and hmac.compare_digest(sent.encode(), self.token.encode())

    def read_json(self):
        """The request's JSON body, or None after answering with the reason it was refused."""
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            self.close_connection = True
            self.fail(415, "send JSON with Content-Type: application/json")
            return None
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self.close_connection = True
            self.fail(413, "the request is too big")
            return None
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except (ValueError, RecursionError):
            self.fail(400, "the body isn't valid JSON")
            return None
        if not isinstance(body, dict):
            self.fail(400, "the body must be a JSON object")
            return None
        return body

    # -- GET

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        path = url.path
        if not self.allowed(query):
            if path in STATIC and path != "/sw.js":
                page = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                        "<title>EDX-HEALTH</title><body style='background:#160c12;color:#f3c1c9;font-family:system-ui;padding:24px'>"
                        "<h2 style='color:#f0a359'>EDX-HEALTH</h2><p>This hub needs its token. On the computer that runs it, run "
                        "<code>edx-health url</code> and open the address it prints on this device.</p>")
                self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8", 401)
            else:
                self.fail(401, "this hub needs its token (run: edx-health url)")
            return
        if "token" in query and path in ("/", "/index.html"):
            # keep the token in a cookie and out of the address bar
            self.send_bytes(b"", "text/plain", 303, {
                "Location": "/",
                "Set-Cookie": f"edx_token={self.token}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict",
            })
            return
        if path in STATIC:
            name, ctype = STATIC[path]
            try:
                data = (PWA_DIR / name).read_bytes()
            except OSError:
                self.fail(404, "not found")
                return
            self.send_bytes(data, ctype, headers={"Content-Security-Policy":
                            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                            "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"})
            return
        if path == "/api/events":
            # every event this hub knows of: the Android app's Full edition trades journals with the hub this way
            self.send_json({"ok": True, "device": device_id(), "events": read_all()})
            return
        state = load()
        if path == "/api/state":
            self.send_json({"ok": True, "device": device_id(), "state": state, "cycle_text": describe_cycle(state)})
        elif path == "/api/status":
            t = state["totals"]
            hr = state["latest"].get("heart_rate")
            self.send_json({"ok": True, "today": state["today"], "steps": t["steps"], "move_kcal": t["move_kcal"],
                            "water_ml": t["water_ml"], "live_bpm": hr["val"] if hr else 0,
                            "cycle_day": state["cycle"]["cycle_day"], "events": state["events"], "devices": state["devices"]})
        elif path == "/api/widget":
            self.send_json(widget(state))
        elif path in ("/api/export/edx-quill", "/api/export/quill"):
            out = export_quill(state)
            self.send_bytes(out.read_bytes(), "application/vnd.edx.quill+json", headers={
                "Content-Disposition": f'attachment; filename="{out.name}"', "X-Saved-To": str(out)})
        else:
            self.fail(404, "not found")

    # -- POST

    def do_POST(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        path = url.path
        if not self.allowed(query):
            self.close_connection = True
            self.fail(401, "this hub needs its token (run: edx-health url)")
            return
        body = self.read_json()
        if body is None:
            return
        try:
            if path == "/api/batch":
                items = body.get("events", [])
                if not isinstance(items, list) or len(items) > 2000:
                    self.fail(400, "events must be a list of at most 2000")
                    return
                seen = {ev["id"] for ev in read_all()}
                added, errors = 0, []
                for item in items:
                    ev, why = accept_client_event(item, seen)
                    if why:
                        errors.append(why)
                    if ev:
                        append_event(ev)
                        seen.add(ev["id"])
                        added += 1
                # ok even when some were refused: the phone must drop them, or it would send them forever
                self.send_json({"ok": True, "added": added, "refused": errors})
            elif path in ("/api/watch", "/api/ingest/apple", "/api/ingest/android"):
                default = {"/api/ingest/apple": "Apple_Watch", "/api/ingest/android": "Android"}.get(path, "Watch")
                self.send_json({"ok": True, "imported": ingest_payload(body, default)})
            elif path == "/api/live/bpm":
                bpm = body.get("bpm")
                if isinstance(bpm, str):
                    try:
                        bpm = float(bpm)
                    except ValueError:
                        bpm = None
                if not is_number(bpm) or problem("metric", "heart_rate", bpm):
                    self.fail(400, "bpm must be a number between 25 and 250")
                    return
                record("metric", "heart_rate", whole(round(bpm)), "", "live", str(body.get("source") or "BLE")[:40])
                self.send_json({"ok": True, "live_bpm": whole(round(bpm))})
            else:
                self.fail(404, "not found")
        except ValueError as e:
            self.fail(400, str(e))


def make_server(host: str = "0.0.0.0", port: int = PORT, verbose: bool = False) -> ThreadingHTTPServer:
    init_dirs()
    Handler.token = hub_token()
    Handler.verbose = verbose
    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer((host, port), Handler)


def phone_urls(port: int = PORT) -> list:
    token = hub_token()
    return [f"http://{ip}:{port}/?token={token}" for ip in local_ips()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="edx-health serve", description="EDX-HEALTH hub: the phone app and watch webhooks.")
    ap.add_argument("--port", type=int, default=int(os.environ.get("EDX_HEALTH_PORT") or PORT))
    ap.add_argument("--local", action="store_true", help="listen on this computer only (127.0.0.1)")
    ap.add_argument("--url", action="store_true", help="print the address for your phone (with its token) and stop")
    ap.add_argument("--new-token", action="store_true", help="make a new token (other devices must open the new address)")
    ap.add_argument("--widget", action="store_true", help="print the widget summary as JSON and stop (no server needed)")
    ap.add_argument("--verbose", action="store_true", help="log every request")
    args = ap.parse_args(argv)

    if args.new_token:
        (base_dir() / "hub.json").unlink(missing_ok=True)
    if args.widget:
        print(json.dumps(widget(load()), ensure_ascii=False))
        return 0
    if args.url:
        urls = phone_urls(args.port)
        print("\n".join(urls) if urls else f"http://localhost:{args.port}/   (no network address found)")
        return 0
    try:
        httpd = make_server("127.0.0.1" if args.local else "0.0.0.0", args.port, args.verbose)
    except OSError as e:
        print(f"EDX-HEALTH can't listen on port {args.port}: {e}. Is it already running?", file=sys.stderr)
        return 1
    print(f"EDX-HEALTH hub on http://localhost:{args.port}/  ({device_id()}, journals in {sync_dir()})", flush=True)
    if not args.local:
        for url in phone_urls(args.port):
            print(f"  on your phone: {url}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
