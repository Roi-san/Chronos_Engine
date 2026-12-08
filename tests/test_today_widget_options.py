"""
The Today widget's switches do what they say (issue 11, 2026-12-08).

The widget sends options with every re-plan (`today reschedule` with
properties); `commands/today.py` turns them into the run context. Kairos v2 read
the repair options, the timer profile, the template override and the weights,
but not these two, so the switches did nothing:

- **Buffers** (`buffers` -> `use_buffers`): off now plans this run without
  breathing room; on (the default) uses buffer_settings.yml as before.
- **Quick wins max minutes** (`quickwins` -> `quickwins_max_minutes`): the
  largest gap quick wins fill in this run, instead of quick_wins_settings.yml's
  `max_minutes` (0 = no quick wins).

Timer Breaks, Sprints, Ignore Trends and the status match threshold have
nothing in v2 to switch (breaks belong to the timer, issue 18; trends are not
built; the threshold was replaced by Grace), so the widget hides them.
"""
import os
import sys
import unittest
from datetime import datetime

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from modules.scheduler.kairos_v2 import KairosV2Scheduler  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402
from test_kairos_v2_gaps_and_breathing_room import (  # noqa: E402
    BREATHING_ON, LIGHT_DAY, SLEEP, _items,
)


def plan(children, files, now, settings=None, **context):
    with temporary_kairos_user_fixture() as fixture:
        user_dir = fixture["user_dir"]
        days_dir = os.path.join(user_dir, "days")
        for name in os.listdir(days_dir):
            os.remove(os.path.join(days_dir, name))
        os.remove(os.path.join(user_dir, "habits", "stretch_break.yml"))
        os.remove(os.path.join(user_dir, "tasks", "deep_work_sprint.yml"))
        os.remove(os.path.join(user_dir, "tasks", "inbox_zero_sweep.yml"))
        _write(os.path.join(days_dir, "day.yml"), {"name": "Day", "type": "day", "children": [SLEEP, *children]})
        _seed(user_dir, {**(settings or {}), **files})
        ctx = {"now": now, "start_from_now": True, **context}
        return KairosV2Scheduler(ctx).generate_schedule(now.date()).get("schedule", {})


class Buffers(unittest.TestCase):
    def test_on_or_not_sent_uses_the_settings(self):
        with_room = [("Journal", "11:00", "11:15"), ("Read", "11:20", "11:50"), ("Walk", "11:55", "12:25")]
        self.assertEqual(_items(plan(*LIGHT_DAY, BREATHING_ON)), with_room)
        self.assertEqual(_items(plan(*LIGHT_DAY, BREATHING_ON, use_buffers=True)), with_room)

    def test_off_plans_without_breathing_room(self):
        schedule = plan(*LIGHT_DAY, BREATHING_ON, use_buffers=False)
        self.assertEqual(_items(schedule), [
            ("Journal", "11:00", "11:15"), ("Read", "11:15", "11:45"), ("Walk", "11:45", "12:15")])
        self.assertEqual(schedule["breathing_room"]["minutes"], 0)


class QuickWins(unittest.TestCase):
    def test_the_settings_without_the_option(self):
        self.assertEqual(plan(*LIGHT_DAY)["quick_wins"]["max_minutes"], 15)

    def test_the_option_sets_the_largest_gap(self):
        self.assertEqual(plan(*LIGHT_DAY, quickwins_max_minutes=40)["quick_wins"]["max_minutes"], 40)

    def test_zero_means_no_quick_wins(self):
        quick = plan(*LIGHT_DAY, quickwins_max_minutes=0)["quick_wins"]
        self.assertEqual(quick["max_minutes"], 0)
        self.assertEqual(sum(len(fill.get("selected", [])) for fill in quick["fills"]), 0)


if __name__ == "__main__":
    unittest.main()
