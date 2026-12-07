"""
Done on an appointment closes it (issue 58, found by the lived week, 2026-12-07).

An appointment (and a fixed library item, issues 17 and 47) is locked in place
as an anchor. The plan's anchor block carried no type, so the runtime called it
a `timeblock` (`runtime._normalize_conceptual_node`). Done on Home (`mark`)
then found no appointment file for a "timeblock" and only logged the day: the
appointment stayed open, "Due soon" listed it as overdue days later, and the
Yesterday check-in did not count it as something to log.

Now an anchor that comes from the library (`source_rule` appointment or
fixed_library_item) keeps its own type on the plan, so Done closes it (a one-off,
issue 53) and a finished one is not planned again. The day template's fixed
blocks are unchanged (still `timeblock`).
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from modules.scheduler.kairos_v2 import KairosV2Scheduler  # noqa: E402
from modules.scheduler.runtime import build_runtime_items_from_conceptual_blocks  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402


def fixed(name, start, end):
    return {"name": name, "type": "timeblock", "start_time": start, "end_time": end, "reschedule": "never"}


DAY = {"name": "My Day", "type": "day", "children": [
    {**fixed("Core Sleep", "00:00", "08:30"), "category": "sleep"}, fixed("Lunch", "13:00", "13:30")]}
NOW = datetime(2026, 4, 16, 9, 0)


def runtime_items(files):
    with temporary_kairos_user_fixture() as fixture:
        user = fixture["user_dir"]
        for folder in ("days", "tasks", "habits"):
            for name in os.listdir(os.path.join(user, folder)):
                os.remove(os.path.join(user, folder, name))
        _write(os.path.join(user, "days", "my_day.yml"), DAY)
        _seed(user, files)
        with redirect_stdout(io.StringIO()):
            result = KairosV2Scheduler({"now": NOW, "start_from_now": True}).generate_schedule(NOW.date())
    blocks = (result.get("schedule", {}).get("conceptual_schedule") or {}).get("conceptual_blocks")
    return {item["name"]: item for item in build_runtime_items_from_conceptual_blocks(blocks)}


DENTIST = {"appointments/dentist.yml": {"name": "Dentist", "type": "appointment", "date": "2026-04-16", "time": "16:30", "duration": 45}}


class ThePlanKeepsTheType(unittest.TestCase):
    def test_an_appointment_is_an_appointment_on_the_plan(self):
        items = runtime_items(DENTIST)
        self.assertEqual(items["Dentist"]["type"], "appointment")
        self.assertTrue(items["Dentist"]["anchored"])

    def test_a_fixed_library_task_is_a_task_on_the_plan(self):
        items = runtime_items({"tasks/file_taxes.yml": {"name": "File taxes", "type": "task", "duration": 30,
                                                        "start_time": "15:00", "reschedule": "never", "due_date": "2026-04-16"}})
        self.assertEqual(items["File taxes"]["type"], "task")

    def test_the_day_templates_fixed_blocks_stay_timeblocks(self):
        items = runtime_items(DENTIST)
        self.assertEqual(items["Lunch"]["type"], "timeblock")


class DoneClosesIt(unittest.TestCase):
    def test_done_on_the_planned_appointment_closes_it(self):
        from commands import mark as Mark
        from modules.scheduler import schedule_path_for_date
        today = NOW.date().isoformat()
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _seed(user, DENTIST)
            # The runtime list as Kairos writes it now: the appointment keeps its type.
            _write(schedule_path_for_date(today), {"items": [
                {"name": "Dentist", "type": "appointment", "kind": "anchor", "anchored": True,
                 "start_time": "16:30", "end_time": "17:15"}]})
            with redirect_stdout(io.StringIO()):
                Mark.run(["Dentist:completed"], {"date": today})
            with open(os.path.join(user, "appointments", "dentist.yml"), encoding="utf-8") as handle:
                saved = yaml.safe_load(handle)
        self.assertEqual(saved.get("status"), "completed")


if __name__ == "__main__":
    unittest.main()
