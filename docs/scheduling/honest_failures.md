# Honest failures (issue 23)

Built 2026-12-07, about 18:05 to 18:27 (clock readings: baseline 18:15, suite 18:21 and 18:25, docs 18:27), the first step on the path to 8/10 (`docs/NEXT_SESSION.md`, "Start here"). Status: built and checked, committed as `778e412` (2026-12-07 19:00) and pushed.

## The problem

Console commands report by printing. Nothing else said whether a command worked:

- The dashboard ran a command in process (`server._run_console_command_in_process`) and answered `ok: true` unless the server itself crashed.
- The console's `run_command` caught every exception a command raised, printed "❌ Error running command ..." and returned normally, so even a crash came back `ok: true`.
- The subprocess fallback used the exit code, and the console always exited 0.

So Home said "Done: Stretch" after `mark` printed "schedule file not found" (seen 2026-12-07, after midnight with no plan for the new date), and the Chore Setup wizard said "Created 7 chores" while creating none (issue 22, 2026-11-19). Every check of the dashboard had to read the files on disk, because the screen could not be trusted.

## The rule

One small module, `modules/command_result.py`, used by the console, the dashboard and every command the dashboard calls.

1. **A command that fails says so.** `CommandResult.fail("what went wrong")` prints the message the way Chronos always printed errors ("❌ ...") and records it for the command that is running.
2. **Safety net for the commands that still only print:** if the last line a command printed starts with "❌" or "Error", it failed. Only the last line, because some commands print a ❌ note and then succeed (`mark` prints "❌ Item 'X' not found in the schedule. Attempting to infer type..." and then looks for a note with that name).

The record is per thread (the dashboard runs commands on one worker thread while other threads serve pages) and starts fresh for each top-level command (`begin()`): the dashboard's runner, a one-shot console command, and each command typed in the interactive console.

Who reads it:

| Reader | What it does now |
| --- | --- |
| `server._run_console_command_in_process` (`/api/cli`, Start day, the widgets, the wizards) | `ok` is false when the command recorded a failure or its last line is an error line; the reason is put first in `stderr`, which every caller already shows. `/api/cli` answers HTTP 500 with `ok: false`. |
| `server.run_console_command`, subprocess fallback | Exit code, plus the same last-line rule. |
| One-shot `python modules/console.py <command>` | Exits 1 on a failure (recorded, or the last printed line; the console keeps the tail of what it printed, `CommandResult.OutputTail`). |
| Home | Done / Skip: "Could not update "<name>". <reason>" instead of "Done: <name>". Start day: a canceled start (the sleep question) no longer says "Timer is running". Plan my day and Add back already showed the reason. |

## What each command records

The commands the dashboard calls, each failure branch (the text is the same as before unless noted):

| Command | Failures recorded |
| --- | --- |
| console `run_command` | disabled by the alpha gate (command or item type), no `run()`, an exception in a command or a plugin command, unknown command; one-shot: no command parsed |
| `mark` | invalid format, invalid date, **no plan for the day** (new wording: "There is no plan for <date> yet. Plan the day first (Plan my day, or 'today reschedule')."; was "schedule file not found. Generate a schedule with 'today'."), the name is not on the plan and not a note, no type, invalid quality |
| `did` (also the Yesterday check-in) | no name, invalid date, an invalid time typed by the user (not a bad time inside the plan), a block not on the plan without start and end times, invalid quality |
| `complete` | **an item that does not exist** (new: it used to run every follow-up, points included, for a name with no file), invalid quality |
| `today` | the sleep question canceled or not understood (also "go back to sleep" and "edit sleep": nothing was planned), Kairos failed, the plan file could not be read, `today inject` usage |
| `start day` | planning failed (new: the timer no longer starts on an old or missing plan as if today's had been made), no runnable blocks, timer error, the sleep question canceled |
| `set` | a variable script failed, project template not found or empty (these printed a garbled emoji before, "??O", so not even the last-line rule could see them) |
| `status` | invalid status indicator, invalid value (also garbled "?" before) |
| `timer` | profile not found |
| `achievements` | missing id or event name, award failed, reset failed |
| `review` | export could not load the review |
| `listener` | entry point not found, stop failed |
| `redeem reward` | reward not found, delivery error |

`copy`, `rename`, `remove`, `delete`, `new` and the item modules print "❌ ... does not exist" (or "Error: ...") as their last line, so the safety net covers them. The other ~80 commands are covered the same way where their failure is the last line; converting them one by one can happen when someone touches them.

## Decisions taken without the pilot (technical, can be changed)

- **Start day stops when planning fails.** Before, it went on and started the timer from whatever plan was on disk. Honest: say the plan could not be made.
- **"Go back to sleep" counts as not done.** The dashboard asks the sleep question before running the command, so this only shows in the console (exit 1).
- **A ❌ note followed by success is a success.** Only the last line counts, and only commands that record a failure fail regardless of what they print afterwards.

## Tests

`tests/test_honest_failures.py`, 17 tests, written before the code: **8 failed, 9 passed** (the 9: the new module's own unit tests and the success controls). After the code: 17 passed. Full suite: **677 passed, 0 failed** (660 before), in a throwaway export.

| Class | What it pins |
| --- | --- |
| `TheRecord` (5) | `fail` prints and records; no double ❌; `begin` resets; the last-line rule (❌, "Error", a ❌ note followed by success); one thread's failure does not leak into another |
| `TheDashboardSaysWhatHappened` (11) | through `_run_console_command_in_process`: Done with no plan, a name that is nowhere, `did` without times or with a bad date, `complete` of a missing item (and no points), an unknown command, `copy` of a missing item (safety net), a command that raises, a failure does not leak into the next command; controls: Done on the plan, `complete` of a real item |
| `PlanningTheDay` (1) | a plan that is made is a success |

## Checked by hand (2026-12-07, a throwaway export, not the pilot's data)

- Console exit codes: `copy` of a missing task 1, `mark` of a missing item 1, unknown command 1, `list task` 0, `today reschedule` 0.
- The real server (port 8799) over HTTP: `mark` with no plan: HTTP 500, `ok: false`, the reason in `stderr`; `copy` of a missing task the same; `today reschedule`: 200, `ok: true`.
- Headless Chrome, `scripts/regression/honest_failures_check.js`: capture a task on Home, Plan my day ("Day planned: 1 block."), hide the plan file, press Done: "Could not update "Honest check task". There is no plan for 2026-12-07 yet. Plan the day first (Plan my day, or 'today reschedule')." and nothing in the day's log on disk; plan file back, Done: "Done: Honest check task" and the entry is in the log. No page errors.

## Build log

- ~18:05 Read `run_console_command`: in process, `ok` was true unless the server's own call raised, and the console catches every exception; 156 "❌" prints and ~40 "Error:" prints across `commands/` and `modules/`, plus failures printed with no marker (`print(err)`, "Reschedule canceled", "Shadow run failed"). Too many to convert one by one, so: a shared record plus a last-line safety net.
- ~18:10 Checked that every "❌" in the code starts an error print (one log line in the listener aside), and that `mark` prints a ❌ note before it may succeed: so the safety net reads only the last line.
- 18:15 Baseline in an export: 660 passed. Tests written, 8 failed before.
- ~18:20 Wired the server, the console, `mark`, `did`, `complete`, `today`, `start`, then `set`, `status`, `timer`, `achievements`, `review`, `listener`, reward redeem. `did` records a bad time only where the user typed it (the same helper also reads times from the plan). Start day compares the failure count before and after planning, so an earlier failure in the interactive console does not stop it.
- ~18:22 The console's one-shot mode did not see the last-line rule (`copy` exited 0): added `OutputTail`, which passes everything through and keeps the tail.
- ~18:24 Browser check passed; `mark`'s reason reworded for Home.
