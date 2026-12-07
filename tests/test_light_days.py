"""
How a light day is laid out (decision D3, the pilot 2026-12-07: "Balanced").

Before: Kairos packed work from "now" and left all free time at the end of
each free stretch (three habits done by 10:40, an empty day after). Now
`light_day_layout` in scheduling_settings.yml chooses:
- packed:   as before (the default when the setting is missing, so older
            setups and the test fixture keep their layout);
- balanced: the first item starts now; the spare time is shared out between
            items, at most `light_day_max_gap_minutes` (30) between two items,
            breathing room included; the rest stays free at the end. The
            shipped scheduling_settings.yml sets this (the pilot's choice);
- spread:   the spare time is shared evenly between the items and the end of
            the stretch, no cap.
It only moves work inside its free stretch (the same pass as breathing room):
never earlier than now, never past the next fixed block, never what is planned.

Design: `docs/scheduling/gaps_and_breathing_room.md`, "Light days (decided)".
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from modules.scheduler.kairos_v2 import KairosV2Scheduler  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402


def fixed(name, start, end):
    return {"name": name, "type": "timeblock", "start_time": start, "end_time": end, "reschedule": "never"}


DAY = {"name": "My Day", "type": "day", "children": [
    {**fixed("Core Sleep", "00:00", "08:30"), "category": "sleep"}, fixed("Dinner", "19:00", "19:30")]}
TIGHT = {"name": "My Day", "type": "day", "children": [
    {**fixed("Core Sleep", "00:00", "08:30"), "category": "sleep"}, fixed("Meeting", "11:00", "19:30")]}


def habits(*specs):
    return {f"habits/{name.lower()}.yml": {"name": name, "type": "habit", "duration": minutes, "frequency": "daily"}
            for name, minutes in specs}


THREE = habits(("Alpha", 20), ("Bravo", 20), ("Charlie", 20))


def plan(settings=None, files=THREE, template=DAY, at=(10, 0), buffers=None):
    now = datetime(2026, 4, 16, *at)
    with temporary_kairos_user_fixture() as fixture:
        user = fixture["user_dir"]
        for folder in ("days", "tasks", "habits"):
            for name in os.listdir(os.path.join(user, folder)):
                os.remove(os.path.join(user, folder, name))
        _write(os.path.join(user, "days", "my_day.yml"), template)
        seed = dict(files)
        if settings is not None:
            seed["settings/scheduling_settings.yml"] = settings
        if buffers is not None:
            seed["settings/buffer_settings.yml"] = buffers
        _seed(user, seed)
        with redirect_stdout(io.StringIO()):
            result = KairosV2Scheduler({"now": now, "start_from_now": True}).generate_schedule(now.date())
    return result.get("schedule", {})


def starts(schedule, names=("Alpha", "Bravo", "Charlie")):
    found = {}

    def walk(blocks):
        for block in blocks or []:
            if block.get("name") in names and not block.get("children"):
                found[block["name"]] = block.get("start_time")
            walk(block.get("children"))

    walk(schedule.get("conceptual_schedule", {}).get("conceptual_blocks"))
    return [found.get(name) for name in sorted(found, key=lambda n: found[n])]


class Layouts(unittest.TestCase):
    def test_no_setting_is_packed_as_before(self):
        self.assertEqual(starts(plan()), ["10:00", "10:20", "10:40"])

    def test_packed(self):
        self.assertEqual(starts(plan({"light_day_layout": "packed"})), ["10:00", "10:20", "10:40"])

    def test_balanced_starts_now_and_leaves_at_most_30_minutes_between(self):
        self.assertEqual(starts(plan({"light_day_layout": "balanced"})), ["10:00", "10:50", "11:40"])

    def test_balanced_with_another_cap(self):
        s = plan({"light_day_layout": "balanced", "light_day_max_gap_minutes": 10})
        self.assertEqual(starts(s), ["10:00", "10:30", "11:00"])

    def test_spread_shares_the_whole_stretch(self):
        # 10:00-19:00 is 540 minutes, 60 of work: 480 spare, 160 after each item.
        self.assertEqual(starts(plan({"light_day_layout": "spread"})), ["10:00", "13:00", "16:00"])

    def test_balanced_counts_breathing_room_in_the_30_minutes(self):
        buffers = {"global_dynamic_buffer": {"buffer_duration_minutes": 5, "buffer_interval_minutes": 5}}
        self.assertEqual(starts(plan({"light_day_layout": "balanced"}, buffers=buffers)), ["10:00", "10:50", "11:40"])


class AFullDay(unittest.TestCase):
    def test_balanced_shares_only_what_there_is(self):
        # 10:00-11:00 free, 45 minutes of work: 15 spare, 7 between each pair.
        files = habits(("Alpha", 15), ("Bravo", 15), ("Charlie", 15))
        s = plan({"light_day_layout": "balanced"}, files=files, template=TIGHT)
        self.assertEqual(starts(s), ["10:00", "10:22", "10:44"])

    def test_nothing_is_dropped_or_pushed_past_a_fixed_block(self):
        files = habits(("Alpha", 20), ("Bravo", 20), ("Charlie", 20))
        s = plan({"light_day_layout": "spread"}, files=files, template=TIGHT)
        got = starts(s)
        self.assertEqual(len(got), 3)
        last = got[-1]
        self.assertLessEqual(int(last[:2]) * 60 + int(last[3:]) + 20, 11 * 60)


class TheRecord(unittest.TestCase):
    def test_the_plan_says_which_layout(self):
        s = plan({"light_day_layout": "balanced"})
        self.assertEqual((s.get("breathing_room") or {}).get("layout"), "balanced")

    def test_an_unknown_value_is_packed(self):
        self.assertEqual(starts(plan({"light_day_layout": "zigzag"})), ["10:00", "10:20", "10:40"])


class TheShippedSetting(unittest.TestCase):
    def test_the_shipped_settings_choose_balanced(self):
        with open(os.path.join(ROOT_DIR, "user", "settings", "scheduling_settings.yml"), encoding="utf-8") as handle:
            settings = yaml.safe_load(handle) or {}
        self.assertEqual(settings.get("light_day_layout"), "balanced")


if __name__ == "__main__":
    unittest.main()
