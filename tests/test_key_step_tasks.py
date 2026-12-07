"""
Goal Planning's key steps become tasks (decision D10, the pilot 2026-12-07:
"yes, the default suggestion"; proposal E in
`docs/scheduling/planning_and_tracking_model.md`).

A milestone's key steps ("one per line" in Goal Planning) used to be text only:
nothing planned them and nothing could tick them off. Now each step whose "Make
it a task" box is ticked (all are, by default) becomes a task linked to the
milestone and its goal (`goal`, `milestone`), with no made-up date; the goal's
push brings it into the plan (issue 13 made sure even an unlinked task is
planned). The milestone measures itself from them: its `criteria` becomes a
checklist of those tasks, so finishing them moves the milestone (and, through
its weight, the goal). The text measure Goal Planning used to write into
`criteria` (which nothing could count) moves to `metric`, kept as a note.

Rules for names: a task that already exists with that name is linked, not
duplicated, when it has no goal or this goal; when it belongs to another goal
the new task is called "<step> (<milestone>)". A milestone that already counts
something (`criteria.count`) keeps counting it; its step tasks are added to its
`links`. Unticking a step later takes it out of the checklist and leaves the
task alone.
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

GOAL = {"name": "Speak German", "type": "goal", "status": "active", "priority": "high"}
MILESTONE = {"name": "A1 level", "type": "milestone", "goal": "Speak German", "status": "pending",
             "criteria": "Pass the A1 test", "weight": 1, "progress": {"percent": 0}}
STEPS = ["Pick a course", "Book the A1 test", "Learn 500 words"]


class Fixture:
    def __init__(self, files=None):
        self.files = {"goals/speak_german.yml": GOAL, "milestones/a1_level.yml": MILESTONE, **(files or {})}

    def __enter__(self):
        self._ctx = temporary_kairos_user_fixture()
        self.user = self._ctx.__enter__()["user_dir"]
        for folder in ("tasks", "habits"):
            path = os.path.join(self.user, folder)
            for name in (os.listdir(path) if os.path.isdir(path) else []):
                os.remove(os.path.join(path, name))
        _seed(self.user, self.files)
        return self

    def __exit__(self, *exc):
        return self._ctx.__exit__(*exc)

    def sync(self, steps=STEPS, skip=(), milestone="A1 level", goal="Speak German"):
        from modules.milestone import key_steps as KeySteps
        with redirect_stdout(io.StringIO()):
            return KeySteps.sync_key_step_tasks(milestone, goal, list(steps), skip=list(skip))

    def read(self, folder, filename):
        path = os.path.join(self.user, folder, filename)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as handle:
            return yaml.safe_load(handle)

    def tasks(self):
        folder = os.path.join(self.user, "tasks")
        out = {}
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                data = yaml.safe_load(handle)
            out[data["name"]] = data
        return out


def checklist(milestone):
    return [row["name"] for row in ((milestone.get("criteria") or {}).get("checklist") or {}).get("items") or []]


class StepsBecomeTasks(unittest.TestCase):
    def test_each_step_is_a_task_linked_to_the_milestone_and_goal(self):
        with Fixture() as f:
            result = f.sync()
            tasks = f.tasks()
        self.assertEqual(sorted(tasks), sorted(STEPS))
        for name in STEPS:
            self.assertEqual((tasks[name]["goal"], tasks[name]["milestone"]), ("Speak German", "A1 level"))
            self.assertEqual(tasks[name]["status"], "pending")
            self.assertNotIn("due_date", tasks[name])
        self.assertEqual(result["created"], STEPS)

    def test_the_milestone_measures_itself_from_them(self):
        with Fixture() as f:
            f.sync()
            ms = f.read("milestones", "a1_level.yml")
        self.assertEqual(checklist(ms), STEPS)
        self.assertEqual(ms["criteria"]["checklist"]["require"], "all")
        self.assertEqual(ms["metric"], "Pass the A1 test")   # the old text measure, kept as a note

    def test_unticked_steps_stay_text(self):
        with Fixture() as f:
            f.sync(skip=["Learn 500 words"])
            tasks = f.tasks()
            ms = f.read("milestones", "a1_level.yml")
        self.assertEqual(sorted(tasks), ["Book the A1 test", "Pick a course"])
        self.assertEqual(checklist(ms), ["Pick a course", "Book the A1 test"])

    def test_saving_again_makes_no_duplicates(self):
        with Fixture() as f:
            f.sync()
            result = f.sync()
            tasks = f.tasks()
        self.assertEqual(len(tasks), 3)
        self.assertEqual(result["created"], [])

    def test_unticking_later_leaves_the_task_alone(self):
        with Fixture() as f:
            f.sync()
            f.sync(skip=["Pick a course"])
            tasks = f.tasks()
            ms = f.read("milestones", "a1_level.yml")
        self.assertIn("Pick a course", tasks)
        self.assertEqual(checklist(ms), ["Book the A1 test", "Learn 500 words"])

    def test_no_ticked_steps_means_completed_by_hand(self):
        with Fixture() as f:
            f.sync(skip=STEPS)
            ms = f.read("milestones", "a1_level.yml")
        self.assertNotIn("criteria", ms)
        self.assertEqual(ms["metric"], "Pass the A1 test")


class ExistingTasks(unittest.TestCase):
    def test_a_task_with_that_name_and_no_goal_is_linked_not_duplicated(self):
        own = {"name": "Pick a course", "type": "task", "status": "pending", "due_date": "2026-05-01"}
        with Fixture({"tasks/pick_a_course.yml": own}) as f:
            result = f.sync()
            tasks = f.tasks()
        self.assertEqual(len(tasks), 3)
        self.assertEqual(tasks["Pick a course"]["goal"], "Speak German")
        self.assertEqual(tasks["Pick a course"]["due_date"], "2026-05-01")   # its own date is kept
        self.assertEqual(result["linked"], ["Pick a course"])

    def test_a_task_of_another_goal_gets_a_name_of_its_own(self):
        other = {"name": "Pick a course", "type": "task", "status": "pending", "goal": "Learn piano"}
        with Fixture({"tasks/pick_a_course.yml": other}) as f:
            f.sync()
            tasks = f.tasks()
            ms = f.read("milestones", "a1_level.yml")
        self.assertEqual(tasks["Pick a course"]["goal"], "Learn piano")
        self.assertEqual(tasks["Pick a course (A1 level)"]["goal"], "Speak German")
        self.assertIn("Pick a course (A1 level)", checklist(ms))

    def test_a_checklist_made_by_hand_keeps_its_items(self):
        own = {**MILESTONE, "criteria": {"checklist": {"items": [{"type": "habit", "name": "Watch a film in German"}],
                                                        "require": "all"}}}
        with Fixture({"milestones/a1_level.yml": own}) as f:
            f.sync()
            ms = f.read("milestones", "a1_level.yml")
            f.sync(skip=STEPS)
            unticked = f.read("milestones", "a1_level.yml")
        self.assertEqual(checklist(ms), ["Watch a film in German", *STEPS])
        self.assertEqual(checklist(unticked), ["Watch a film in German"])

    def test_a_milestone_that_counts_something_keeps_counting_it(self):
        count = {**MILESTONE, "criteria": {"count": {"of": {"type": "habit", "name": "Duolingo"}, "times": 30}}}
        with Fixture({"milestones/a1_level.yml": count}) as f:
            f.sync()
            ms = f.read("milestones", "a1_level.yml")
        self.assertEqual(ms["criteria"]["count"]["times"], 30)
        self.assertEqual([row["name"] for row in ms["links"]], STEPS)


class TheyMoveTheMilestone(unittest.TestCase):
    def test_finishing_the_steps_completes_the_milestone(self):
        from modules.item_manager import read_item_data, write_item_data
        from modules.milestone import main as Milestone
        with Fixture() as f:
            f.sync()
            for name in STEPS[:2]:
                data = read_item_data("task", name)
                write_item_data("task", name, {**data, "status": "completed"})
            with redirect_stdout(io.StringIO()):
                Milestone.evaluate_and_update_milestones()
            half = f.read("milestones", "a1_level.yml")
            data = read_item_data("task", STEPS[2])
            write_item_data("task", STEPS[2], {**data, "status": "completed"})
            with redirect_stdout(io.StringIO()):
                Milestone.evaluate_and_update_milestones()
            done = f.read("milestones", "a1_level.yml")
        self.assertEqual(round(half["progress"]["percent"]), 67)
        self.assertEqual((done["status"], done["progress"]["percent"]), ("completed", 100.0))

    def test_the_goal_brings_the_next_step_into_the_plan(self):
        schedule = plan_with_steps()
        self.assertIn("serves_active_goal", reasons(schedule)["Pick a course"])


NOW = datetime(2026, 4, 16, 8, 0)


def fixed(name, start, end):
    return {"name": name, "type": "timeblock", "start_time": start, "end_time": end, "reschedule": "never"}


# One free stretch of 40 minutes (20:00-20:40): room for one 30-minute step.
TIGHT = {"name": "Tight Day", "type": "day", "children": [
    {**fixed("Core Sleep", "23:30", "07:30"), "category": "sleep"},
    fixed("Busy", "07:30", "20:00"), fixed("Evening", "20:40", "23:30"),
]}
ROOMY = {"name": "Roomy Day", "type": "day", "children": [{**fixed("Core Sleep", "23:30", "07:30"), "category": "sleep"}]}


def plan_with_steps(template=ROOMY, done=(), settings=None, extra=None):
    from modules.item_manager import read_item_data, write_item_data
    with Fixture() as f:
        f.sync()
        for name in done:
            write_item_data("task", name, {**read_item_data("task", name), "status": "completed"})
        for name, fields in (extra or {}).items():
            write_item_data("task", name, {**read_item_data("task", name), **fields})
        if settings is not None:
            _write(os.path.join(f.user, "settings", "scheduling_settings.yml"), settings)
        days = os.path.join(f.user, "days")
        for name in os.listdir(days):
            os.remove(os.path.join(days, name))
        _write(os.path.join(days, "day.yml"), template)
        with redirect_stdout(io.StringIO()):
            result = KairosV2Scheduler({"now": NOW}).generate_schedule(NOW.date())
    return result["schedule"]


def reasons(schedule):
    return {row["name"]: row["reasons"] for row in schedule["candidate_universe"]["candidates"]}


def placed(schedule):
    rows = []
    for block in schedule["conceptual_schedule"]["conceptual_blocks"]:
        for child in block.get("children") or []:
            rows.append((child["start_time"], child["name"]))
    return [name for _, name in sorted(rows)]


FREE_TIME = {"goal_later_steps": "free_time"}


class OneStepAtATime(unittest.TestCase):
    """Decision D12 as first built (the pilot 2026-12-07): "one at a time", but not
    strictly one a day: the next step gets the goal's push, the later ones wait as
    ordinary open tasks, so a day with room can still take them. Since issue 62
    (the pilot, the same evening) this is the setting `goal_later_steps:
    free_time`; the default is below (OnlyTheNextStep)."""

    def test_only_the_next_step_gets_the_push(self):
        schedule = plan_with_steps(settings=FREE_TIME)
        r = reasons(schedule)
        self.assertEqual((r["Book the A1 test"], r["Learn 500 words"]), (["open_task"], ["open_task"]))
        self.assertEqual([row["name"] for row in schedule["direction"]["waiting_steps"]],
                         ["Book the A1 test", "Learn 500 words"])

    def test_when_it_is_done_the_next_one_gets_it(self):
        r = reasons(plan_with_steps(done=["Pick a course"], settings=FREE_TIME))
        self.assertIn("serves_active_goal", r["Book the A1 test"])
        self.assertEqual(r["Learn 500 words"], ["open_task"])
        self.assertNotIn("Pick a course", r)

    def test_a_day_with_room_still_takes_the_rest_in_order(self):
        names = [n for n in placed(plan_with_steps(settings=FREE_TIME)) if n in STEPS]
        self.assertEqual(names[0], "Pick a course")
        self.assertEqual(sorted(names), sorted(STEPS))

    def test_a_full_day_takes_the_next_step_in_the_order_written(self):
        # Before D12 every step had the same push, and the alphabetically first won.
        self.assertEqual([n for n in placed(plan_with_steps(TIGHT, settings=FREE_TIME)) if n in STEPS], ["Pick a course"])


class OnlyTheNextStep(unittest.TestCase):
    """Issue 62 (the pilot 2026-12-07: "ill go with your recommendation but make
    sure you describe that everywhere in case we want to change that"). Found in
    the lived week: on day 1 all three steps were planned, so "Book the A1 test"
    came before "Pick a course" was done. Now only a milestone's next step is
    planned; the later ones wait (listed in `schedule.direction.waiting_steps`
    and in a note on Home) until the step before is done. A later step with a
    reason of its own (a due date, a deadline, a frequency, a commitment) is
    still planned: urgent stays. `goal_later_steps: free_time` in
    scheduling_settings.yml brings back D12 as first built (OneStepAtATime)."""

    def test_a_day_with_room_plans_only_the_next_step(self):
        schedule = plan_with_steps()
        self.assertEqual([n for n in placed(schedule) if n in STEPS], ["Pick a course"])
        r = reasons(schedule)
        self.assertNotIn("Book the A1 test", r)
        self.assertNotIn("Learn 500 words", r)
        self.assertEqual([row["name"] for row in schedule["direction"]["waiting_steps"]],
                         ["Book the A1 test", "Learn 500 words"])

    def test_when_it_is_done_the_next_one_is_planned(self):
        schedule = plan_with_steps(done=["Pick a course"])
        self.assertEqual([n for n in placed(schedule) if n in STEPS], ["Book the A1 test"])
        self.assertIn("serves_active_goal", reasons(schedule)["Book the A1 test"])

    def test_a_later_step_with_its_own_due_date_is_planned(self):
        schedule = plan_with_steps(extra={"Learn 500 words": {"due_date": "2026-04-17"}})
        self.assertEqual(sorted(n for n in placed(schedule) if n in STEPS), ["Learn 500 words", "Pick a course"])
        self.assertIn("has_due_date", reasons(schedule)["Learn 500 words"])

    def test_the_shipped_setting_waits(self):
        import yaml
        with open(os.path.join(ROOT_DIR, "user", "settings", "scheduling_settings.yml"), encoding="utf-8") as handle:
            settings = yaml.safe_load(handle) or {}
        self.assertIn(settings.get("goal_later_steps", "wait"), ("wait",))

    def test_home_says_which_steps_wait(self):
        from utilities.dashboard import home_api
        meta = {"direction": {"waiting_steps": [
            {"name": "Book the A1 test", "milestone": "A1 level"}, {"name": "Learn 500 words", "milestone": "A1 level"}]}}
        self.assertIn("A1 level: Book the A1 test and Learn 500 words wait until the step before them is done.",
                      home_api.plan_notes(meta))

    def test_no_note_when_later_steps_fill_free_time(self):
        from utilities.dashboard import home_api
        meta = {"direction": {"later_steps": "free_time", "waiting_steps": [{"name": "Book the A1 test", "milestone": "A1 level"}]}}
        self.assertEqual([n for n in home_api.plan_notes(meta) if "wait" in n], [])


if __name__ == "__main__":
    unittest.main()
