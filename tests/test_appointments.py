"""
Appointments are locked in place (issues 17 and 47; the pilot 2026-11-19, D7:
"appointments should be locked in place obviously"; 2026-12-07: "go for the
suggested solution": Home's capture box gets an Appointment kind with a date,
a time and a length).

Before, Kairos fixed blocks in place only from the day template: an appointment
was ignored, and a library item marked fixed (`reschedule: never`) was never
planned at all (#47). Now, for the day being planned:

- an **appointment** (`user/appointments`, written by Home's capture box and the
  Clock widget as `date`, `time`, `duration` minutes) whose `date` is that day
  is a fixed block at its `time` (`start_time` also read), for its `duration`
  (or until `end_time`; without either, the default item length);
- a **fixed library item** (`reschedule: never`, with a time) is a fixed block
  on the days it is on: its `date` or `due_date` is that day, or its
  `frequency` is daily / names the weekday, or it is weekly or monthly and its
  `day:` is that day (a fixed slot does not follow you to the next day the way a
  missed chore does);
- nothing else moves: an appointment that overlaps another fixed block keeps its
  time and Home says so; one without a time is not placed and Home says so;
  cancelled or done ones are left out; one that is also on the day template is
  not added twice.

Fixture clock: Thursday 16 April 2026.
"""
import os
import sys
import unittest

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from test_open_tasks import plan  # noqa: E402
from test_wished_time import fixed, habit  # noqa: E402
from utilities.dashboard import home_api  # noqa: E402

DAY = {"name": "My Day", "type": "day", "children": [
    {**fixed("Core Sleep", "23:30", "07:30"), "category": "sleep"}, fixed("Work", "09:00", "17:00")]}


def appointment(name, date="2026-04-16", time="18:00", **extra):
    return {"name": name, "type": "appointment", "date": date, "time": time, **extra}


def blocks(schedule):
    """(start, end, name, kind) of every block and child on the plan."""
    out = []

    def walk(nodes, kind=None):
        for node in nodes or []:
            out.append((node.get("start_time"), node.get("end_time"), node.get("name"), node.get("kind") or kind))
            walk(node.get("children"), node.get("kind") or kind)

    walk(schedule.get("conceptual_schedule", {}).get("conceptual_blocks"))
    return out


def at(schedule, name):
    return [(start, end) for start, end, n, _ in blocks(schedule) if n == name]


def library_anchors(schedule):
    return {row["name"]: row for row in (schedule.get("anchor_skeleton") or {}).get("library_anchors") or []}


def mins(hm):
    h, m = str(hm).split(":")
    return int(h) * 60 + int(m)


class Appointments(unittest.TestCase):
    def test_an_appointment_today_is_a_fixed_block(self):
        s = plan({"appointments/dentist.yml": appointment("Dentist", time="18:00", duration=60),
                  "habits/walk.yml": habit("Walk", 30)}, template=DAY)
        self.assertEqual(at(s, "Dentist"), [("18:00", "19:00")])
        self.assertEqual(library_anchors(s)["Dentist"]["why"], "appointment")
        for start, end, name, _ in blocks(s):
            if name == "Walk":
                self.assertTrue(mins(end) <= 18 * 60 or mins(start) >= 19 * 60, (start, end))

    def test_the_planned_work_goes_around_it(self):
        # 17:00-23:30 is free except the appointment: a 5-hour task cannot fit any more.
        s = plan({"appointments/dentist.yml": appointment("Dentist", time="19:00", duration=60),
                  "tasks/big.yml": {"name": "Big job", "type": "task", "status": "pending", "duration": 300,
                                    "due_date": "2026-04-16"}}, template=DAY)
        self.assertEqual(at(s, "Big job"), [])
        self.assertEqual(s["not_placed"]["items"][0]["reason"], "too_long")

    def test_end_time_and_the_default_length(self):
        s = plan({"appointments/a.yml": appointment("Haircut", time="18:00", end_time="18:45"),
                  "appointments/b.yml": appointment("Call landlord", time="20:00")}, template=DAY)
        self.assertEqual(at(s, "Haircut"), [("18:00", "18:45")])
        self.assertEqual(at(s, "Call landlord"), [("20:00", "20:30")])

    def test_another_day_is_not_today(self):
        s = plan({"appointments/a.yml": appointment("Dentist", date="2026-04-17")}, template=DAY)
        self.assertEqual(at(s, "Dentist"), [])

    def test_cancelled_and_done_are_left_out(self):
        s = plan({"appointments/a.yml": appointment("Dentist", status="cancelled"),
                  "appointments/b.yml": appointment("Bank", time="19:00", status="completed")}, template=DAY)
        self.assertEqual((at(s, "Dentist"), at(s, "Bank")), ([], []))

    def test_without_a_time_it_is_said(self):
        s = plan({"appointments/a.yml": appointment("Dentist", time="")}, template=DAY)
        self.assertEqual(at(s, "Dentist"), [])
        self.assertEqual(library_anchors(s)["Dentist"]["why"], "no_time")
        self.assertIn("Dentist is today but has no time, so it is not on the plan. Give it a time.",
                      home_api.plan_notes(s))

    def test_an_overlap_keeps_both_and_is_said(self):
        s = plan({"appointments/a.yml": appointment("Doctor", time="14:00", duration=60)}, template=DAY)
        self.assertEqual(at(s, "Doctor"), [("14:00", "15:00")])
        self.assertEqual(at(s, "Work"), [("09:00", "17:00")])
        self.assertEqual(library_anchors(s)["Doctor"]["overlaps"], ["Work"])
        self.assertIn("Doctor (14:00-15:00) overlaps Work. Both are fixed, so decide which one gives way.",
                      home_api.plan_notes(s))

    def test_already_on_the_day_template_is_not_added_twice(self):
        day = {**DAY, "children": DAY["children"] + [fixed("Dentist", "18:00", "19:00")]}
        s = plan({"appointments/a.yml": appointment("Dentist", time="18:00", duration=60)}, template=day)
        self.assertEqual(at(s, "Dentist"), [("18:00", "19:00")])


class FixedLibraryItems(unittest.TestCase):
    """Issue 47: a library item marked fixed was never planned, even due today."""

    def test_a_fixed_task_due_today(self):
        dentist = {"name": "Dentist", "type": "task", "status": "pending", "due_date": "2026-04-16",
                   "start_time": "18:00", "duration": 45, "reschedule": "never"}
        s = plan({"tasks/dentist.yml": dentist}, template=DAY)
        self.assertEqual(at(s, "Dentist"), [("18:00", "18:45")])
        self.assertEqual(library_anchors(s)["Dentist"]["why"], "fixed_library_item")

    def test_a_fixed_weekly_slot_on_its_day_only(self):
        therapy = {"name": "Therapy", "type": "timeblock", "frequency": "weekly", "day": "thursday",
                   "start_time": "18:00", "end_time": "19:00", "reschedule": "never"}
        thursday = plan({"timeblocks/therapy.yml": therapy}, template=DAY)
        monday = plan({"timeblocks/therapy.yml": {**therapy, "day": "monday"}}, template=DAY)
        self.assertEqual(at(thursday, "Therapy"), [("18:00", "19:00")])
        self.assertEqual(at(monday, "Therapy"), [])

    def test_a_fixed_daily_habit(self):
        meds = {**habit("Take meds", 5), "start_time": "21:00", "reschedule": "never"}
        s = plan({"habits/meds.yml": meds}, template=DAY)
        self.assertEqual(at(s, "Take meds"), [("21:00", "21:05")])

    def test_not_due_today_stays_off(self):
        dentist = {"name": "Dentist", "type": "task", "status": "pending", "due_date": "2026-04-20",
                   "start_time": "18:00", "duration": 45, "reschedule": "never"}
        self.assertEqual(at(plan({"tasks/dentist.yml": dentist}, template=DAY), "Dentist"), [])


class Defaults(unittest.TestCase):
    def test_a_new_appointment_gets_no_made_up_date_or_time(self):
        with open(os.path.join(ROOT_DIR, "user", "settings", "appointment_defaults.yml"), encoding="utf-8") as handle:
            keys = {str(k).lower() for k in (yaml.safe_load(handle) or {})}
        self.assertFalse(keys & {"date", "time"}, keys)


if __name__ == "__main__":
    unittest.main()
