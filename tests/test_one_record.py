"""
One record of Done (roadmap step 3, second part, 2026-12-07; the pilot: "YES
once per day per item. and also YES for the other question ... finish the #30
#44 as you laid them out").

#4  Points once per item per day. Every path (Home's Done = `mark`, `complete`,
    `did` and the Yesterday check-in, Start day's timer, the Habit Tracker
    widget) awards through `utilities/points.award_on_complete`, which now gives
    an item's completion points once for the day it was done for.
#28 Commitments count days, unless the commitment says "times". The tracker
    (`modules/commitment/main.py`: the Commitments widget, `commitments check`,
    triggers) counted every entry and, for a period it does not know, all time;
    the scheduler (`direction.py`) counted days and a week. Now both count days
    and a week, except a per-target count ("post 10 times a week"), which both
    count each time. A per-target count adds at most what each target needs.
#30 Streaks count turns: days for a daily habit, weeks for a weekly one,
    months for a monthly one, the listed days for "monday, thursday". One
    rule (`recurrence.next_streak`) used by every writer.
#44 A milestone completed by hand (the Complete button, `set ... status:completed`)
    fires its `on_complete` triggers and gives its points once, as a milestone
    whose count reaches 100% does.

Also: the Habit Tracker widget's Done (`/api/habits/complete`) used its own
copy of the history code and gave no points and ran no follow-ups; it now
goes through the same functions (`completion_effects.record_done`).
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402

THURSDAY = date(2026, 4, 16)
POINTS = {"earn": {"task": 10, "habit": 5, "routine": 5, "milestone": 15, "goal": 100}}


def _quiet(fn, *args, **kwargs):
    with redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


def _read(user, rel):
    with open(os.path.join(user, rel), encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _ledger(user):
    path = os.path.join(user, "Rewards", "points.yml")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return (yaml.safe_load(handle) or {}).get("ledger") or []


class User:
    def __init__(self, files=None):
        self.files = files or {}

    def __enter__(self):
        self._ctx = temporary_kairos_user_fixture()
        self.user = self._ctx.__enter__()["user_dir"]
        _seed(self.user, {"settings/points_settings.yml": POINTS, **self.files})
        return self

    def __exit__(self, *exc):
        return self._ctx.__exit__(*exc)


# --------------------------------------------------------------------- #4 points

class PointsOncePerItemPerDay(unittest.TestCase):
    def test_the_second_award_on_the_same_day_gives_nothing(self):
        from utilities import points as Points
        with User() as u:
            first = Points.award_on_complete("habit", "Stretch", date_str="2026-04-16")
            second = Points.award_on_complete("habit", "stretch", date_str="2026-04-16")
            ledger = _ledger(u.user)
        self.assertEqual(first, 5)
        self.assertFalse(second)
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]["for"], "2026-04-16")

    def test_another_day_or_another_item_still_earns(self):
        from utilities import points as Points
        with User() as u:
            Points.award_on_complete("habit", "Stretch", date_str="2026-04-16")
            Points.award_on_complete("habit", "Stretch", date_str="2026-04-17")
            Points.award_on_complete("habit", "Read", date_str="2026-04-16")
            Points.award_on_complete("task", "Stretch", date_str="2026-04-16")
            ledger = _ledger(u.user)
        self.assertEqual(len(ledger), 4)

    def test_an_older_ledger_entry_without_for_counts_by_its_date(self):
        from utilities import points as Points
        with User({"Rewards/points.yml": {"balance": 5, "ledger": [
                {"date": "2026-04-16 09:00:00", "delta": 5, "reason": "complete:habit", "source": "Stretch"}]}}) as u:
            again = Points.award_on_complete("habit", "Stretch", date_str="2026-04-16")
            ledger = _ledger(u.user)
        self.assertFalse(again)
        self.assertEqual(len(ledger), 1)

    def test_done_on_home_then_complete_gives_points_once(self):
        # The CLI reference called `mark` plus `complete` on one block "two events".
        from commands import complete as Complete
        from commands import mark as Mark
        from modules.scheduler import schedule_path_for_date
        today = date.today().isoformat()
        with User({"habits/stretch.yml": {"name": "Stretch", "type": "habit", "frequency": "daily", "duration": 5}}) as u:
            _write(schedule_path_for_date(today), {"items": [
                {"name": "Stretch", "type": "habit", "start_time": "09:00", "end_time": "09:05"}]})
            _quiet(Mark.run, ["Stretch:completed"], {"date": today})
            _quiet(Complete.run, ["habit", "Stretch"], {})
            awards = [e for e in _ledger(u.user) if e.get("reason") == "complete:habit"]
        self.assertEqual(len(awards), 1)

    def test_did_for_yesterday_counts_for_yesterday(self):
        from utilities import points as Points
        with User() as u:
            Points.award_on_complete("habit", "Stretch", date_str="2026-04-15")
            today = Points.award_on_complete("habit", "Stretch", date_str="2026-04-16")
            self.assertEqual(today, 5)
            self.assertEqual(len(_ledger(u.user)), 2)


# ---------------------------------------------------------------- #28 commitments

GYM = {"name": "Gym session", "type": "habit", "duration": 60}
SWIM = {"name": "Swim", "type": "habit", "duration": 30}


def _commitment(times=3, period="week", targets=None):
    return {"name": "Workouts", "type": "commitment", "status": "active",
            "rule": {"kind": "frequency", "times": times, "period": period},
            "targets": targets or [{"type": "habit", "name": "Gym session"}]}


def _scheduler_progress(user, commitment, day):
    from modules.scheduler import direction as Direction
    from modules.scheduler import periods as Periods
    from modules.scheduler import recurrence as Recurrence
    library = Recurrence.read_library(user)
    by_identity = {f"{str(i.get('type')).lower()}:{str(i.get('name')).strip().lower()}": i for i in library}
    by_name = {str(i.get("name")).strip().lower(): i for i in library}
    completed = Periods.completed_names_by_date(user, date(2026, 3, 1), day)
    row = Direction.evaluate_commitment(commitment, target_date=day, library_by_identity=by_identity,
                                        library_by_name=by_name, completed_by_date=completed)
    return row["progress"]


class CommitmentsCountDays(unittest.TestCase):
    def test_two_entries_on_one_day_count_once(self):
        from modules.commitment import main as Commitment
        files = {"habits/gym_session.yml": {**GYM, "completion_dates": ["2026-04-14", "2026-04-14", "2026-04-15"]}}
        with User(files) as u:
            status = Commitment.get_commitment_status(_commitment(), today=THURSDAY)
            scheduler = _scheduler_progress(u.user, _commitment(), THURSDAY)
        self.assertEqual(status["progress"], 2)
        self.assertEqual(scheduler, 2)

    def test_a_period_it_does_not_know_is_a_week_for_both(self):
        from modules.commitment import main as Commitment
        files = {"habits/gym_session.yml": {**GYM, "completion_dates": ["2026-03-02", "2026-04-14"]}}
        with User(files) as u:
            status = Commitment.get_commitment_status(_commitment(period="fortnight"), today=THURSDAY)
            scheduler = _scheduler_progress(u.user, _commitment(period="fortnight"), THURSDAY)
        self.assertEqual(status["progress"], 1)
        self.assertEqual(scheduler, 1)

    def test_per_target_counts_add_at_most_what_each_needs(self):
        from modules.commitment import main as Commitment
        targets = [{"type": "habit", "name": "Gym session", "count": 2}, {"type": "habit", "name": "Swim", "count": 2}]
        files = {"habits/gym_session.yml": {**GYM, "completion_dates": ["2026-04-13", "2026-04-14", "2026-04-15"]},
                 "habits/swim.yml": SWIM}
        with User(files) as u:
            status = Commitment.get_commitment_status(_commitment(targets=targets), today=THURSDAY)
            scheduler = _scheduler_progress(u.user, _commitment(targets=targets), THURSDAY)
        self.assertEqual((status["progress"], status["required_total"], status["met"]), (2, 4, False))
        self.assertEqual(scheduler, 2)
        gym = [row for row in status["target_progress"] if row["name"] == "Gym session"][0]
        self.assertEqual(gym["progress"], 3)   # the row itself still shows all three days

    def test_a_per_target_count_counts_each_time_in_both(self):
        from modules.commitment import main as Commitment
        posts = ["2026-04-14"] * 6 + ["2026-04-15"] * 3
        targets = [{"type": "habit", "name": "Post on socials", "count": 10}]
        files = {"habits/post.yml": {"name": "Post on socials", "type": "habit", "completion_dates": posts}}
        with User(files) as u:
            status = Commitment.get_commitment_status(_commitment(targets=targets), today=THURSDAY)
            scheduler = _scheduler_progress(u.user, _commitment(targets=targets), THURSDAY)
        self.assertEqual((status["progress"], status["remaining"]), (9, 1))
        self.assertEqual(scheduler, 9)


# ------------------------------------------------------------------- #30 streaks

class StreaksCountTurns(unittest.TestCase):
    def streak(self, frequency, days, start=0):
        from modules.scheduler import recurrence as Recurrence
        streak, last = start, None
        for day in days:
            streak = Recurrence.next_streak(streak, last, day, frequency)
            last = day
        return streak

    def test_daily_as_before(self):
        self.assertEqual(self.streak("daily", ["2026-04-14", "2026-04-15", "2026-04-16"]), 3)
        # One day with nothing is the free day (issue 64, changed 2026-12-08; was 1); two break it.
        self.assertEqual(self.streak("daily", ["2026-04-14", "2026-04-16"]), 2)
        self.assertEqual(self.streak("daily", ["2026-04-13", "2026-04-16"]), 1)
        self.assertEqual(self.streak("daily", ["2026-04-16", "2026-04-16"]), 1)

    def test_weekly_counts_weeks(self):
        # Weeks start on Monday: Sundays 29 March, 5 April, 12 April and Thursday 16 April
        # are four weeks in a row; without 5 April the week of 30 March is missing.
        self.assertEqual(self.streak("weekly", ["2026-03-29", "2026-04-05", "2026-04-12", "2026-04-16"]), 4)
        self.assertEqual(self.streak("weekly", ["2026-03-29", "2026-04-12", "2026-04-16"]), 2)
        # Monday 30 March, Sunday 12 April, Thursday 16 April: three weeks in a row.
        self.assertEqual(self.streak("weekly", ["2026-03-30", "2026-04-12", "2026-04-16"]), 3)
        self.assertEqual(self.streak("weekly", ["2026-04-01", "2026-04-12", "2026-04-16"]), 3)
        self.assertEqual(self.streak("weekly", ["2026-03-30", "2026-04-16"]), 1)   # a week missed
        self.assertEqual(self.streak("weekly", ["2026-04-13", "2026-04-16"]), 1)   # twice in one week

    def test_monthly_counts_months(self):
        self.assertEqual(self.streak("monthly", ["2026-02-27", "2026-03-02", "2026-04-30"]), 3)
        self.assertEqual(self.streak("monthly", ["2026-01-05", "2026-03-02"]), 1)

    def test_listed_days_count_their_turns(self):
        # Monday and Thursday: Mon 13, Thu 16, Mon 20 April in a row; late on Fri 17 still counts for Thursday.
        self.assertEqual(self.streak("monday, thursday", ["2026-04-13", "2026-04-16", "2026-04-20"]), 3)
        self.assertEqual(self.streak("monday, thursday", ["2026-04-13", "2026-04-17", "2026-04-20"]), 3)
        # Thursday 16 missed is the free day (issue 64, changed 2026-12-08; was 1); Thu 16 and Mon 20 break it.
        self.assertEqual(self.streak("monday, thursday", ["2026-04-13", "2026-04-20"]), 2)
        self.assertEqual(self.streak("monday, thursday", ["2026-04-13", "2026-04-23"]), 1)

    def test_no_or_unknown_frequency_counts_days(self):
        self.assertEqual(self.streak(None, ["2026-04-15", "2026-04-16"]), 2)
        # Counted as days, with the free day (issue 64, changed 2026-12-08; was 1).
        self.assertEqual(self.streak("3 times a week", ["2026-04-13", "2026-04-15"]), 2)
        self.assertEqual(self.streak("3 times a week", ["2026-04-13", "2026-04-16"]), 1)

    def test_done_on_home_keeps_a_weekly_streak(self):
        from utilities import routine_steps as RoutineSteps
        files = {"habits/review.yml": {"name": "Weekly review", "type": "habit", "frequency": "weekly",
                                       "completion_dates": ["2026-04-05"], "last_completed": "2026-04-05",
                                       "current_streak": 4, "longest_streak": 4}}
        with User(files) as u:
            RoutineSteps.record_history("habit", "Weekly review", "2026-04-09")
            data = _read(u.user, "habits/review.yml")
        self.assertEqual((data["current_streak"], data["longest_streak"]), (5, 5))

    def test_complete_keeps_a_weekly_streak(self):
        from utilities import tracking as Tracking
        last_week = date.fromordinal(date.today().toordinal() - 7).isoformat()
        files = {"habits/review.yml": {"name": "Weekly review", "type": "habit", "frequency": "weekly",
                                       "completion_dates": [last_week], "last_completed": last_week,
                                       "current_streak": 2, "longest_streak": 2}}
        with User(files) as u:
            _quiet(Tracking.mark_complete, "habit", "Weekly review")
            data = _read(u.user, "habits/review.yml")
        self.assertEqual(data["current_streak"], 3)


# --------------------------------------------------------- #44 milestones by hand

MILESTONE = {"name": "Pass A1", "type": "milestone", "goal": "Learn German", "status": "pending",
             "on_complete": [{"type": "achievement", "name": "A1 done"}]}


class MilestoneCompletedByHand(unittest.TestCase):
    def test_points_and_triggers_once(self):
        from commands import set as SetCommand
        with User({"milestones/pass_a1.yml": MILESTONE}) as u:
            _quiet(SetCommand.run, ["milestone", "Pass A1", "status:completed"], {})
            _quiet(SetCommand.run, ["milestone", "Pass A1", "status:completed"], {})
            data = _read(u.user, "milestones/pass_a1.yml")
            awards = [e for e in _ledger(u.user) if e.get("reason") == "complete:milestone"]
            achievements = os.listdir(os.path.join(u.user, "achievements")) if os.path.isdir(
                os.path.join(u.user, "achievements")) else []
        self.assertEqual(len(awards), 1)
        self.assertEqual(awards[0]["delta"], 15)
        self.assertTrue(data.get("points_awarded"))
        self.assertEqual(len(achievements), 1)

    def test_reaching_100_by_count_afterwards_gives_nothing_more(self):
        from commands import set as SetCommand
        from modules.milestone import main as Milestones
        counted = {**MILESTONE, "criteria": {"count": {"of": {"type": "habit", "name": "Stretch"}, "times": 1}}}
        with User({"milestones/pass_a1.yml": counted,
                   "habits/stretch.yml": {"name": "Stretch", "type": "habit", "completion_dates": ["2026-04-16"]}}) as u:
            _quiet(SetCommand.run, ["milestone", "Pass A1", "status:completed"], {})
            _quiet(Milestones.evaluate_and_update_milestones)
            awards = [e for e in _ledger(u.user) if e.get("reason") == "complete:milestone"]
        self.assertEqual(len(awards), 1)


# ------------------------------------------------------- the Habit Tracker widget

class HabitTrackerDone(unittest.TestCase):
    def test_writes_history_streak_and_points_like_home(self):
        from utilities import completion_effects as Effects
        files = {"habits/review.yml": {"name": "Weekly review", "type": "habit", "frequency": "weekly",
                                       "completion_dates": ["2026-04-05"], "last_completed": "2026-04-05",
                                       "current_streak": 1, "longest_streak": 1}}
        with User(files) as u:
            _quiet(Effects.record_done, "habit", "Weekly review", "2026-04-09")
            _quiet(Effects.record_done, "habit", "Weekly review", "2026-04-09")
            data = _read(u.user, "habits/review.yml")
            awards = [e for e in _ledger(u.user) if e.get("reason") == "complete:habit"]
        self.assertEqual(data["completion_dates"], ["2026-04-05", "2026-04-09"])
        self.assertEqual(data["current_streak"], 2)
        self.assertEqual(len(awards), 1)


if __name__ == "__main__":
    unittest.main()
