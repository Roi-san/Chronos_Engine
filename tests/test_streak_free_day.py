"""
One free day, and a streak counted from the history (issue 64, decided by the
pilot 2026-12-08).

Found in the lived week (docs/scheduling/lived_week.md): Thursday the app was
not opened, so nothing was logged, and Stretch's streak went back to 1 on
Saturday even with the forgiving Skip (#63). The pilot: a day with nothing
should not be punished that much, "i should have the option to backlog check
in things. but if i skip 2 or more days ... the streak should go to 0".

The rule (recurrence.streak_at, used by every writer and reader of a streak):
- A daily item, or one on listed weekdays, gets one free day: a turn with
  nothing done and no Skip (nothing logged, or "missed") neither adds to nor
  breaks the streak. At most one free day in any 7 days; two in a row break it.
- A weekly, monthly, quarterly or yearly item gets no free turn (a week is
  already slack enough).
- The streak is counted from the item's history (`completion_dates`), so a day
  logged later (the check-in, up to 7 days back) mends a streak. Before, a date
  older than the last Done went into the history only.
- A number set by hand (or from before the history was kept) is kept while the
  history shows no break since it was written.
- `streak_free_day: false` in scheduling_settings.yml turns the free day off.
"""
import os
import sys
import unittest
from datetime import date, timedelta

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _write  # noqa: E402
from modules.scheduler import recurrence as Recurrence  # noqa: E402

MON = date(2026, 12, 14)  # the lived week: Monday 14 to Sunday 20 December 2026


def d(offset):
    return MON + timedelta(days=offset)


def iso(*offsets):
    return [d(o).isoformat() for o in offsets]


def log(user, day, name, status):
    _write(os.path.join(user, "schedules", "completions", f"{day.isoformat()}.yml"),
           {"entries": {f"{name}@08:00": {"name": name, "status": status,
                                          "scheduled_start": "08:00", "scheduled_end": "08:15"}}})


def habit(dates, streak, last=None, frequency="daily"):
    return {"name": "Stretch", "type": "habit", "frequency": frequency, "duration": 15,
            "completion_dates": list(dates), "current_streak": streak, "longest_streak": streak,
            "last_completed": last or (max(dates) if dates else None)}


class Writers(unittest.TestCase):
    """Done goes through routine_steps.record_history (Home, the check-in, did)."""

    def done(self, item, on, logs=(), settings=None):
        from modules.item_manager import read_item_data
        from utilities import routine_steps as RoutineSteps
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _write(os.path.join(user, "habits", "stretch.yml"), item)
            for day, status in logs:
                log(user, day, item["name"], status)
            if settings is not None:
                _write(os.path.join(user, "settings", "scheduling_settings.yml"), settings)
            RoutineSteps.record_history("habit", "Stretch", on.isoformat())
            return read_item_data("habit", "Stretch")

    def test_the_lived_week(self):
        # Done Mon-Wed, Thursday not opened, Friday skipped, Saturday done: 4.
        out = self.done(habit(iso(0, 1, 2), 3), d(5), logs=[(d(4), "skipped")])
        self.assertEqual(out["current_streak"], 4)

    def test_one_empty_day_is_free(self):
        self.assertEqual(self.done(habit(iso(0, 1, 2), 3), d(4))["current_streak"], 4)

    def test_missed_counts_as_nothing_done(self):
        # The check-in auto-misses what was not marked; that day is the free day too.
        out = self.done(habit(iso(0, 1, 2), 3), d(4), logs=[(d(3), "missed")])
        self.assertEqual(out["current_streak"], 4)

    def test_two_empty_days_in_a_row_break_it(self):
        self.assertEqual(self.done(habit(iso(0, 1, 2), 3), d(5))["current_streak"], 1)

    def test_one_free_day_in_any_seven(self):
        # Mon done, Tue free, Wed-Fri done, Sat empty (5 days after Tue), Sun done.
        out = self.done(habit(iso(0, 2, 3, 4), 4), d(6))
        self.assertEqual(out["current_streak"], 1)
        # Seven days apart: both free. Tue 15 and Tue 22 empty, the rest done.
        out = self.done(habit(iso(0, 2, 3, 4, 5, 6, 7), 7), d(9))
        self.assertEqual(out["current_streak"], 8)

    def test_a_weekly_item_gets_no_free_week(self):
        item = habit([(MON - timedelta(days=14)).isoformat()], 5, frequency="weekly")
        self.assertEqual(self.done(item, d(2))["current_streak"], 1)
        item = habit([(MON - timedelta(days=7)).isoformat()], 5, frequency="weekly")
        self.assertEqual(self.done(item, d(2))["current_streak"], 6)

    def test_listed_days_get_the_free_day(self):
        # Monday and Thursday: done Mon 7, Thu 10, nothing Mon 14, done Thu 17.
        item = habit(["2026-12-07", "2026-12-10"], 2, frequency="monday, thursday")
        self.assertEqual(self.done(item, d(3))["current_streak"], 3)

    def test_logging_an_older_day_mends_the_streak(self):
        # Mon, Tue done; Wed, Thu nothing; Fri, Sat done: 2. Then Thursday is logged.
        item = habit(iso(0, 1, 4, 5), 2)
        out = self.done(item, d(3))
        self.assertEqual(out["current_streak"], 5)  # Sat, Fri, Thu, Wed free, Tue, Mon: 5 done
        self.assertEqual(out["longest_streak"], 5)
        self.assertEqual(out["last_completed"], d(5).isoformat())

    def test_a_number_set_by_hand_is_kept(self):
        item = habit(iso(0), 40)
        self.assertEqual(self.done(item, d(1))["current_streak"], 41)
        self.assertEqual(self.done(item, d(2))["current_streak"], 41)  # Tuesday free

    def test_the_setting_turns_it_off(self):
        out = self.done(habit(iso(0, 1, 2), 3), d(4), settings={"streak_free_day": False})
        self.assertEqual(out["current_streak"], 1)

    def test_strict_skip_still_breaks(self):
        out = self.done(habit(iso(0, 1, 2), 3), d(4), logs=[(d(3), "skipped")],
                        settings={"skip_breaks_streak": True})
        self.assertEqual(out["current_streak"], 1)


class Live(unittest.TestCase):
    """What the Habit Tracker shows (recurrence.live_streak)."""

    def test_yesterday_empty_is_still_alive(self):
        with temporary_kairos_user_fixture():
            self.assertEqual(Recurrence.live_streak(habit(iso(0, 1, 2), 3), d(4)), 3)

    def test_two_empty_days_show_zero(self):
        with temporary_kairos_user_fixture():
            self.assertEqual(Recurrence.live_streak(habit(iso(0, 1, 2), 3), d(5)), 0)

    def test_counted_from_the_history(self):
        # A history longer than the stored number (a day logged later): the history wins.
        with temporary_kairos_user_fixture():
            self.assertEqual(Recurrence.live_streak(habit(iso(0, 1, 3, 4, 5), 2), d(6)), 5)


class Shipped(unittest.TestCase):
    def test_the_shipped_settings_keep_the_free_day(self):
        with open(os.path.join(ROOT_DIR, "user", "settings", "scheduling_settings.yml"), encoding="utf-8") as handle:
            settings = yaml.safe_load(handle) or {}
        self.assertNotEqual(settings.get("streak_free_day", True), False)


if __name__ == "__main__":
    unittest.main()
