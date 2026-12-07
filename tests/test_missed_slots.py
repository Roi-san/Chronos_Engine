"""
A missed fixed-time item (issue 14, decision D4, the pilot 2026-12-07: "Late
window, then 'missed'").

Before: when you planned the rest of the day after an item's time had passed,
the item went into the next free gap, so a 10:30 morning routine showed up at
15:10. Now an item whose slot (a timed block of the day template, an item's own
time, or its part of the day) has passed comes back only for 3 hours after the
slot ended; after that it is not planned, and Home lists it under "Missed
today" with Done and Skip.

- The window: `late_window` on the item or the template block ("1h", "90m",
  0 / "never", "always"), else `missed_slot_window_minutes` in
  scheduling_settings.yml, else 180 minutes.
- A plain time block of the template (Lunch, Work) is time, not a to-do: once
  it has passed it simply goes (before, Home said it "didn't fit").
- A missed routine takes its steps with it (they are not planned one by one).
- Only when planning the rest of today ("from now"); a whole-day plan is not
  affected. Something done or skipped today is never "missed".

Design: `docs/scheduling/missed_slots.md`. Fixture day: Thursday 16 April 2026,
sleep 00:00-08:30 (the pilot's bedtime at midnight).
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
from test_kairos_v2_direction import _seed, _write  # noqa: E402
from utilities.dashboard import home_api  # noqa: E402


def fixed(name, start, end, **extra):
    return {"name": name, "type": "timeblock", "start_time": start, "end_time": end, "reschedule": "never", **extra}


def routine_slot(**extra):
    return {"name": "Morning Routine", "type": "routine", "start_time": "10:30", "end_time": "11:00", "duration": 30,
            "children": [{"name": "Brush teeth", "type": "habit", "duration": 5},
                         {"name": "Shower", "type": "habit", "duration": 15}], **extra}


def day(*children):
    return {"name": "My Day", "type": "day", "children": [
        {**fixed("Core Sleep", "00:00", "08:30"), "category": "sleep"}, *children, fixed("Dinner", "19:00", "19:30")]}


def habit(name, minutes, **extra):
    return {"name": name, "type": "habit", "duration": minutes, "frequency": "daily", **extra}


def plan(at, template=None, files=None, from_now=True, logs=None):
    now = datetime(2026, 4, 16, *at)
    with temporary_kairos_user_fixture() as fixture:
        user = fixture["user_dir"]
        for name in os.listdir(os.path.join(user, "days")):
            os.remove(os.path.join(user, "days", name))
        _write(os.path.join(user, "days", "my_day.yml"), template or day(routine_slot()))
        # Only what each test brings: the fixture's own tasks would fill the gaps.
        for folder in ("tasks", "habits"):
            for name in os.listdir(os.path.join(user, folder)):
                os.remove(os.path.join(user, folder, name))
        _seed(user, files or {})
        if logs:
            _write(os.path.join(user, "schedules", "completions", "2026-04-16.yml"), {"entries": logs})
        context = {"now": now, "start_from_now": True} if from_now else {"now": now}
        with redirect_stdout(io.StringIO()):
            result = KairosV2Scheduler(context).generate_schedule(now.date())
    return result.get("schedule", {})


def where(schedule, name):
    found = []

    def walk(blocks):
        for block in blocks or []:
            if str(block.get("name")) == name and not block.get("children"):
                found.append(f"{block.get('start_time')}-{block.get('end_time')}")
            walk(block.get("children"))

    walk(schedule.get("conceptual_schedule", {}).get("conceptual_blocks"))
    return found


def placed(schedule, name):
    """Anywhere on the plan, also as a block that has children (a routine)."""
    found = []

    def walk(blocks):
        for block in blocks or []:
            if str(block.get("name")) == name:
                found.append(f"{block.get('start_time')}-{block.get('end_time')}")
            walk(block.get("children"))

    walk(schedule.get("conceptual_schedule", {}).get("conceptual_blocks"))
    return found


def missed(schedule):
    return {row["name"]: row for row in (schedule.get("missed") or {}).get("items") or []}


def not_placed(schedule):
    return [row["name"] for row in (schedule.get("not_placed") or {}).get("items") or []]


class ATemplateSlot(unittest.TestCase):
    def test_more_than_three_hours_late_it_is_missed_not_planned(self):
        s = plan((15, 0))
        self.assertEqual(placed(s, "Morning Routine"), [])
        row = missed(s)["Morning Routine"]
        self.assertEqual(row["slot"], "10:30-11:00")
        self.assertEqual(row["late_until"], "14:00")
        self.assertEqual(row["type"], "routine")
        self.assertNotIn("Morning Routine", not_placed(s))

    def test_within_three_hours_it_comes_back(self):
        s = plan((13, 0))
        self.assertTrue(placed(s, "Morning Routine"))
        self.assertNotIn("Morning Routine", missed(s))

    def test_its_steps_go_with_it(self):
        s = plan((15, 0))
        self.assertEqual(where(s, "Brush teeth"), [])
        self.assertEqual(where(s, "Shower"), [])
        self.assertNotIn("Brush teeth", missed(s))

    def test_a_template_habit_without_a_length_comes_back_for_its_slot_length(self):
        s = plan((12, 30), template=day({"name": "Gym", "type": "habit", "start_time": "11:00", "end_time": "12:00"}))
        spans = where(s, "Gym")
        self.assertEqual(len(spans), 1, spans)
        start, end = [int(t[:2]) * 60 + int(t[3:]) for t in spans[0].split("-")]
        self.assertEqual(end - start, 60)
        self.assertNotIn("Gym", not_placed(s))

    def test_a_plain_time_block_just_passes(self):
        s = plan((15, 0), template=day({"name": "Lunch", "type": "timeblock", "start_time": "12:00", "end_time": "12:30"}))
        self.assertEqual(where(s, "Lunch"), [])
        self.assertNotIn("Lunch", missed(s))
        self.assertNotIn("Lunch", not_placed(s))

    def test_a_whole_day_plan_is_not_affected(self):
        s = plan((15, 0), from_now=False)
        self.assertEqual(placed(s, "Morning Routine"), ["10:30-11:00"])
        self.assertEqual(missed(s), {})

    def test_done_today_is_never_missed(self):
        log = {"Morning Routine@10:30": {"name": "Morning Routine", "status": "completed",
                                         "scheduled_start": "10:30", "scheduled_end": "11:00"}}
        s = plan((15, 0), logs=log)
        self.assertNotIn("Morning Routine", missed(s))


class TheWindow(unittest.TestCase):
    def test_never_comes_back(self):
        s = plan((11, 30), template=day(routine_slot(late_window="never")))
        self.assertIn("Morning Routine", missed(s))
        self.assertEqual(missed(s)["Morning Routine"]["late_until"], "11:00")

    def test_always_comes_back(self):
        s = plan((18, 0), template=day(routine_slot(late_window="always")))
        self.assertTrue(placed(s, "Morning Routine"))
        self.assertEqual(missed(s), {})

    def test_one_hour_on_the_item(self):
        s = plan((12, 30), template=day(routine_slot(late_window="1h")))
        self.assertEqual(missed(s)["Morning Routine"]["late_until"], "12:00")

    def test_the_setting(self):
        s = plan((12, 30), files={"settings/scheduling_settings.yml": {"missed_slot_window_minutes": 60}})
        self.assertIn("Morning Routine", missed(s))
        s = plan((11, 30), files={"settings/scheduling_settings.yml": {"missed_slot_window_minutes": 60}})
        self.assertNotIn("Morning Routine", missed(s))


class AnItemsOwnTime(unittest.TestCase):
    def test_a_clock_time(self):
        files = {"habits/vitamins.yml": habit("Vitamins", 5, start_time="10:45")}
        s = plan((15, 0), template=day(), files=files)
        self.assertEqual(where(s, "Vitamins"), [])
        self.assertEqual(missed(s)["Vitamins"]["slot"], "10:45-10:50")
        self.assertEqual(missed(s)["Vitamins"]["late_until"], "13:50")
        s = plan((12, 0), template=day(), files=files)
        self.assertTrue(where(s, "Vitamins"))
        self.assertEqual(missed(s), {})

    def test_a_part_of_the_day(self):
        files = {"habits/stretch.yml": habit("Stretch", 10, when="morning")}
        s = plan((15, 30), template=day(), files=files)
        self.assertEqual(where(s, "Stretch"), [])
        self.assertEqual(missed(s)["Stretch"]["slot"], "the morning")
        self.assertEqual(missed(s)["Stretch"]["late_until"], "15:00")
        s = plan((14, 0), template=day(), files=files)
        self.assertTrue(where(s, "Stretch"))

    def test_late_window_on_the_item_file(self):
        files = {"habits/vitamins.yml": habit("Vitamins", 5, start_time="10:45", late_window="always")}
        s = plan((18, 0), template=day(), files=files)
        self.assertTrue(where(s, "Vitamins"))


class Home(unittest.TestCase):
    def test_missed_rows_for_home(self):
        s = plan((15, 0))
        rows = home_api.missed_rows(s, completions={})
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row["name"], row["type"], row["start"], row["end"]), ("Morning Routine", "routine", "10:30", "11:00"))
        self.assertIn("10:30", row["text"])

    def test_gone_once_done_or_skipped(self):
        s = plan((15, 0))
        self.assertEqual(home_api.missed_rows(s, completions={"morning routine": "skipped"}), [])


class DidForSomethingNotOnThePlan(unittest.TestCase):
    """Home's Done on a missed item runs `did` with the slot's times and the item's type."""

    def test_did_writes_the_items_history(self):
        from commands import did as Did
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _seed(user, {"habits/vitamins.yml": habit("Vitamins", 5, start_time="10:45")})
            with redirect_stdout(io.StringIO()):
                Did.run(["Vitamins"], {"start_time": "10:45", "end_time": "10:50", "type": "habit",
                                       "date": "2030-01-02"})
            with open(os.path.join(user, "habits", "vitamins.yml"), encoding="utf-8") as handle:
                data = yaml.safe_load(handle)
        self.assertIn("2030-01-02", [str(d) for d in data.get("completion_dates") or []])


if __name__ == "__main__":
    unittest.main()
