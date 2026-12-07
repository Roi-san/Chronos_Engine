"""
A Skip neither adds to nor breaks a streak (issue 63, decided by the pilot
2026-12-07: "lets go with the slightly forgiving way cause thats part of the
philosophy ... if i truly skip smth then i mean so be it ... if i skip smth that
i can do later today ... it shouldnt break the day streak cause i can still do
it later").

Found in the lived week (docs/scheduling/lived_week.md): Stretch done Monday to
Wednesday, skipped Friday in the check-in, done Saturday: streak 1.

The rule (recurrence.next_streak, recurrence.live_streak): a streak counts the
turns done in a row, stepping over turns that were skipped (a Skip, "Skip this
week", or a Skip in the check-in or in "Missed today": a log entry with
`status: skipped`) and not done. A skipped turn does not add to the streak. A
turn with nothing logged, or only "missed", still breaks it. Done later on a day
that had a Skip counts as done (Done replaces the Skip in the log, and the day is
in the item's `completion_dates`). Strict instead: `skip_breaks_streak: true` in
scheduling_settings.yml.

Note: in the lived week Thursday had nothing logged (the app was not opened), so
there the streak still restarts on Saturday; only a Skip is forgiven.
Changed 2026-12-08 (issue 64, tests/test_streak_free_day.py): one day with
nothing done (nothing logged, or "missed") is now a free day, at most one in any
7 days, for a daily item; the expectations below that assumed one empty day
breaks a streak are updated and say so, and two empty days still break it.
"""
import os
import sys
import unittest
from datetime import date

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _write  # noqa: E402
from modules.scheduler import recurrence as Recurrence  # noqa: E402

MON, TUE, WED, THU, FRI, SAT = (date(2026, 4, d) for d in range(13, 19))


def days(*values):
    return {value for value in values}


class NextStreak(unittest.TestCase):
    def test_a_skipped_day_is_stepped_over(self):
        self.assertEqual(Recurrence.next_streak(3, MON, WED, "daily", skipped_days=days(TUE)), 4)

    def test_several_skipped_days(self):
        self.assertEqual(Recurrence.next_streak(3, MON, FRI, "daily", skipped_days=days(TUE, WED, THU)), 4)

    def test_a_day_with_nothing_logged_still_breaks_it(self):
        # Issue 64 (changed 2026-12-08; was 1): Wednesday with nothing is the free day.
        self.assertEqual(Recurrence.next_streak(3, MON, THU, "daily", skipped_days=days(TUE)), 4)
        # Two days with nothing still break it.
        self.assertEqual(Recurrence.next_streak(3, MON, FRI, "daily", skipped_days=days(TUE)), 1)

    def test_the_lived_week(self):
        # Done Mon-Wed (streak 3), Thursday nothing, Friday skipped, Saturday done.
        # Issue 64 (changed 2026-12-08; was 1): Thursday is the free day.
        self.assertEqual(Recurrence.next_streak(3, WED, SAT, "daily", skipped_days=days(FRI)), 4)
        # Had Thursday been skipped too, it would go on.
        self.assertEqual(Recurrence.next_streak(3, WED, SAT, "daily", skipped_days=days(THU, FRI)), 4)

    def test_without_skips_as_before(self):
        # Issue 64 (changed 2026-12-08; was 1): Tuesday is the free day; two empty days break it.
        self.assertEqual(Recurrence.next_streak(3, MON, WED, "daily"), 4)
        self.assertEqual(Recurrence.next_streak(3, MON, THU, "daily"), 1)
        self.assertEqual(Recurrence.next_streak(3, MON, TUE, "daily", skipped_days=days()), 4)

    def test_a_skipped_week(self):
        # Done in the week of 30 March, "Skip this week" in the week of 6 April, done Thursday 16.
        self.assertEqual(Recurrence.next_streak(2, date(2026, 4, 1), THU, "weekly",
                                                skipped_days=days(date(2026, 4, 8))), 3)
        self.assertEqual(Recurrence.next_streak(2, date(2026, 4, 1), THU, "weekly"), 1)

    def test_listed_days(self):
        # Monday and Thursday: done Mon 6, Thu 9 skipped, Mon 13 skipped, done Thu 16.
        self.assertEqual(Recurrence.next_streak(4, date(2026, 4, 6), THU, "monday, thursday",
                                                skipped_days=days(date(2026, 4, 9), MON)), 5)


class LiveStreak(unittest.TestCase):
    def item(self, last):
        return {"name": "Stretch", "frequency": "daily", "current_streak": 3, "last_completed": last.isoformat()}

    def test_alive_over_a_skipped_day(self):
        self.assertEqual(Recurrence.live_streak(self.item(MON), WED, skipped_days=days(TUE)), 3)

    def test_broken_by_a_day_with_nothing(self):
        # Issue 64 (changed 2026-12-08): Wednesday is the free day, Wednesday and Thursday break it.
        self.assertEqual(Recurrence.live_streak(self.item(MON), THU, skipped_days=days(TUE)), 3)
        self.assertEqual(Recurrence.live_streak(self.item(MON), FRI, skipped_days=days(TUE)), 0)


def log(user, day, entries):
    _write(os.path.join(user, "schedules", "completions", f"{day.isoformat()}.yml"), {"entries": entries})


def skip_entry(name, status="skipped", **extra):
    return {f"{name}@08:00": {"name": name, "status": status, "scheduled_start": "08:00", "scheduled_end": "08:15", **extra}}


HABIT = {"name": "Stretch", "type": "habit", "frequency": "daily", "duration": 15,
         "current_streak": 3, "longest_streak": 3, "last_completed": "2026-04-13",
         "completion_dates": ["2026-04-11", "2026-04-12", "2026-04-13"]}


class FromTheLogs(unittest.TestCase):
    """Done reads the skips from the day logs (`periods.skipped_names_by_date`)."""

    def done_on_wednesday(self, tuesday_entries, settings=None):
        from modules.item_manager import read_item_data
        from utilities import routine_steps as RoutineSteps
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _write(os.path.join(user, "habits", "stretch.yml"), HABIT)
            if tuesday_entries:
                log(user, TUE, tuesday_entries)
            if settings is not None:
                _write(os.path.join(user, "settings", "scheduling_settings.yml"), settings)
            RoutineSteps.record_history("habit", "Stretch", WED.isoformat())
            return read_item_data("habit", "Stretch")

    def test_a_skip_on_tuesday_keeps_it(self):
        self.assertEqual(self.done_on_wednesday(skip_entry("Stretch"))["current_streak"], 4)

    def test_skip_this_week_counts_as_a_skip(self):
        self.assertEqual(self.done_on_wednesday(skip_entry("Stretch", skip="period"))["current_streak"], 4)

    def test_names_match_without_case(self):
        self.assertEqual(self.done_on_wednesday(skip_entry("stretch"))["current_streak"], 4)

    def test_missed_or_nothing_breaks_it(self):
        # Issue 64 (changed 2026-12-08; was 1 for both): such a day is the free day...
        self.assertEqual(self.done_on_wednesday(skip_entry("Stretch", status="missed"))["current_streak"], 4)
        self.assertEqual(self.done_on_wednesday(None)["current_streak"], 4)
        # ... and with the free day off it breaks the streak, as before.
        off = {"streak_free_day": False}
        self.assertEqual(self.done_on_wednesday(skip_entry("Stretch", status="missed"), off)["current_streak"], 1)
        self.assertEqual(self.done_on_wednesday(None, off)["current_streak"], 1)

    def test_another_items_skip_does_not_count(self):
        # With the free day off (issue 64), so that only a Skip of Stretch's own could keep it.
        self.assertEqual(self.done_on_wednesday(skip_entry("Read"), {"streak_free_day": False})["current_streak"], 1)

    def test_strict_setting(self):
        self.assertEqual(self.done_on_wednesday(skip_entry("Stretch"), {"skip_breaks_streak": True})["current_streak"], 1)

    def test_live_streak_reads_the_logs_too(self):
        with temporary_kairos_user_fixture() as fixture:
            log(fixture["user_dir"], TUE, skip_entry("Stretch"))
            item = {**HABIT, "last_completed": "2026-04-13"}
            self.assertEqual(Recurrence.live_streak(item, WED), 3)
            # Issue 64 (changed 2026-12-08): Wednesday is the free day; Wednesday and Thursday break it.
            self.assertEqual(Recurrence.live_streak(item, THU), 3)
            self.assertEqual(Recurrence.live_streak(item, FRI), 0)


class Shipped(unittest.TestCase):
    def test_the_shipped_settings_are_forgiving(self):
        with open(os.path.join(ROOT_DIR, "user", "settings", "scheduling_settings.yml"), encoding="utf-8") as handle:
            settings = yaml.safe_load(handle) or {}
        self.assertFalse(settings.get("skip_breaks_streak", False))


if __name__ == "__main__":
    unittest.main()
