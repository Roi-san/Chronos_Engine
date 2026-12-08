"""
"Spread out" on a commitment (issue 74, decided by the pilot 2026-12-08).

The pilot, on "3 times a week": "try to spread it out i guess ... cause for gym
its better to do so. but for some other things it might not. soo i guess the
user must have some option". Before, a commitment pushed its habit every day
until met, so Gym could land Monday, Tuesday, Wednesday.

The rule (direction.evaluate_commitment): with `spread_out: true`, the day after
one was done (its lighter version counts) the commitment rests: state
"resting", level 0, so it does not bring its habit into the plan. Only while
resting still leaves enough days (slack 1 or more); when the period gets tight
it pushes as before. Without the setting nothing changes.

Week: Monday 14 to Sunday 20 December 2026.
"""
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from test_kairos_v2_direction import _commitment, _gym, _seed  # noqa: E402
from modules.scheduler import direction as Direction  # noqa: E402

MON = date(2026, 12, 14)


def d(offset):
    return MON + timedelta(days=offset)


def iso(*offsets):
    return [d(o).isoformat() for o in offsets]


def spread(times=3, period="week", on=True):
    c = _commitment(times=times, period=period)
    if on is not None:
        c["spread_out"] = on
    return c


class SpreadOut(unittest.TestCase):

    def load(self, files, day):
        with tempfile.TemporaryDirectory() as user_dir:
            _seed(user_dir, files)
            out = Direction.load_direction(user_dir, day)
        status = next(c for c in out["commitments"] if c["name"] == "Three workouts a week")
        signal = out["by_identity"].get("habit:gym session", {}).get("commitment")
        return status, signal

    def test_rests_the_day_after_one(self):
        status, signal = self.load({"habits/gym.yml": _gym(completion_dates=iso(0)),
                                    "commitments/c.yml": spread()}, d(1))
        self.assertEqual((status["state"], status["level"], status["need_today"]), ("resting", 0.0, 0))
        self.assertIn("resting today (spread out)", status["reason"])
        self.assertIsNone(signal)   # nothing brings Gym into Tuesday's plan

    def test_back_the_day_after(self):
        status, signal = self.load({"habits/gym.yml": _gym(completion_dates=iso(0)),
                                    "commitments/c.yml": spread()}, d(2))
        self.assertEqual((status["state"], status["level"]), ("on_track", 0.2))
        self.assertIsNotNone(signal)

    def test_without_it_nothing_changes(self):
        for on in (None, False):
            status, signal = self.load({"habits/gym.yml": _gym(completion_dates=iso(0)),
                                        "commitments/c.yml": spread(on=on)}, d(1))
            self.assertEqual((status["state"], status["level"]), ("on_track", 0.2))
            self.assertFalse(status["spread_out"])
            self.assertIsNotNone(signal)

    def test_rests_while_one_spare_day_is_left(self):
        # Done Thursday and Friday: 1 to go on Saturday, Saturday and Sunday left.
        status, _ = self.load({"habits/gym.yml": _gym(completion_dates=iso(3, 4)),
                               "commitments/c.yml": spread()}, d(5))
        self.assertEqual(status["state"], "resting")

    def test_a_tight_week_does_not_rest(self):
        # Done Friday only: 2 to go on Saturday with 2 days left.
        status, signal = self.load({"habits/gym.yml": _gym(completion_dates=iso(4)),
                                    "commitments/c.yml": spread()}, d(5))
        self.assertEqual((status["state"], status["level"]), ("last_chance", 1.0))
        self.assertIsNotNone(signal)

    def test_met_stays_met(self):
        status, _ = self.load({"habits/gym.yml": _gym(completion_dates=iso(0, 2, 4)),
                               "commitments/c.yml": spread()}, d(5))
        self.assertEqual(status["state"], "met")

    def test_done_today_is_not_resting(self):
        status, _ = self.load({"habits/gym.yml": _gym(completion_dates=iso(0, 1)),
                               "commitments/c.yml": spread()}, d(1))
        self.assertNotEqual(status["state"], "resting")

    def test_a_lighter_version_yesterday_counts(self):
        files = {"habits/gym.yml": _gym(),
                 "habits/short_gym.yml": {"name": "Short gym", "type": "habit", "duration": "15m",
                                          "mini_of": "Gym session", "completion_dates": iso(0)},
                 "commitments/c.yml": spread()}
        status, _ = self.load(files, d(1))
        self.assertEqual(status["state"], "resting")

    def test_a_daily_commitment_never_rests(self):
        status, _ = self.load({"habits/gym.yml": _gym(completion_dates=iso(0)),
                               "commitments/c.yml": spread(times=1, period="day")}, d(1))
        self.assertNotEqual(status["state"], "resting")

    def test_yes_as_text_works(self):
        status, _ = self.load({"habits/gym.yml": _gym(completion_dates=iso(0)),
                               "commitments/c.yml": spread(on="yes")}, d(1))
        self.assertEqual(status["state"], "resting")


if __name__ == "__main__":
    unittest.main()
