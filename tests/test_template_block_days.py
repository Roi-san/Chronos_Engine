"""
A block in a day template can name its own days (2026-12-08).

Life Setup lets every row pick days (Work Monday to Friday, Gym Tuesday and
Thursday, a later sleep at the weekend) but used to drop them when it saved,
and Kairos never read a block's own `days`: Work was planned on Saturday.
Now a block whose own `days` leave out today is not part of today's day; a
block without `days`, or with an empty list, is there every day; a `days`
value Kairos cannot read as a weekday keeps the block (nothing disappears
silently because of a typo).
"""
import os
import sys
import unittest
from datetime import datetime

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture
from modules.scheduler.kairos_v2 import KairosV2Scheduler

SATURDAY = datetime(2026, 12, 12, 7, 0, 0)
MONDAY = datetime(2026, 12, 14, 7, 0, 0)
TUESDAY = datetime(2026, 12, 15, 7, 0, 0)


def _block(name, start, end, **extra):
    node = {"type": "timeblock", "name": name, "start_time": start, "end_time": end,
            "reschedule": "never", "flexible": False, "essential": True,
            "tags": ["anchor"], "category": extra.pop("category", name.lower())}
    node.update(extra)
    return node


SKELETON = {
    "name": "Life Skeleton",
    "type": "day",
    "children": [
        _block("Core Sleep", "23:00", "07:00", category="sleep", tags=["anchor", "sleep"]),
        _block("Work", "09:00", "17:00", days=["monday", "tuesday", "wednesday", "thursday", "friday"]),
        _block("Gym", "18:00", "19:00", days=["tue", "Thu"]),
        _block("Lunch", "12:30", "13:00", category="meals"),
        _block("Reading", "20:00", "20:30", days=[]),
        _block("Odd", "21:00", "21:15", days=["someday"]),
    ],
}


def _plan(now):
    with temporary_kairos_user_fixture() as fixture:
        days_dir = os.path.join(fixture["user_dir"], "days")
        for name in os.listdir(days_dir):
            os.remove(os.path.join(days_dir, name))
        with open(os.path.join(days_dir, "life_skeleton.yml"), "w", encoding="utf-8") as handle:
            yaml.safe_dump(SKELETON, handle, sort_keys=False)
        result = KairosV2Scheduler({"now": now}).generate_schedule(now.date())
    schedule = result.get("schedule", {})
    blocks = schedule.get("conceptual_schedule", {}).get("conceptual_blocks", [])
    return schedule, {str(block.get("name")) for block in blocks}


class TestTemplateBlockDays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saturday, cls.saturday_names = _plan(SATURDAY)
        cls.monday, cls.monday_names = _plan(MONDAY)
        cls.tuesday, cls.tuesday_names = _plan(TUESDAY)

    def test_the_template_is_chosen_every_day(self):
        for schedule in (self.saturday, self.monday, self.tuesday):
            self.assertEqual((schedule.get("day_template") or {}).get("name"), "Life Skeleton")

    def test_work_monday_to_friday_is_not_on_saturday(self):
        self.assertNotIn("Work", self.saturday_names)
        self.assertIn("Work", self.monday_names)

    def test_short_and_capitalised_day_names_are_understood(self):
        self.assertIn("Gym", self.tuesday_names)
        self.assertNotIn("Gym", self.monday_names)

    def test_a_block_without_days_or_with_an_empty_list_is_there_every_day(self):
        for names in (self.saturday_names, self.monday_names):
            self.assertIn("Lunch", names)
            self.assertIn("Reading", names)

    def test_days_kairos_cannot_read_keep_the_block(self):
        self.assertIn("Odd", self.saturday_names)

    def test_the_plan_says_which_blocks_are_not_on_today(self):
        left_out = (self.saturday.get("day_template_blocks_not_today") or [])
        self.assertEqual(sorted(left_out), ["Gym", "Work"])


if __name__ == "__main__":
    unittest.main()
