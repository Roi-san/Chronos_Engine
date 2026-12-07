"""
A task does not need a date or a goal to be planned (issue 13, the pilot
2026-12-07: "sometimes it's just a task ... all tasks may have a deadline or
priority, and so do goals").

Before, Kairos considered a library task only with a reason: a due date, a
deadline, a frequency, or a goal or commitment pushing it; any other task was
never planned. To hide that, `task_defaults.yml` gave every new task a due date
of tomorrow, so the next day it was "overdue" and pushed harder every day.

Now an open task (pending, no frequency) is always a candidate. It has no push
of its own: it fills the free time left after everything that has a reason to
be today (the day's template, recurring items, dated tasks, goal and commitment
work), highest priority first, then the oldest first. A date or a goal still
works as before and brings it forward. New tasks get no made-up due date.

Fixture clock: Thursday 16 April 2026, planning from 08:00.
"""
import io
import os
import shutil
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
from test_kairos_v2_direction import _seed, _write  # noqa: E402
from test_wished_time import DAY, fixed, habit, where, wish  # noqa: E402

NOW = datetime(2026, 4, 16, 8, 0)
# One free stretch of 40 minutes, 20:00-20:40 (the rest of the waking day is taken).
TIGHT = {"name": "Tight Day", "type": "day", "children": [
    {**fixed("Core Sleep", "23:30", "07:30"), "category": "sleep"},
    fixed("Busy", "07:30", "20:00"), fixed("Evening", "20:40", "23:30"),
]}


def plan(files, template=DAY):
    """Plan the day with exactly `files` as the library (the fixture's own items removed)."""
    with temporary_kairos_user_fixture() as fixture:
        user = fixture["user_dir"]
        for folder in ("days", "habits", "tasks", "routines", "subroutines", "microroutines", "goals",
                       "commitments", "milestones", "projects"):
            path = os.path.join(user, folder)
            for name in (os.listdir(path) if os.path.isdir(path) else []):
                if name.endswith(".yml"):
                    os.remove(os.path.join(path, name))
        _write(os.path.join(user, "days", "my_day.yml"), template)
        _seed(user, files)
        with redirect_stdout(io.StringIO()):
            result = KairosV2Scheduler({"now": NOW}).generate_schedule(NOW.date())
    return result.get("schedule", {})


def task(name, minutes=30, **extra):
    return {"name": name, "type": "task", "status": "pending", "duration": minutes, **extra}


def reasons(schedule, name):
    rows = (schedule.get("candidate_universe") or {}).get("candidates") or []
    return next((row.get("reasons") for row in rows if row.get("name") == name), None)


class PlainTasks(unittest.TestCase):
    def test_a_task_with_no_date_and_no_goal_is_planned(self):
        s = plan({"tasks/call_the_bank.yml": task("Call the bank")})
        self.assertEqual(len(where(s, "Call the bank")), 1)
        self.assertEqual(reasons(s, "Call the bank"), ["open_task"])

    def test_the_pilots_kind_of_task_with_no_length(self):
        # Home's capture writes duration 0 when no length is chosen (D1 plans it for 30).
        s = plan({"tasks/learn_german.yml": task("Learn German", minutes=0)})
        self.assertEqual(len(where(s, "Learn German")), 1)

    def test_finished_and_paused_tasks_stay_out(self):
        s = plan({"tasks/a.yml": task("Done one", status="completed"),
                  "tasks/b.yml": task("Paused one", status="paused")})
        self.assertEqual((where(s, "Done one"), where(s, "Paused one")), ([], []))

    def test_a_habit_without_a_frequency_still_waits_for_a_goal(self):
        # "Only when a goal or commitment asks" (D8) stays that.
        s = plan({"habits/gym.yml": {"name": "Gym", "type": "habit", "duration": 30}})
        self.assertEqual(where(s, "Gym"), [])

    def test_its_own_time_is_kept_as_a_wish(self):
        s = plan({"tasks/call.yml": task("Call mum", 15, when="evening")})
        row = wish(s, "Call mum")
        self.assertTrue(row and row["placed"], row)


class WhatComesFirst(unittest.TestCase):
    def test_the_days_rhythm_comes_before_a_plain_task(self):
        s = plan({"habits/walk.yml": habit("Walk", 30),
                  "tasks/sort.yml": task("Sort photos", priority="high")}, template=TIGHT)
        self.assertEqual((len(where(s, "Walk")), where(s, "Sort photos")), (1, []))

    def test_a_dated_task_comes_before_a_plain_one(self):
        s = plan({"tasks/tax.yml": task("Tax form", due_date="2026-04-20"),
                  "tasks/sort.yml": task("Sort photos", priority="urgent")}, template=TIGHT)
        self.assertEqual((len(where(s, "Tax form")), where(s, "Sort photos")), (1, []))

    def test_goal_work_comes_before_a_plain_task(self):
        goal = {"name": "Speak German", "type": "goal", "status": "active", "priority": "high"}
        s = plan({"goals/german.yml": goal,
                  "tasks/vocab.yml": task("Vocabulary list", goal="Speak German"),
                  "tasks/sort.yml": task("Sort photos", priority="high")}, template=TIGHT)
        self.assertEqual((len(where(s, "Vocabulary list")), where(s, "Sort photos")), (1, []))

    def test_highest_priority_first(self):
        s = plan({"tasks/a.yml": task("Low one", priority="low", created="2026-01-01"),
                  "tasks/b.yml": task("High one", priority="high", created="2026-04-10")}, template=TIGHT)
        self.assertEqual((len(where(s, "High one")), where(s, "Low one")), (1, []))

    def test_then_the_oldest_first(self):
        s = plan({"tasks/a.yml": task("Newer", priority="medium", created="2026-04-10"),
                  "tasks/b.yml": task("Older", priority="medium", created="2026-02-01")}, template=TIGHT)
        self.assertEqual((len(where(s, "Older")), where(s, "Newer")), (1, []))


class NewTasks(unittest.TestCase):
    def test_a_new_task_gets_no_made_up_due_date(self):
        from modules.item_manager import generic_handle_new, read_item_data
        shipped = os.path.join(ROOT_DIR, "user", "settings", "task_defaults.yml")
        with temporary_kairos_user_fixture() as fixture:
            settings = os.path.join(fixture["user_dir"], "settings")
            os.makedirs(settings, exist_ok=True)
            shutil.copy(shipped, os.path.join(settings, "task_defaults.yml"))   # read-only copy
            with redirect_stdout(io.StringIO()):
                generic_handle_new("task", "Call the bank", {})
                generic_handle_new("task", "Pay rent", {"due_date": "2026-05-01"})
            plain = read_item_data("task", "Call the bank")
            dated = read_item_data("task", "Pay rent")
        self.assertNotIn("due_date", plain)
        self.assertEqual(plain.get("status"), "pending")
        self.assertEqual(dated.get("due_date"), "2026-05-01")

    def test_the_shipped_defaults_say_so(self):
        with open(os.path.join(ROOT_DIR, "user", "settings", "task_defaults.yml"), encoding="utf-8") as handle:
            defaults = yaml.safe_load(handle) or {}
        self.assertNotIn("due_date", {str(k).lower() for k in defaults})


if __name__ == "__main__":
    unittest.main()
