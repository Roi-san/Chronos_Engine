"""
Did a console command do what it was asked? (issue 23, 2026-12-07)

Commands report by printing. Until now nothing else said whether a command
worked: the dashboard ran it, saw no exception (the console catches those
too) and answered `ok: true`, so Home could say "Done: Stretch" after `mark`
printed "schedule file not found", and the Chore Setup wizard said "Created 7
chores" while creating none (issue 22).

The rule, one place for the console, the dashboard and scripts:

1. A command that fails says so with `fail("what went wrong")`. It prints the
   message the way Chronos always printed errors ("❌ ...") and records it for
   the command that is running. Every command the dashboard calls does this
   for each of its failures.
2. Safety net for the other commands, which still only print: if the last
   line a command printed starts with "❌" or "Error", it failed. Only the last
   line, because some commands print a ❌ note and then succeed (`mark` looks
   for a note when the name is not on the plan).

Who reads it:
- the dashboard (`server._run_console_command_in_process` and the subprocess
  fallback): `ok` is false and the reason goes back to the page, which shows
  it instead of "Done";
- the command line: a one-shot `python modules/console.py <command>` exits 1.

The record is per thread: the dashboard runs commands on one worker thread
while other threads serve pages.
"""
from __future__ import annotations

import threading
from typing import List, Optional, Tuple

ERROR_MARK = "❌"
_state = threading.local()


def _failures() -> List[str]:
    found = getattr(_state, "failures", None)
    if found is None:
        found = []
        _state.failures = found
    return found


def begin() -> None:
    """Start a fresh record for the command about to run (on this thread)."""
    _state.failures = []


def fail(message: str = "", show: bool = True) -> None:
    """The running command failed: print the reason (as "❌ ...") and record it."""
    text = str(message or "").strip()
    if text.startswith(ERROR_MARK):
        text = text[len(ERROR_MARK):].strip()
    text = text or "The command failed."
    if show:
        print(f"{ERROR_MARK} {text}")
    _failures().append(text)


def failures() -> List[str]:
    return list(_failures())


def failed() -> bool:
    return bool(_failures())


def last_line_failure(output: str) -> Optional[str]:
    """The safety net: the reason, if the last printed line is an error line."""
    lines = [line.strip() for line in str(output or "").splitlines() if line.strip()]
    if not lines:
        return None
    last = lines[-1]
    if last.startswith(ERROR_MARK):
        return last[len(ERROR_MARK):].strip() or "The command failed."
    if last.startswith("Error") or last.startswith("ERROR"):
        return last
    return None


def outcome(output: str = "") -> Tuple[bool, str]:
    """(ok, reason) for the command that just ran on this thread, given what it printed."""
    recorded = _failures()
    if recorded:
        return False, recorded[0]
    reason = last_line_failure(output)
    if reason:
        return False, reason
    return True, ""


def exit_code(output: str = "") -> int:
    """For the command line: 1 when the command failed (recorded, or its last line)."""
    ok, _reason = outcome(output)
    return 0 if ok else 1


class OutputTail:
    """Passes everything through to the real stream and keeps the last few
    lines, so the command line can apply the same last-line rule as the
    dashboard (which captures the whole output)."""

    _KEEP = 4096

    def __init__(self, stream):
        self._stream = stream
        self._tail = ""

    def write(self, text):
        try:
            self._tail = (self._tail + str(text))[-self._KEEP:]
        except Exception:
            pass
        return self._stream.write(text)

    def flush(self):
        return self._stream.flush()

    def text(self) -> str:
        return self._tail

    def __getattr__(self, name):
        return getattr(self._stream, name)
