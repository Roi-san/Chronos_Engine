"""
A lighter version keeps the streak, and adds to it (issue 68, decided by the
pilot 2026-12-08: "batch one it is an OK from me").

Found in a throwaway walk (Sick day, then re-plan): Kairos planned Short walk
instead of Walk, and Short walk counted toward the commitment, but not toward
Walk's streak. A sick day with the lighter version done used up Walk's free day
(one per 7 days, issue 64), or broke the streak when that was already used.

The rule (recurrence.streak_at, so every writer and reader follows it): a turn
where the item's lighter version was done (`mini_of` pointing at it, or its own
`mini_variant`) counts as done.
"""
import os
import sys
import unittest
from datetime import date, timedelta

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _write  # noqa: E402
from modules.scheduler import recurrence as Recurrence  # noqa: E402

MON = date(2026, 12, 14)


def d(offset):
    return MON + timedelta(days=offset)


def iso(*offsets):
    return [d(o).isoformat() for o in offsets]


def walk(dates, streak=0, **extra):
    item = {"name": "Walk", "type": "habit", "frequency": "daily", "duration": 30,
            "completion_dates": list(dates), "current_streak": streak, "longest_streak": streak,
            "last_completed": max(dates) if dates else None}
    item.update(extra)
    return item


def short_walk(dates, **extra):
    item = {"name": "Short walk", "type": "habit", "duration": 5, "mini_of": "Walk",
            "completion_dates": list(dates), "last_completed": max(dates) if dates else None}
    item.update(extra)
    return item


# Walk done Tue 8 to Fri 11 and Sun 13, nothing on Sat 12 (the free day, used),
# Short walk on the sick Monday 14, Walk again on Tuesday 15.
WALK_DAYS = iso(-6, -5, -4, -3, -1, 1)


class LighterVersionStreak(unittest.TestCase):

    def live(self, items, at, name="Walk"):
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            for filename, item in items.items():
                _write(os.path.join(user, "habits", filename), item)
            from modules.item_manager import read_item_data
            return Recurrence.live_streak(read_item_data("habit", name), at)

    def test_the_sick_day_from_the_walk(self):
        # Before issue 68 this was 1: Monday was a second empty day within 7.
        got = self.live({"walk.yml": walk(WALK_DAYS, 1), "short_walk.yml": short_walk(iso(0))}, d(1))
        self.assertEqual(got, 7)

    def test_without_the_lighter_version_it_still_breaks(self):
        got = self.live({"walk.yml": walk(WALK_DAYS, 1), "short_walk.yml": short_walk([])}, d(1))
        self.assertEqual(got, 1)

    def test_it_counts_on_the_day_itself(self):
        # Monday evening: Walk not done, Short walk done: the streak already shows it.
        got = self.live({"walk.yml": walk(iso(-3, -2, -1), 3), "short_walk.yml": short_walk(iso(0))}, d(0))
        self.assertEqual(got, 4)

    def test_mini_variant_on_the_full_item_counts_too(self):
        got = self.live({"walk.yml": walk(iso(-3, -2, -1), 3, mini_variant="Short walk"),
                         "short_walk.yml": short_walk(iso(0), mini_of=None)}, d(0))
        self.assertEqual(got, 4)

    def test_another_items_lighter_version_does_not_count(self):
        got = self.live({"walk.yml": walk(iso(-3, -2, -1), 3),
                         "short_run.yml": short_walk(iso(0), name="Short run", mini_of="Run")}, d(1))
        # Monday empty (the free day), Tuesday open: still 3.
        self.assertEqual(got, 3)

    def test_a_weekly_item_done_light_keeps_its_week(self):
        # Gym weekly: done the last two weeks, this week only Short gym.
        gym = {"name": "Gym", "type": "habit", "frequency": "weekly", "duration": 60,
               "completion_dates": iso(-14, -7), "current_streak": 2, "last_completed": d(-7).isoformat()}
        short = {"name": "Short gym", "type": "habit", "duration": 15, "mini_of": "Gym",
                 "completion_dates": iso(2), "last_completed": d(2).isoformat()}
        got = self.live({"gym.yml": gym, "short_gym.yml": short}, d(7), name="Gym")
        self.assertEqual(got, 3)

    def test_the_next_done_stores_it(self):
        # Walk done on Tuesday after the light Monday: the stored streak counts Monday.
        from modules.item_manager import read_item_data
        from utilities import routine_steps as RoutineSteps
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _write(os.path.join(user, "habits", "walk.yml"), walk(iso(-3, -2, -1), 3))
            _write(os.path.join(user, "habits", "short_walk.yml"), short_walk(iso(0)))
            RoutineSteps.record_history("habit", "Walk", d(1).isoformat())
            self.assertEqual(read_item_data("habit", "Walk")["current_streak"], 5)

    def test_next_streak_keeps_its_two_dates(self):
        # next_streak is the streak over just two days; it never looks anything up.
        self.assertEqual(Recurrence.next_streak(3, d(-1).isoformat(), d(0).isoformat(), "daily", skipped_days=[]), 4)

    def test_the_library_is_read_again_after_a_change(self):
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            from modules.item_manager import read_item_data
            _write(os.path.join(user, "habits", "walk.yml"), walk(iso(-3, -2, -1), 3))
            _write(os.path.join(user, "habits", "short_walk.yml"), short_walk([]))
            self.assertEqual(Recurrence.live_streak(read_item_data("habit", "Walk"), d(0)), 3)
            _write(os.path.join(user, "habits", "short_walk.yml"), short_walk(iso(0)))
            self.assertEqual(Recurrence.live_streak(read_item_data("habit", "Walk"), d(0)), 4)


if __name__ == "__main__":
    unittest.main()
