"""
A broken streak shows 0 (issue 55, 2026-12-07).

`current_streak` is written at a Done (in turns, issue 30), so a habit stopped
two weeks ago kept showing its old streak in the Habit Tracker, the habit's
info, reviews, trends and achievements until its next Done. Readers now ask
`recurrence.live_streak(item, today)`: the stored streak while its last done
turn is this turn or the one before (still alive), else 0. The file is not
changed; the next Done starts again at 1, as before. The Habit Tracker's
`/api/habits` was checked over HTTP (docs/WORKLOG.md, 2026-12-07).
"""
import os
import sys
import unittest
from datetime import date

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from modules.scheduler import recurrence as Recurrence  # noqa: E402

THU = date(2026, 4, 16)  # week Mon 13 to Sun 19


def item(streak, last=None, frequency="daily", dates=None):
    data = {"name": "Read", "frequency": frequency, "current_streak": streak}
    if last is not None:
        data["last_completed"] = last
    if dates is not None:
        data["completion_dates"] = dates
    return data


class Daily(unittest.TestCase):
    def test_done_today_or_yesterday_is_alive(self):
        self.assertEqual(Recurrence.live_streak(item(5, "2026-04-16"), THU), 5)
        self.assertEqual(Recurrence.live_streak(item(5, "2026-04-15"), THU), 5)

    def test_a_missed_day_breaks_it(self):
        # One missed day is the free day (issue 64, changed 2026-12-08; was 0); two break it.
        self.assertEqual(Recurrence.live_streak(item(5, "2026-04-14"), THU), 5)
        self.assertEqual(Recurrence.live_streak(item(5, "2026-04-13"), THU), 0)
        self.assertEqual(Recurrence.live_streak(item(12, "2026-04-01"), THU), 0)


class Weekly(unittest.TestCase):
    def test_last_week_is_alive_two_weeks_ago_is_not(self):
        self.assertEqual(Recurrence.live_streak(item(3, "2026-04-08", "weekly"), THU), 3)
        self.assertEqual(Recurrence.live_streak(item(3, "2026-04-01", "weekly"), THU), 0)


class Fallbacks(unittest.TestCase):
    def test_the_latest_completion_date_when_there_is_no_last_completed(self):
        self.assertEqual(Recurrence.live_streak(item(4, dates=["2026-04-10", "2026-04-15"]), THU), 4)
        self.assertEqual(Recurrence.live_streak(item(4, dates=["2026-04-10"]), THU), 0)

    def test_no_streak_or_nothing_to_go_on(self):
        self.assertEqual(Recurrence.live_streak(item(0, "2026-04-16"), THU), 0)
        self.assertEqual(Recurrence.live_streak(item(None), THU), 0)
        # A streak with no date at all: nothing says it broke, keep it.
        self.assertEqual(Recurrence.live_streak(item(2), THU), 2)

    def test_today_defaults_to_the_clock(self):
        self.assertEqual(Recurrence.live_streak(item(5, date.today().isoformat())), 5)


if __name__ == "__main__":
    unittest.main()
