"""
Fixed time blocks are time, not undone work (issue 59, decided by the pilot
2026-12-07: "agree").

Found in the lived week (docs/scheduling/lived_week.md): on Home every past
fixed block (work, Lunch, Dinner, exercise) was tagged "not marked", and the
Yesterday check-in auto-marked them "missed", so the day's log said
`work: missed`, `Lunch: missed` every day. The check-in rule from issue 7 already
treated time blocks as time, not to-dos.

Now:
- the check-in's rows say which are time blocks (`time_block`); auto-miss leaves
  them unlogged (status ""), so the log holds only what was done or not done;
  the popup folds them into a "Time blocks" section where one can still be
  logged by hand (for example exercise that did happen);
- Home's block rows carry `time_block`, and a past time block gets no
  "not marked" tag.
A time block is a block of type timeblock (and the other kinds of pure time:
anchor, buffer, break, free, sleep), the same set Kairos uses for a passed slot
(kairos_v2.TIME_BLOCK_TYPES, issue 14). An appointment or a fixed task keeps its
own type (issue 58), so it is still a to-do.
"""
import json
import os
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _write  # noqa: E402
from modules.scheduler import kairos_v2  # noqa: E402
from utilities.dashboard import home_api, server  # noqa: E402

DAY = "2030-01-01"
PLAN = {"items": [
    {"name": "Lunch", "type": "timeblock", "start_time": "12:00", "end_time": "12:30", "reschedule": "never"},
    {"name": "Pay rent", "type": "task", "start_time": "14:00", "end_time": "14:30"},
    {"name": "Dentist", "type": "appointment", "start_time": "16:00", "end_time": "17:00", "reschedule": "never"},
]}


def checkin(auto_miss=True):
    """GET the check-in for DAY against a fixture; returns (payload, the day's log entries)."""
    from modules.scheduler import schedule_path_for_date
    with temporary_kairos_user_fixture() as fixture:
        _write(schedule_path_for_date(DAY), PLAN)
        original = server.ROOT_DIR
        server.ROOT_DIR = os.path.dirname(fixture["user_dir"])
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.DashboardHandler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            port = httpd.server_address[1]
            flag = "true" if auto_miss else "false"
            with urlopen(f"http://127.0.0.1:{port}/api/yesterday/checkin?date={DAY}&auto_miss={flag}", timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        finally:
            httpd.shutdown()
            httpd.server_close()
            server.ROOT_DIR = original
        log_path = os.path.join(fixture["user_dir"], "schedules", "completions", f"{DAY}.yml")
        entries = {}
        if os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as handle:
                entries = (yaml.safe_load(handle) or {}).get("entries") or {}
    return body, entries


class TheCheckin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body, cls.entries = checkin()
        cls.rows = {row["name"]: row for row in cls.body.get("rows") or []}

    def test_rows_say_which_are_time_blocks(self):
        self.assertTrue(self.body.get("ok"), str(self.body)[:300])
        self.assertTrue(self.rows["Lunch"]["time_block"])
        self.assertFalse(self.rows["Pay rent"]["time_block"])
        self.assertFalse(self.rows["Dentist"]["time_block"])

    def test_auto_miss_leaves_time_blocks_unlogged(self):
        logged = {entry["name"]: entry["status"] for entry in self.entries.values()}
        self.assertEqual(logged, {"Pay rent": "missed", "Dentist": "missed"})
        self.assertEqual(self.rows["Lunch"]["status"], "")
        self.assertFalse(self.rows["Lunch"]["auto_missed"])
        self.assertEqual(self.body["auto_missed_added"], 2)


class HomeBlocks(unittest.TestCase):
    def test_which_blocks_are_time(self):
        self.assertTrue(home_api.is_time_block({"type": "timeblock"}))
        self.assertTrue(home_api.is_time_block({"type": "Sleep"}))
        self.assertTrue(home_api.is_time_block({"type": "", "category": "sleep"}))
        for kind in ("task", "habit", "routine", "appointment", ""):
            self.assertFalse(home_api.is_time_block({"type": kind}), kind)

    def test_one_list_of_time_kinds(self):
        self.assertEqual(home_api.TIME_BLOCK_TYPES, kairos_v2.TIME_BLOCK_TYPES)
        self.assertEqual(server.CHECKIN_TIME_BLOCK_TYPES, kairos_v2.TIME_BLOCK_TYPES)


if __name__ == "__main__":
    unittest.main()
