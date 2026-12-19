#!/usr/bin/env python3
"""Tests for the EDX-HEALTH hub (server/edx_health_server.py): python3 -m unittest discover -s tests

The journal in tests/fixtures/sync is also replayed by the RBIScript app (tests/health_test.rbis); both must give
exactly tests/fixtures/expected_state.json.
"""

import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT / "server"))
import edx_health_server as hub  # noqa: E402

TODAY = "2026-03-15"


class TempHome(unittest.TestCase):
    """Gives each test its own ~/RBIHealth."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="edx-health-test-"))
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self._old = {k: os.environ.get(k) for k in ("RBIHEALTH_DIR", "EDX_HEALTH_DEVICE")}
        os.environ["RBIHEALTH_DIR"] = str(self.home)
        os.environ["EDX_HEALTH_DEVICE"] = "testbox"
        self.addCleanup(self._restore)
        hub.init_dirs()

    def _restore(self):
        for k, v in self._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class FoldTests(TempHome):
    def test_fixture_folds_to_the_expected_state(self):
        expected = json.loads((FIXTURES / "expected_state.json").read_text(encoding="utf-8"))
        self.assertEqual(hub.load(TODAY, FIXTURES / "sync"), expected)

    def test_an_event_in_two_journals_counts_once(self):
        events = hub.read_all(FIXTURES / "sync")
        self.assertEqual(len(events), 53)
        self.assertEqual(len({e["id"] for e in events}), 53)
        self.assertEqual(events, sorted(events, key=lambda e: (e["t"], e["id"])))

    def test_readings_outside_a_sensible_range_are_refused(self):
        self.assertIsNone(hub.problem("metric", "heart_rate", 72))
        for kind, key, val in (("metric", "heart_rate", 900), ("metric", "steps", -5), ("metric", "made_up", 1),
                               ("cycle", "Torrential", 0), ("med_add", "  ", 30), ("setting", "id.shoe_size", 0),
                               ("med_refill", "X", 0), ("nonsense", "x", 1)):
            self.assertIsNotNone(hub.problem(kind, key, val), (kind, key, val))
        with self.assertRaises(ValueError):
            hub.record("metric", "spo2", 20)
        self.assertEqual(hub.read_all(), [])

    def test_medication_supply(self):
        hub.record("med_add", "Vitamin D3", 4, "2000 IU", "09:00", day=TODAY)
        hub.record("med_take", "vitamin d3", 1, day=TODAY)
        state = hub.fold(hub.read_all(), TODAY)
        self.assertEqual((state["medications"][0]["stock"], state["medications"][0]["taken_today"]), (3, True))
        hub.record("med_take", "Vitamin D3", -1, day=TODAY)
        hub.record("med_refill", "Vitamin D3", 30, day=TODAY)
        hub.record("med_take", "Vitamin D3", 1, day="2026-03-14")
        state = hub.fold(hub.read_all(), TODAY)
        self.assertEqual((state["medications"][0]["stock"], state["medications"][0]["taken_today"]), (33, False))

    def test_cycle_maths(self):
        entries = [{"day": d, "flow": f} for d, f in (
            ("2026-01-05", "Medium"), ("2026-01-06", "Heavy"), ("2026-01-09", "Light"), ("2026-01-20", "Spotting"),
            ("2026-02-02", "Light"), ("2026-03-03", "Medium"))]
        starts = hub.period_starts(entries)
        self.assertEqual(starts, ["2026-01-05", "2026-02-02", "2026-03-03"])
        self.assertEqual(hub.average_length(starts), 29)
        self.assertEqual(hub.average_length(["2026-01-05"], 30), 30)
        self.assertEqual([hub.phase_name(d, 28) for d in (1, 5, 7, 9, 15, 16, 28, 29)],
                         ["Menstrual", "Menstrual", "Follicular", "Ovulatory", "Ovulatory", "Luteal", "Luteal", "Late"])

    def test_a_watchs_running_total_only_adds_what_is_new(self):
        self.assertEqual(hub.ingest_payload({"source": "Garmin", "steps": 4000, "bpm": 64}), 2)
        self.assertEqual(hub.ingest_payload({"source": "Garmin", "steps": 4500, "bpm": "66"}), 2)
        self.assertEqual(hub.ingest_payload({"source": "Garmin", "steps": 4500}), 0)
        self.assertEqual(hub.ingest_payload({"source": "Phone", "steps": 300, "mode": "add"}), 1)
        self.assertEqual(hub.ingest_payload({"source": "Garmin", "steps": True, "bpm": None, "spo2": "high"}), 0)
        state = hub.fold(hub.read_all())
        self.assertEqual(state["totals"]["steps"], 4800)
        self.assertEqual((state["latest"]["heart_rate"]["val"], state["latest"]["heart_rate"]["device"]), (66, "Garmin"))

    def test_the_report_is_an_edx_quill_document(self):
        doc = hub.quill_document(hub.load(TODAY, FIXTURES / "sync"))
        self.assertEqual((doc["format"], doc["version"], doc["meta"]["pageSize"]), ("edx-quill", 1, "A4"))
        styles = {"Normal", "Title", "Heading1", "Heading2", "Heading3", "Quote", "Code", "ListBullet", "ListNumber"}
        tables = 0
        for block in doc["body"]:
            self.assertIn(block["type"], ("paragraph", "table", "pageBreak"))
            if block["type"] == "paragraph":
                self.assertIn(block["style"], styles)
                for run in block["runs"]:
                    self.assertNotIn("\n", run["text"])
                    self.assertLessEqual(set(run.get("marks", [])), {"bold", "italic", "underline", "strike", "code"})
            else:
                tables += 1
                for row in block["rows"]:
                    for cell in row:
                        self.assertEqual(cell[0]["type"], "paragraph")
        self.assertEqual(tables, 3)

    def test_the_token_is_made_once_and_kept(self):
        first = hub.hub_token()
        self.assertGreaterEqual(len(first), 16)
        self.assertEqual(hub.hub_token(), first)


class HttpTests(TempHome):
    def setUp(self):
        super().setUp()
        self.httpd = hub.make_server("127.0.0.1", 0)
        self.port = self.httpd.server_address[1]
        thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.token = hub.hub_token()

    def call(self, path, body=None, headers=None, raw=None):
        """Returns (status, parsed JSON or bytes, headers)."""
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method="POST" if data is not None else "GET")
        if body is not None:
            req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        try:
            with urllib.request.build_opener(NoRedirect).open(req, timeout=10) as res:
                status, payload, hdrs = res.status, res.read(), res.headers
        except urllib.error.HTTPError as e:
            status, payload, hdrs = e.code, e.read(), e.headers
        if "json" in (hdrs.get("Content-Type") or ""):
            payload = json.loads(payload)
        return status, payload, hdrs

    def test_the_app_and_its_files_are_served(self):
        for path, kind in (("/", "text/html"), ("/app.js", "text/javascript"), ("/engine.js", "text/javascript"), ("/app.css", "text/css"),
                           ("/sw.js", "text/javascript"), ("/manifest.webmanifest", "application/manifest+json"),
                           ("/icon.svg", "image/svg+xml"), ("/icon-192.png", "image/png"), ("/icon-512.png", "image/png")):
            status, payload, headers = self.call(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(headers["Content-Type"].startswith(kind), path)
            if isinstance(payload, bytes):
                self.assertGreater(len(payload), 100, path)
        self.assertIn("script-src 'self'", self.call("/")[2]["Content-Security-Policy"])
        self.assertEqual(self.call("/manifest.webmanifest")[1]["display"], "standalone")
        self.assertEqual(self.call("/../server/edx_health_server.py")[0], 404)
        self.assertEqual(self.call("/api/nothing")[0], 404)

    def test_batch_is_recorded_once_however_often_it_is_sent(self):
        events = {"events": [
            {"id": "1773572400000_Phone_water_aaaaaa", "t": 1773572400000, "day": hub.today_iso(), "device": "Phone",
             "kind": "metric", "key": "water", "val": 250},
            {"kind": "med_add", "key": "Iron <b>", "val": 30, "unit": "14 mg", "note": "08:00"},
            {"kind": "metric", "key": "heart_rate", "val": 999},
            "nonsense",
        ]}
        status, answer, _ = self.call("/api/batch", events)
        self.assertEqual((status, answer["added"], len(answer["refused"])), (200, 2, 2))
        status, answer, _ = self.call("/api/batch", {"events": events["events"][:1]})
        self.assertEqual((status, answer["added"]), (200, 0))
        state = self.call("/api/state")[1]["state"]
        self.assertEqual(state["totals"]["water_ml"], 250)
        self.assertEqual(state["medications"][0]["name"], "Iron <b>")
        self.assertEqual(state["devices"], ["Phone"])
        self.assertTrue((self.home / "sync" / "journal_testbox.jsonl").is_file())

    def test_watch_webhooks(self):
        self.assertEqual(self.call("/api/watch", {"source": "Garmin", "steps": 4000, "bpm": 64})[1]["imported"], 2)
        self.assertEqual(self.call("/api/ingest/apple", {"steps": 900, "spo2": 0.98})[1]["imported"], 2)
        self.assertEqual(self.call("/api/ingest/android", {"sleep_hr": 7.5, "weight": 61})[1]["imported"], 2)
        self.assertEqual(self.call("/api/live/bpm", {"bpm": 71.6, "source": "Polar H10"})[1]["live_bpm"], 72)
        self.assertEqual(self.call("/api/live/bpm", {"bpm": 9000})[0], 400)
        status = self.call("/api/status")[1]
        self.assertEqual((status["steps"], status["live_bpm"]), (4900, 72))
        self.assertEqual(sorted(status["devices"]), ["Android", "Apple_Watch", "Garmin", "Polar_H10"])
        w = self.call("/api/widget")[1]
        self.assertEqual((w["steps"], w["steps_pct"], w["bpm"], w["meds_due"]), (4900, 49, 72, []))
        self.assertIn("4900 steps", w["text"])

    def test_every_event_can_be_fetched_and_sent_back_without_doubling(self):
        self.call("/api/watch", {"source": "Garmin", "steps": 4000, "bpm": 64})
        status, answer, _ = self.call("/api/events")
        self.assertEqual((status, len(answer["events"]), answer["device"]), (200, 2, "testbox"))
        self.assertEqual({e["key"] for e in answer["events"]}, {"steps", "heart_rate"})
        # a phone that already has them sends them straight back: nothing is added
        self.assertEqual(self.call("/api/batch", {"events": answer["events"]})[1]["added"], 0)
        # and one made on the phone keeps its id, time, day and device when the hub takes it
        mine = {"id": "1773572400000_Pixel_water_abc123", "t": 1773572400000, "day": "2026-03-15", "device": "Pixel",
                "kind": "metric", "key": "water", "val": 250, "unit": "ml", "note": ""}
        self.assertEqual(self.call("/api/batch", {"events": [mine]})[1]["added"], 1)
        self.assertIn(mine, self.call("/api/events")[1]["events"])
        self.assertEqual(self.call("/api/events", headers={"X-Forwarded-For": "203.0.113.9"})[0], 401)

    def test_posts_must_be_json(self):
        status, answer, _ = self.call("/api/watch", raw=b"steps=5000", headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 415)
        self.assertEqual(self.call("/api/watch", raw=b"{not json", headers={"Content-Type": "application/json"})[0], 400)
        self.assertEqual(self.call("/api/watch", raw=b"[1,2]", headers={"Content-Type": "application/json"})[0], 400)
        self.assertEqual(hub.read_all(), [])

    def test_other_devices_need_the_token(self):
        # a request passed on by a proxy, or made with another site's name, isn't "this computer"
        for headers in ({"X-Forwarded-For": "203.0.113.9"}, {"Host": "evil.example"}):
            self.assertEqual(self.call("/api/state", headers=headers)[0], 401)
            self.assertEqual(self.call("/", headers=headers)[0], 401)
            self.assertEqual(self.call("/api/watch", {"steps": 5}, headers=headers)[0], 401)
            self.assertEqual(self.call("/api/state", headers={**headers, "Authorization": "Bearer wrong"})[0], 401)
            self.assertEqual(self.call("/api/state", headers={**headers, "Authorization": f"Bearer {self.token}"})[0], 200)
            self.assertEqual(self.call("/api/state", headers={**headers, "X-EDX-Token": self.token})[0], 200)
            self.assertEqual(self.call(f"/api/state?token={self.token}", headers=headers)[0], 200)
            self.assertEqual(self.call("/api/state", headers={**headers, "Cookie": f"a=b; edx_token={self.token}"})[0], 200)
        self.assertEqual(hub.read_all(), [])

    def test_opening_the_phone_address_keeps_the_token_in_a_cookie(self):
        status, _, headers = self.call(f"/?token={self.token}", headers={"X-Forwarded-For": "203.0.113.9"})
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/")
        self.assertIn(f"edx_token={self.token}", headers["Set-Cookie"])
        self.assertIn("HttpOnly", headers["Set-Cookie"])

    def test_the_quill_export_is_saved_and_sent(self):
        self.call("/api/watch", {"steps": 1234})
        status, payload, headers = self.call("/api/export/edx-quill")
        self.assertEqual(status, 200)
        doc = payload            # already parsed: its content type is application/vnd.edx.quill+json
        self.assertEqual(doc["format"], "edx-quill")
        saved = Path(headers["X-Saved-To"])
        self.assertTrue(saved.name.endswith(".quill.json"))
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8")), doc)

    def test_big_requests_are_refused(self):
        # only the headers are sent: the hub must answer from the declared size, without waiting for the body
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(conn.close)
        conn.putrequest("POST", "/api/batch")
        conn.putheader("Content-Type", "application/json")
        conn.putheader("Content-Length", str(hub.MAX_BODY + 1))
        conn.endheaders()
        self.assertEqual(conn.getresponse().status, 413)
        self.assertEqual(hub.read_all(), [])


class ToolTests(TempHome):
    def make_database(self) -> Path:
        import sqlite3
        from datetime import datetime
        path = self.home / "inbox" / "Gadgetbridge"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE MI_BAND_ACTIVITY_SAMPLE (TIMESTAMP INTEGER, DEVICE_ID INTEGER, USER_ID INTEGER, "
                   "RAW_INTENSITY INTEGER, STEPS INTEGER, RAW_KIND INTEGER, HEART_RATE INTEGER)")
        db.execute("CREATE TABLE USER (ID INTEGER, NAME TEXT)")

        def at(day, hour, minute=0):
            return int(datetime.strptime(f"{day} {hour}:{minute}", "%Y-%m-%d %H:%M").timestamp())
        rows = [(at("2026-03-10", 8), 1, 1, 30, 40, 1, 255), (at("2026-03-10", 8, 1), 1, 1, 30, 60, 1, 71),
                (at("2026-03-10", 21), 1, 1, 30, 100, 1, 64), (at("2026-03-10", 21, 1), 1, 1, 0, 0, 1, 0),
                (at("2026-03-10", 9), 2, 1, 30, 150, 1, 254),      # a second band on the same day
                (at("2026-03-11", 7), 1, 1, 30, 500, 1, 58), (at(TODAY, 7), 1, 1, 30, 900, 1, 77)]
        db.executemany("INSERT INTO MI_BAND_ACTIVITY_SAMPLE VALUES (?,?,?,?,?,?,?)", rows)
        db.commit()
        db.close()
        return path

    def test_a_gadgetbridge_database_imports_once_with_one_total_per_day(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import gadgetbridge_import as gb
        path = self.make_database()
        self.assertTrue(gb.is_sqlite(path))
        self.assertFalse(gb.is_sqlite(FIXTURES / "garmin_days.csv"))
        self.assertEqual(gb.import_database(path, TODAY), 5)
        got = {(e["day"], e["key"]): e["val"] for e in hub.read_all()}
        self.assertEqual(got, {("2026-03-10", "steps"): 200, ("2026-03-10", "heart_rate"): 64,
                               ("2026-03-11", "steps"): 500, ("2026-03-11", "heart_rate"): 58,
                               (TODAY, "heart_rate"): 77})
        self.assertEqual(gb.import_database(path, TODAY), 0)
        self.assertEqual({e["device"] for e in hub.read_all()}, {"Gadgetbridge"})

    def test_bluetooth_heart_rate_measurements(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import ble_hr
        self.assertEqual(ble_hr.parse_heart_rate(bytes([0x00, 72])), 72)
        self.assertEqual(ble_hr.parse_heart_rate(bytes([0x01, 0x2C, 0x01])), 300)       # 16-bit value
        self.assertEqual(ble_hr.parse_heart_rate(bytes([0x16, 65, 1, 2])), 65)          # extra fields after it
        with self.assertRaises(ValueError):
            ble_hr.parse_heart_rate(b"\x01\x40")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


if __name__ == "__main__":
    unittest.main()
