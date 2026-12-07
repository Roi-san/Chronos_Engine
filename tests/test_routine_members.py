"""
A routine on today's plan covers its steps, also when it comes from the library
(issue 51, 2026-12-07), and Done on a habit never closes it (issue 53).

#51. A routine placed as one block already holds its steps. For a routine on the
day template Kairos knew that (`covered_by_structure`, "member_of"); for a routine
from the library (with a frequency or a "when") it did not, so a daily "Brush
teeth" inside the Bedtime Routine was planned twice: inside the routine and on
its own. Now the same rule holds for both, with the routine's steps as D11
counts them (`utilities/routine_steps.steps_of`: its file, nested routines
too). When the routine is not on today's plan (not its day), its steps are
planned on their own as before. When it is on the plan but does not fit, Home
says so ("Didn't fit today: Bedtime Routine"); its steps are not planned
separately, as for a routine on the day template.

#53. `mark` treated every item without a `frequency` key as a one-off and wrote
the status onto it, so a habit with no frequency that a goal pushes got
`status: completed` on its first Done and was never planned again. Now only a
task or an appointment is a one-off; a habit or routine gets its history.

Fixture clock: Thursday 16 April 2026, planning the whole day from 08:00.
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402
from test_open_tasks import TIGHT, plan  # noqa: E402
from test_wished_time import fixed, habit, where  # noqa: E402

ROOMY = {"name": "Roomy Day", "type": "day", "children": [{**fixed("Core Sleep", "23:30", "07:30"), "category": "sleep"}]}
BEDTIME = {"name": "Bedtime Routine", "type": "routine", "frequency": "daily", "children": [
    {"name": "Brush teeth", "type": "habit"}, {"name": "Read a book", "type": "habit"},
    {"name": "Wind down", "type": "microroutine"}]}
WIND_DOWN = {"name": "Wind down", "type": "microroutine", "children": [{"name": "Stretch", "type": "habit"}]}
LIBRARY = {
    "routines/bedtime.yml": BEDTIME,
    "microroutines/wind_down.yml": WIND_DOWN,
    "habits/brush.yml": habit("Brush teeth", 5),
    "habits/read.yml": habit("Read a book", 20),
    "habits/stretch.yml": habit("Stretch", 5),
}


def covered(schedule):
    return {row["identity"]: row["covered_by"] for row in schedule["day_population"]["covered_by_structure"]}


class LibraryRoutines(unittest.TestCase):
    def test_its_steps_are_not_planned_twice(self):
        s = plan(LIBRARY, template=ROOMY)
        self.assertEqual(len(where(s, "Bedtime Routine")), 1)
        for step in ("Brush teeth", "Read a book", "Stretch"):
            self.assertEqual(where(s, step), [], step)
        self.assertEqual(covered(s)["habit:brush teeth"], "member_of:routine:bedtime routine")
        self.assertEqual(covered(s)["habit:stretch"], "member_of:routine:bedtime routine")

    def test_also_with_a_time_of_its_own(self):
        s = plan({**LIBRARY, "routines/bedtime.yml": {**BEDTIME, "when": "before bed"}}, template=ROOMY)
        self.assertEqual(where(s, "Brush teeth"), [])
        self.assertEqual(len(where(s, "Bedtime Routine")), 1)

    def test_not_its_day_means_the_steps_come_on_their_own(self):
        s = plan({**LIBRARY, "routines/bedtime.yml": {**BEDTIME, "frequency": "monday"}}, template=ROOMY)
        self.assertEqual(where(s, "Bedtime Routine"), [])
        self.assertEqual(len(where(s, "Brush teeth")), 1)

    def test_when_it_does_not_fit_home_says_so(self):
        # One free stretch of 40 minutes; the routine needs 5 + 20 + 5 = 30 minutes
        # plus a 45-minute dated task that takes the stretch first.
        files = {**LIBRARY, "tasks/tax.yml": {"name": "Tax form", "type": "task", "status": "pending",
                                              "duration": 40, "due_date": "2026-04-16"}}
        s = plan(files, template=TIGHT)
        self.assertEqual(where(s, "Bedtime Routine"), [])
        names = [row["name"] for row in s["not_placed"]["items"]]
        self.assertIn("Bedtime Routine", names)
        self.assertNotIn("Brush teeth", names)


class DoneNeverClosesAHabit(unittest.TestCase):
    def _mark(self, files, block, name):
        from commands import mark as Mark
        from modules.scheduler import schedule_path_for_date
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _seed(user, files)
            _write(schedule_path_for_date("2026-04-16"), {"items": [block]})
            with redirect_stdout(io.StringIO()):
                Mark.run([f"{name}:completed"], {"date": "2026-04-16"})
            path = os.path.join(user, list(files)[0])
            with open(path, encoding="utf-8") as handle:
                return yaml.safe_load(handle)

    def test_a_habit_without_a_frequency(self):
        gym = {"name": "Gym", "type": "habit", "duration": 30, "goal": "Get fit"}
        data = self._mark({"habits/gym.yml": gym}, {"name": "Gym", "type": "habit", "start_time": "18:00", "end_time": "18:30"}, "Gym")
        self.assertNotEqual(data.get("status"), "completed")
        self.assertEqual(data.get("completion_dates"), ["2026-04-16"])

    def test_a_task_still_closes(self):
        call = {"name": "Call the bank", "type": "task", "status": "pending", "duration": 15}
        data = self._mark({"tasks/call.yml": call}, {"name": "Call the bank", "type": "task", "start_time": "10:00", "end_time": "10:15"}, "Call the bank")
        self.assertEqual(data.get("status"), "completed")

    def test_an_appointment_closes(self):
        dentist = {"name": "Dentist", "type": "appointment", "date": "2026-04-16", "time": "15:00", "duration": 60}
        data = self._mark({"appointments/dentist.yml": dentist}, {"name": "Dentist", "type": "appointment", "start_time": "15:00", "end_time": "16:00"}, "Dentist")
        self.assertEqual(data.get("status"), "completed")


class EveryPathWritesTheHistory(unittest.TestCase):
    """Issue 24 (2026-12-07): Start day (the timer) and `did` (also the Yesterday
    check-in) wrote only the day's log, so streaks and milestone counts missed what
    was done there, and a task finished in Start day came back the next day. Now
    they write the item's history too, through the same function as Home's Done."""

    def _run(self, files, action):
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _seed(user, files)
            from modules.scheduler import schedule_path_for_date
            _write(schedule_path_for_date("2026-04-15"), {"items": [
                {"name": "Walk", "type": "habit", "start_time": "18:00", "end_time": "18:30"},
                {"name": "Call the bank", "type": "task", "start_time": "10:00", "end_time": "10:15"}]})
            with redirect_stdout(io.StringIO()):
                action()
            out = {}
            for rel in files:
                with open(os.path.join(user, rel), encoding="utf-8") as handle:
                    out[rel] = yaml.safe_load(handle)
            return out

    FILES = {"habits/walk.yml": {**habit("Walk", 30), "completion_dates": ["2026-04-14"], "last_completed": "2026-04-14",
                                 "current_streak": 2, "longest_streak": 2},
             "tasks/call.yml": {"name": "Call the bank", "type": "task", "status": "pending", "duration": 15}}

    def test_start_day(self):
        from modules.timer import main as Timer
        out = self._run(self.FILES, lambda: [
            Timer._record_schedule_completion({"name": "Walk", "type": "habit", "start": "18:00", "end": "18:30", "date": "2026-04-15"}),
            Timer._record_schedule_completion({"name": "Call the bank", "type": "task", "start": "10:00", "end": "10:15", "date": "2026-04-15"})])
        walk = out["habits/walk.yml"]
        self.assertEqual((walk["completion_dates"], walk["current_streak"]), (["2026-04-14", "2026-04-15"], 3))
        self.assertEqual(out["tasks/call.yml"]["status"], "completed")

    def test_the_yesterday_check_in(self):
        from commands import did as Did
        out = self._run(self.FILES, lambda: Did.run(["Walk"], {"date": "2026-04-15", "status": "completed",
                                                               "start_time": "18:00", "end_time": "18:30"}))
        self.assertEqual(out["habits/walk.yml"]["completion_dates"], ["2026-04-14", "2026-04-15"])

    def test_partial_or_skipped_writes_no_history(self):
        from commands import did as Did
        from modules.timer import main as Timer
        out = self._run(self.FILES, lambda: [
            Did.run(["Walk"], {"date": "2026-04-15", "status": "partial", "start_time": "18:00", "end_time": "18:30"}),
            Timer._record_schedule_completion({"name": "Call the bank", "type": "task", "start": "10:00", "end": "10:15",
                                               "date": "2026-04-15"}, status="skipped")])
        self.assertEqual(out["habits/walk.yml"]["completion_dates"], ["2026-04-14"])
        self.assertEqual(out["tasks/call.yml"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
