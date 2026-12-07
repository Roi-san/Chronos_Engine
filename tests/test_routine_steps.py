"""
A finished routine counts its steps (decision D11, the pilot 2026-12-07: "yes,
the recommended option"; proposal D in
`docs/scheduling/planning_and_tracking_model.md`).

When a routine is marked done, by any path (Home's Done = `mark`, `complete`,
`did` and the Yesterday check-in, Start day's timer), each of its steps counts
once as done today: a log entry in the day's completion log (so the scheduler,
recurring items and commitments see it) and the step's own history
(`completion_dates`, streaks; a one-off task is closed). A step already done
today on its own is not counted again. Skip on the routine skips its steps for
today, except steps already done or skipped on their own. Steps get no points
of their own (the routine's points cover the routine; points are roadmap step 3).

Step entries carry `via: <routine>`. They have times only when the step is
also on today's plan as its own block, so Home does not list each step as a
separate block at the routine's time.

Fixture clock: Thursday 16 April 2026.
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from modules.scheduler import periods as Periods  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402

DAY = "2026-04-16"
BRUSH = {"name": "Brush teeth", "type": "habit", "frequency": "daily", "duration": 5,
         "completion_dates": ["2026-04-15"], "last_completed": "2026-04-15", "current_streak": 3, "longest_streak": 3}
READ = {"name": "Read a book", "type": "habit", "frequency": "daily", "duration": 20}
STRETCH = {"name": "Stretch", "type": "habit", "frequency": "daily", "duration": 5}
PACK = {"name": "Pack bag", "type": "task", "status": "pending", "duration": 5}
WIND_DOWN = {"name": "Wind down", "type": "microroutine",
             "children": [{"name": "Stretch", "type": "habit"}]}
BEDTIME = {"name": "Bedtime Routine", "type": "routine", "frequency": "daily", "children": [
    {"name": "Brush teeth", "type": "habit"},
    {"name": "Read a book", "type": "habit"},
    {"name": "Wind down", "type": "microroutine"},
    {"name": "Pack bag", "type": "task"},
    {"name": "Lights low", "type": "timeblock"},   # not a step that can be done
]}
LIBRARY = {
    "habits/brush_teeth.yml": BRUSH,
    "habits/read_a_book.yml": READ,
    "habits/stretch.yml": STRETCH,
    "tasks/pack_bag.yml": PACK,
    "microroutines/wind_down.yml": WIND_DOWN,
    "routines/bedtime_routine.yml": BEDTIME,
}
ROUTINE_BLOCK = {"name": "Bedtime Routine", "type": "routine", "start_time": "22:00", "end_time": "22:35"}


class Day:
    """A fixture user with the library, today's plan and (optionally) a log."""

    def __init__(self, files=None, plan_items=None, log=None, meta=None):
        self.files = LIBRARY if files is None else files
        self.plan_items = [ROUTINE_BLOCK] if plan_items is None else plan_items
        self.log = log or {}
        self.meta = meta

    def __enter__(self):
        from modules.scheduler import schedule_path_for_date
        self._ctx = temporary_kairos_user_fixture()
        fixture = self._ctx.__enter__()
        self.user = fixture["user_dir"]
        _seed(self.user, self.files)
        payload = {"items": self.plan_items}
        if self.meta is not None:
            payload["schedule"] = self.meta
        _write(schedule_path_for_date(DAY), payload)
        if self.log:
            _write(self.log_path, {"entries": self.log})
        return self

    def __exit__(self, *exc):
        return self._ctx.__exit__(*exc)

    @property
    def log_path(self):
        return os.path.join(self.user, "schedules", "completions", f"{DAY}.yml")

    def entries(self):
        with open(self.log_path, encoding="utf-8") as handle:
            return (yaml.safe_load(handle) or {}).get("entries") or {}

    def by_name(self):
        out = {}
        for entry in self.entries().values():
            out.setdefault(entry["name"], []).append(entry)
        return out

    def item(self, folder, name):
        with open(os.path.join(self.user, folder, name), encoding="utf-8") as handle:
            return yaml.safe_load(handle)

    def mark(self, name, status, **props):
        from commands import mark as Mark
        with redirect_stdout(io.StringIO()) as out:
            Mark.run([f"{name}:{status}"], {"date": DAY, **props})
        return out.getvalue()


def steps_names(steps):
    return [step["name"] for step in steps]


class WhatTheStepsAre(unittest.TestCase):
    def test_from_the_routine_file_with_nested_steps_in_order(self):
        from utilities import routine_steps as RoutineSteps
        with Day():
            steps = RoutineSteps.steps_of("routine", "Bedtime Routine")
        self.assertEqual(steps_names(steps), ["Brush teeth", "Read a book", "Wind down", "Stretch", "Pack bag"])

    def test_from_the_day_template_when_the_routine_has_no_file(self):
        from utilities import routine_steps as RoutineSteps
        meta = {"day_template": {"name": "Day", "template": {"children": [
            {"name": "Morning Routine", "type": "routine", "start_time": "08:00",
             "children": [{"name": "Brush teeth", "type": "habit"}, {"name": "Make bed", "type": "habit"}]}]}}}
        with Day(meta=meta):
            steps = RoutineSteps.steps_of("routine", "Morning Routine", meta)
        self.assertEqual(steps_names(steps), ["Brush teeth", "Make bed"])

    def test_a_routine_inside_itself_does_not_loop(self):
        from utilities import routine_steps as RoutineSteps
        loop = {"name": "Loop", "type": "routine", "children": [
            {"name": "Brush teeth", "type": "habit"}, {"name": "Loop", "type": "routine"}]}
        with Day(files={**LIBRARY, "routines/loop.yml": loop}):
            steps = RoutineSteps.steps_of("routine", "Loop")
        self.assertEqual(steps_names(steps), ["Brush teeth"])


class DoneOnHome(unittest.TestCase):
    """Home's Done runs `mark "<routine>":completed`."""

    def test_each_step_counts_as_done_today(self):
        with Day() as day:
            out = day.mark("Bedtime Routine", "completed")
            names = day.by_name()
        for step in ("Brush teeth", "Read a book", "Wind down", "Stretch", "Pack bag"):
            self.assertEqual([e["status"] for e in names[step]], ["completed"], step)
            self.assertEqual(names[step][0]["via"], "Bedtime Routine")
        self.assertNotIn("Lights low", names)
        self.assertIn("5 steps", out)

    def test_the_scheduler_and_commitments_see_the_steps(self):
        with Day() as day:
            day.mark("Bedtime Routine", "completed")
            done = Periods.completed_names_by_date(day.user, date(2026, 4, 16), date(2026, 4, 16))
        self.assertTrue({"brush teeth", "read a book", "stretch", "bedtime routine"} <= done[date(2026, 4, 16)])

    def test_step_history_streaks_and_a_one_off_task(self):
        with Day() as day:
            day.mark("Bedtime Routine", "completed")
            brush = day.item("habits", "brush_teeth.yml")
            read = day.item("habits", "read_a_book.yml")
            pack = day.item("tasks", "pack_bag.yml")
        self.assertEqual(brush["completion_dates"], ["2026-04-15", DAY])
        self.assertEqual((brush["last_completed"], brush["current_streak"], brush["longest_streak"]), (DAY, 4, 4))
        self.assertEqual((read["completion_dates"], read["current_streak"]), ([DAY], 1))
        self.assertEqual(pack["status"], "completed")

    def test_a_step_done_on_its_own_counts_once(self):
        own = {"Read a book@15:00": {"name": "Read a book", "status": "completed",
                                     "scheduled_start": "15:00", "scheduled_end": "15:20"}}
        with Day(log=own) as day:
            day.mark("Bedtime Routine", "completed")
            names = day.by_name()
        self.assertEqual(len(names["Read a book"]), 1)
        self.assertNotIn("via", names["Read a book"][0])

    def test_no_separate_blocks_on_home_unless_the_step_is_planned_on_its_own(self):
        plan = [ROUTINE_BLOCK, {"name": "Stretch", "type": "habit", "start_time": "16:00", "end_time": "16:05"}]
        with Day(plan_items=plan) as day:
            day.mark("Bedtime Routine", "completed")
            names = day.by_name()
        self.assertIsNone(names["Brush teeth"][0]["scheduled_start"])
        self.assertEqual((names["Stretch"][0]["scheduled_start"], names["Stretch"][0]["scheduled_end"]), ("16:00", "16:05"))

    def test_steps_earn_no_points_of_their_own(self):
        from utilities import points as Points
        calls = []
        original = Points.award_on_complete
        # `**kwargs` since 2026-12-07: the day the points are for (`date_str`, issue 4).
        Points.award_on_complete = lambda item_type, name, minutes=None, **kwargs: calls.append(name) or 0
        try:
            with Day() as day:
                day.mark("Bedtime Routine", "completed")
        finally:
            Points.award_on_complete = original
        self.assertEqual(calls, ["Bedtime Routine"])


class SkipOnHome(unittest.TestCase):
    def test_skip_skips_the_steps_for_today(self):
        with Day() as day:
            day.mark("Bedtime Routine", "skipped")
            names = day.by_name()
            brush = day.item("habits", "brush_teeth.yml")
            pack = day.item("tasks", "pack_bag.yml")
        self.assertEqual(names["Brush teeth"][0]["status"], "skipped")
        self.assertEqual(names["Brush teeth"][0]["via"], "Bedtime Routine")
        self.assertEqual(brush["completion_dates"], ["2026-04-15"])   # not done
        self.assertEqual(pack["status"], "pending")

    def test_a_step_already_done_stays_done(self):
        own = {"Brush teeth@07:00": {"name": "Brush teeth", "status": "completed",
                                     "scheduled_start": "07:00", "scheduled_end": "07:05"}}
        with Day(log=own) as day:
            day.mark("Bedtime Routine", "skipped")
            names = day.by_name()
        self.assertEqual([e["status"] for e in names["Brush teeth"]], ["completed"])

    def test_skip_this_week_on_a_routine_skips_its_steps_only_today(self):
        with Day() as day:
            day.mark("Bedtime Routine", "skipped", skip="period")
            names = day.by_name()
        self.assertEqual(names["Bedtime Routine"][0].get("skip"), "period")
        self.assertNotIn("skip", names["Brush teeth"][0])

    def test_changing_your_mind_moves_the_steps_with_the_routine(self):
        with Day() as day:
            day.mark("Bedtime Routine", "completed")
            day.mark("Bedtime Routine", "skipped")
            names = day.by_name()
        self.assertEqual([e["status"] for e in names["Read a book"]], ["skipped"])

    def test_any_other_status_records_no_steps(self):
        with Day() as day:
            day.mark("Bedtime Routine", "completed")
            day.mark("Bedtime Routine", "partial")
            names = day.by_name()
        self.assertEqual(set(names), {"Bedtime Routine"})


class OtherPaths(unittest.TestCase):
    def test_did_and_the_yesterday_check_in(self):
        from commands import did as Did
        with Day() as day:
            with redirect_stdout(io.StringIO()):
                Did.run(["Bedtime Routine"], {"date": DAY, "status": "completed"})
            names = day.by_name()
        self.assertEqual(names["Stretch"][0]["status"], "completed")

    def test_start_day_the_timer(self):
        from modules.timer import main as Timer
        with Day() as day:
            Timer._record_schedule_completion(
                {"name": "Bedtime Routine", "type": "routine", "start": "22:00", "end": "22:35", "date": DAY})
            names = day.by_name()
        self.assertEqual(names["Read a book"][0]["status"], "completed")

    def test_complete_from_the_console(self):
        from commands import complete as Complete
        real_now = datetime.now().strftime("%Y-%m-%d")
        from modules.scheduler import schedule_path_for_date
        with Day() as day:
            _write(schedule_path_for_date(real_now), {"items": [ROUTINE_BLOCK]})
            with redirect_stdout(io.StringIO()):
                Complete.run(["routine", "Bedtime Routine"], {})
            with open(os.path.join(day.user, "schedules", "completions", f"{real_now}.yml"), encoding="utf-8") as handle:
                entries = (yaml.safe_load(handle) or {}).get("entries") or {}
        names = {e["name"]: e for e in entries.values()}
        self.assertEqual(names["Brush teeth"]["status"], "completed")
        self.assertEqual(names["Brush teeth"]["via"], "Bedtime Routine")

    def test_a_habit_is_not_a_routine(self):
        plan = [{"name": "Brush teeth", "type": "habit", "start_time": "07:00", "end_time": "07:05"}]
        with Day(plan_items=plan) as day:
            day.mark("Brush teeth", "completed")
            names = day.by_name()
        self.assertEqual(set(names), {"Brush teeth"})


if __name__ == "__main__":
    unittest.main()
