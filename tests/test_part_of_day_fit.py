"""
A part-of-day item stays in its part, shorter if need be (issue 61, decided by
the pilot 2026-12-07).

Found in the lived week (docs/scheduling/lived_week.md): at 11:20 the morning had
10 minutes left, so the 15-minute "morning" Stretch went to the next free time,
22:47. The pilot: "if i have only 10 minutes to stretch then so be it. then i
wont do 15 but only 10. thats way better than just skipping my morning stretch
... if its in my morning routine than i much rather do that in the morning".

So an item with a part of the day (`when: morning | afternoon | evening | before
bed`) whose part has free time, but no stretch as long as the item, takes the
longest free stretch of its part, shortened to fit, when that stretch is at
least `part_of_day_shortest_minutes` long (scheduling_settings.yml, default 5;
0 = never shorten, the old way). Shorter than that, or no free time in the part
at all: as before (D7, D8), planned in free time elsewhere and Home says why.
A clock time (`when: "21:00"`) is not shortened: it is a time, not a part.

Fixture clock: Thursday 16 April 2026, 08:00. Sleep ends 07:30; morning runs to 12:00.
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

from test_wished_time import SLEEP, fixed, habit, plan, where, wish  # noqa: E402
from utilities.dashboard import home_api  # noqa: E402


def day(busy_until):
    """Busy from waking until `busy_until`, work 12:00-17:00: the morning's only free time is busy_until-12:00."""
    return {"name": "My Day", "type": "day", "children": [
        SLEEP, fixed("Busy", "07:30", busy_until), fixed("Work", "12:00", "17:00")]}


STRETCH = {"habits/s.yml": habit("Stretch", 15, when="morning")}


class ShortenedToStay(unittest.TestCase):
    def test_ten_minutes_left_in_the_morning(self):
        s = plan(STRETCH, template=day("11:50"))
        self.assertEqual(where(s, "Stretch"), ["11:50-12:00"])
        row = wish(s, "Stretch")
        self.assertTrue(row["placed"])
        self.assertEqual((row["shortened_from"], row["minutes"]), (15, 10))

    def test_the_longest_free_stretch_of_the_part(self):
        # Free 08:00-08:05 and 11:52-12:00: the 8 minutes, not the first 5.
        template = {"name": "My Day", "type": "day", "children": [
            SLEEP, fixed("Busy", "07:30", "08:00"), fixed("Busy 2", "08:05", "11:52"), fixed("Work", "12:00", "17:00")]}
        self.assertEqual(where(plan(STRETCH, template=template), "Stretch"), ["11:52-12:00"])

    def test_before_bed_shortened_ends_at_bedtime(self):
        template = {"name": "My Day", "type": "day", "children": [
            SLEEP, fixed("Late work", "21:30", "23:10")]}
        s = plan({"habits/r.yml": habit("Read in bed", 30, when="before bed")}, template=template)
        self.assertEqual(where(s, "Read in bed"), ["23:10-23:30"])
        self.assertEqual(wish(s, "Read in bed")["shortened_from"], 30)

    def test_an_item_that_fits_is_not_shortened(self):
        s = plan(STRETCH, template=day("11:30"))
        self.assertEqual(where(s, "Stretch"), ["11:30-11:45"])
        self.assertNotIn("shortened_from", wish(s, "Stretch"))


class NotShortened(unittest.TestCase):
    def test_less_than_five_minutes_left_goes_elsewhere_as_before(self):
        s = plan(STRETCH, template=day("11:57"))
        row = wish(s, "Stretch")
        self.assertFalse(row["placed"])
        self.assertIn("no free time in the morning", row["why"])
        self.assertEqual(len(where(s, "Stretch")), 1)          # planned anyway (D7)
        self.assertNotEqual(where(s, "Stretch"), ["11:57-12:00"])

    def test_the_setting_can_switch_it_off(self):
        s = plan({**STRETCH, "settings/scheduling_settings.yml": {"part_of_day_shortest_minutes": 0}},
                 template=day("11:50"))
        self.assertFalse(wish(s, "Stretch")["placed"])
        self.assertNotEqual(where(s, "Stretch"), ["11:50-12:00"])

    def test_the_setting_can_ask_for_more(self):
        s = plan({**STRETCH, "settings/scheduling_settings.yml": {"part_of_day_shortest_minutes": 12}},
                 template=day("11:50"))
        self.assertFalse(wish(s, "Stretch")["placed"])

    def test_a_clock_time_is_never_shortened(self):
        s = plan({"habits/s.yml": habit("Stretch", 15, when="11:50")}, template=day("11:50"))
        self.assertFalse(wish(s, "Stretch")["placed"])


class HomeSaysIt(unittest.TestCase):
    def test_the_plan_note(self):
        meta = {"wished_times": [{"name": "Stretch", "wished": "the morning", "placed": True, "at": "11:50",
                                  "why": "there was free time in the morning", "shortened_from": 15, "minutes": 10}]}
        self.assertEqual(home_api.plan_notes(meta), [
            "Stretch is 10 min today, not 15, so it fits in the morning."])


if __name__ == "__main__":
    unittest.main()
