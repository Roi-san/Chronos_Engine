"""
Honest failures (issue 23, 2026-12-07; the first step on the path to 8/10).

The dashboard answered `ok: true` for every console command that did not
crash the server, and the console itself caught every crash, so a failure was
never reported: Home said "Done: <name>" after `mark` printed "schedule file
not found". Now a command records its failure (`modules/command_result.fail`)
and, as a safety net, a command whose last printed line is an error line
("❌ ..." or "Error ...") failed too. The dashboard answers `ok: false` with the
reason; a one-shot console command exits 1.

Design: `docs/scheduling/honest_failures.md`.
"""
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from datetime import date

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from modules import command_result as CommandResult  # noqa: E402
from test_kairos_v2_direction import _seed, _write  # noqa: E402

STRETCH = {"habits/stretch.yml": {"name": "Stretch", "type": "habit", "frequency": "daily", "duration": 5}}


def _run(command, args, properties=None):
    from utilities.dashboard import server
    return server._run_console_command_in_process(command, args, properties or {})


class TheRecord(unittest.TestCase):
    def setUp(self):
        CommandResult.begin()

    def test_fail_prints_the_reason_and_records_it(self):
        out = io.StringIO()
        with redirect_stdout(out):
            CommandResult.fail("no plan for that day.")
        self.assertEqual(out.getvalue().strip(), "❌ no plan for that day.")
        self.assertEqual(CommandResult.outcome("anything"), (False, "no plan for that day."))
        self.assertEqual(CommandResult.exit_code(), 1)

    def test_a_reason_that_already_has_the_mark_is_not_marked_twice(self):
        out = io.StringIO()
        with redirect_stdout(out):
            CommandResult.fail("❌ Invalid quality.")
        self.assertEqual(out.getvalue().strip(), "❌ Invalid quality.")

    def test_begin_starts_a_fresh_record(self):
        with redirect_stdout(io.StringIO()):
            CommandResult.fail("x")
        CommandResult.begin()
        self.assertEqual(CommandResult.outcome("✅ Marked."), (True, ""))
        self.assertEqual(CommandResult.exit_code(), 0)

    def test_the_last_line_decides_for_commands_that_only_print(self):
        self.assertEqual(CommandResult.outcome("Copying...\n❌ Task 'Nope' does not exist.\n"),
                         (False, "Task 'Nope' does not exist."))
        self.assertEqual(CommandResult.outcome("Error: Could not find task 'Nope'"),
                         (False, "Error: Could not find task 'Nope'"))
        # A ❌ note followed by success is a success (mark looking for a note).
        self.assertEqual(CommandResult.outcome("❌ Item 'X' not found in the schedule. Attempting...\n✅ Marked."),
                         (True, ""))
        self.assertEqual(CommandResult.outcome(""), (True, ""))
        self.assertEqual(CommandResult.outcome("Warning: could not count the steps\n✅ Marked."), (True, ""))

    def test_the_record_belongs_to_one_thread(self):
        def other():
            CommandResult.begin()
            with redirect_stdout(io.StringIO()):
                CommandResult.fail("elsewhere")
        thread = threading.Thread(target=other)
        thread.start()
        thread.join()
        self.assertFalse(CommandResult.failed())


class TheDashboardSaysWhatHappened(unittest.TestCase):
    """`_run_console_command_in_process` is what `/api/cli` and every widget call."""

    def test_done_without_a_plan_for_the_day_is_a_failure(self):
        # The case seen on Home after midnight (2026-12-07).
        with temporary_kairos_user_fixture() as fixture:
            _seed(fixture["user_dir"], STRETCH)
            ok, out, err = _run("mark", ["Stretch:completed"], {"date": "2030-01-01"})
        self.assertFalse(ok)
        self.assertIn("no plan for 2030-01-01", err)

    def test_done_on_the_plan_still_succeeds(self):
        from modules.scheduler import schedule_path_for_date
        today = date.today().isoformat()
        with temporary_kairos_user_fixture() as fixture:
            _seed(fixture["user_dir"], STRETCH)
            _write(schedule_path_for_date(today), {"items": [
                {"name": "Stretch", "type": "habit", "start_time": "09:00", "end_time": "09:05"}]})
            ok, out, err = _run("mark", ["Stretch:completed"], {"date": today})
        self.assertTrue(ok, out)
        self.assertEqual(err, "")

    def test_done_for_a_name_that_is_nowhere_is_a_failure(self):
        from modules.scheduler import schedule_path_for_date
        today = date.today().isoformat()
        with temporary_kairos_user_fixture() as fixture:
            _write(schedule_path_for_date(today), {"items": [
                {"name": "Stretch", "type": "habit", "start_time": "09:00", "end_time": "09:05"}]})
            ok, out, err = _run("mark", ["Nothing Like This:completed"], {"date": today})
        self.assertFalse(ok)
        self.assertIn("Cannot mark", err)

    def test_did_without_times_for_a_block_not_on_the_plan_is_a_failure(self):
        with temporary_kairos_user_fixture():
            ok, out, err = _run("did", ["Ghost Block"], {"date": "2030-01-01"})
        self.assertFalse(ok)
        self.assertIn("start_time", err)

    def test_did_with_a_bad_date_is_a_failure(self):
        with temporary_kairos_user_fixture():
            ok, out, err = _run("did", ["Stretch"], {"date": "yesterday-ish"})
        self.assertFalse(ok)

    def test_complete_for_an_item_that_does_not_exist_fails_and_gives_no_points(self):
        with temporary_kairos_user_fixture() as fixture:
            user = fixture["user_dir"]
            _seed(user, {"settings/points_settings.yml": {"earn": {"task": 10}}})
            ok, out, err = _run("complete", ["task", "No Such Task"], {})
            ledger = os.path.join(user, "Rewards", "points.yml")
            awarded = os.path.exists(ledger) and "No Such Task" in open(ledger, encoding="utf-8").read()
        self.assertFalse(ok, out)
        self.assertIn("does not exist", err)
        self.assertFalse(awarded)

    def test_complete_for_an_item_that_exists_still_succeeds(self):
        with temporary_kairos_user_fixture() as fixture:
            _seed(fixture["user_dir"], STRETCH)
            ok, out, err = _run("complete", ["habit", "Stretch"], {})
        self.assertTrue(ok, out)

    def test_an_unknown_command_is_a_failure(self):
        ok, out, err = _run("no_such_command_xyz", [], {})
        self.assertFalse(ok)
        self.assertIn("Unknown command", err)

    def test_copying_an_item_that_does_not_exist_is_a_failure(self):
        # Caught by the safety net: `copy` only prints.
        with temporary_kairos_user_fixture():
            ok, out, err = _run("copy", ["task", "No Such Task", "Copy Of It"], {})
        self.assertFalse(ok)
        self.assertIn("does not exist", err)

    def test_a_command_that_crashes_is_a_failure(self):
        from modules import console as Console
        folder = tempfile.mkdtemp()
        try:
            with open(os.path.join(folder, "boom_xyz.py"), "w", encoding="utf-8") as handle:
                handle.write("def run(args, properties):\n    raise RuntimeError('kaboom')\n")
            original_dir, original_stem = Console.COMMANDS_DIR, Console._get_command_file_stem
            Console.COMMANDS_DIR = folder
            Console._get_command_file_stem = lambda name: "boom_xyz" if name == "boom_xyz" else original_stem(name)
            try:
                ok, out, err = _run("boom_xyz", [], {})
            finally:
                Console.COMMANDS_DIR, Console._get_command_file_stem = original_dir, original_stem
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        self.assertFalse(ok)
        self.assertIn("kaboom", err)

    def test_a_failure_does_not_leak_into_the_next_command(self):
        with temporary_kairos_user_fixture():
            _run("no_such_command_xyz", [], {})
            ok, out, err = _run("help", [], {})
        self.assertTrue(ok, out[-300:])


class PlanningTheDay(unittest.TestCase):
    def test_a_plan_that_is_made_is_a_success(self):
        with temporary_kairos_user_fixture():
            ok, out, err = _run("today", ["reschedule"], {"sleep_policy": "stay_awake"})
        self.assertTrue(ok, out[-500:])


if __name__ == "__main__":
    unittest.main()
