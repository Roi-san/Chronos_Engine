"""
What did not fit today is said, not hidden (issues 33 and 34, 2026-12-07).

Kairos records every item it meant to plan today but could not place
(`schedule.not_placed`): `no_room` when the free time ran out, `too_long` when
the item is longer than every free stretch of the day (so it cannot fit however
the day is arranged: split it). Items that are on the plan another way are not
listed: a step inside a routine on the day template, a lighter version planned
instead. Home says it: a note for what had a reason to be today (a habit, a
dated task, goal or commitment work), and a quieter line for plain open tasks
that are simply waiting for free time (issue 13).

Fixture clock: Thursday 16 April 2026, planning the whole day from 08:00.
"""
import os
import sys
import unittest

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from test_open_tasks import TIGHT, plan, task  # noqa: E402
from test_wished_time import fixed, habit, where  # noqa: E402
from utilities.dashboard import home_api  # noqa: E402

ROOMY = {"name": "Roomy Day", "type": "day", "children": [{**fixed("Core Sleep", "23:30", "07:30"), "category": "sleep"}]}


def not_placed(schedule):
    return {row["name"]: row for row in (schedule.get("not_placed") or {}).get("items") or []}


def notes(schedule):
    return home_api.plan_notes(schedule)


class WhatIsRecorded(unittest.TestCase):
    def test_a_habit_that_found_no_room(self):
        # One free stretch of 40 minutes: the dated task and the habit cannot both fit.
        s = plan({"habits/walk.yml": habit("Walk", 30),
                  "tasks/tax.yml": task("Tax form", due_date="2026-04-20")}, template=TIGHT)
        rows = not_placed(s)
        self.assertEqual(len(rows), 1)
        [(name, row)] = rows.items()
        self.assertEqual(where(s, name), [])
        self.assertEqual((row["reason"], row["minutes"], row["open_task_only"]), ("no_room", 30, False))

    def test_longer_than_every_free_stretch(self):
        s = plan({"tasks/thesis.yml": task("Write thesis chapter", 120, due_date="2026-04-20")}, template=TIGHT)
        row = not_placed(s)["Write thesis chapter"]
        self.assertEqual((row["reason"], row["minutes"]), ("too_long", 120))
        self.assertEqual(s["not_placed"]["longest_free_minutes"], 40)

    def test_a_plain_task_waiting_for_free_time(self):
        s = plan({"habits/walk.yml": habit("Walk", 30), "tasks/sort.yml": task("Sort photos")}, template=TIGHT)
        self.assertTrue(not_placed(s)["Sort photos"]["open_task_only"])
        self.assertNotIn("Walk", not_placed(s))

    def test_nothing_when_everything_fits(self):
        s = plan({"habits/walk.yml": habit("Walk", 30), "tasks/sort.yml": task("Sort photos")}, template=ROOMY)
        self.assertEqual(not_placed(s), {})
        self.assertEqual(notes(s), [])

    def test_a_step_of_a_routine_on_the_day_is_not_missing(self):
        day = {**ROOMY, "children": ROOMY["children"] + [
            {"name": "Morning Routine", "type": "routine", "start_time": "08:00", "end_time": "08:20",
             "children": [{"name": "Brush teeth", "type": "habit", "duration": 5}]}]}
        s = plan({"habits/brush.yml": habit("Brush teeth", 5)}, template=day)
        self.assertNotIn("Brush teeth", not_placed(s))


class WhatHomeSays(unittest.TestCase):
    def test_no_room(self):
        s = plan({"habits/walk.yml": habit("Walk", 30),
                  "tasks/tax.yml": task("Tax form", due_date="2026-04-20")}, template=TIGHT)
        [name] = not_placed(s)
        self.assertIn(f"Didn't fit today: {name}.", notes(s))

    def test_too_long(self):
        s = plan({"tasks/thesis.yml": task("Write thesis chapter", 120, due_date="2026-04-20")}, template=TIGHT)
        self.assertIn("Too long for any free time today (the longest free stretch is 40m): Write thesis chapter (2h). "
                      "Split it into smaller tasks, or make room.", notes(s))

    def test_waiting_tasks_are_one_quiet_line(self):
        s = plan({"habits/walk.yml": habit("Walk", 30), "tasks/a.yml": task("Sort photos"),
                  "tasks/b.yml": task("Call the bank")}, template=TIGHT)
        self.assertIn("Waiting for free time: 2 tasks (Call the bank, Sort photos).", notes(s))

    def test_a_long_list_is_shortened(self):
        meta = {"not_placed": {"longest_free_minutes": 300, "items": [
            {"name": f"Habit {i}", "minutes": 10, "reason": "no_room", "open_task_only": False} for i in range(1, 8)]}}
        self.assertIn("Didn't fit today: Habit 1, Habit 2, Habit 3, Habit 4, Habit 5 and 2 more.", notes(meta))


if __name__ == "__main__":
    unittest.main()
