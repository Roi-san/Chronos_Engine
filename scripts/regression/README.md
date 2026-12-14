# Regression scripts and probes

Tools for proving a change, used for every scheduler change since 2026-11-17 (see `docs/START_HERE.md`, "How to work"). None of them are pytest tests and none touch the real `user/` folder: each builds fake data on the repository's temporary test fixture (`tests/chronos_fixture.py`) inside an export you point it at.

## The before/after routine

```bash
git archive HEAD | tar -x -C /tmp/before          # unchanged code
git archive HEAD | tar -x -C /tmp/after           # then copy your changed files into it
for f in rich_dump status_week status_matrix fixed_week plan_dump; do
  python scripts/regression/$f.py /tmp/before > before_$f.txt
  python scripts/regression/$f.py /tmp/after  > after_$f.txt
  diff --strip-trailing-cr before_$f.txt after_$f.txt
done
```

Identical dumps mean the change did not move anything in those fake lives. When they differ, every difference must be explained in the design doc of the change.

## Plan dumps (fake lives over a week)

| Script | What it prints |
| --- | --- |
| `rich_dump.py <export>` | A realistic fake life (sleep, meals, a morning routine, admin and focus windows, habits, tasks, a goal, a commitment) planned for seven days. |
| `status_week.py <export>` | A week where today's status changes every day (good, low, sick, exhausted, ...) with items that need certain status: what is swapped, kept or saved. |
| `status_matrix.py <export>` | One line per status scenario (needs energy high on a sick day, and so on): what Kairos plans. |
| `fixed_week.py <export>` | A week with fixed-time slots that need status (a gym slot, deep work). |
| `plan_dump.py <export>` | The base fixture day, plain. |
| `with_breathing.py <export> <script.py>` | Runs one of the dumps above with breathing room switched on (5/5, the shipped values). |
| `chores_month.py <export>` | Four weeks with all 26 Chore Setup chores (set up on Monday 16 November 2026); a fake user does what is planned, with a few chores skipped on purpose. Per day: the once-per-period chores planned and their state; then a summary (most on one day, which weeks each weekly chore was done). Added with recurring items (D2, 2026-11-19). |
| `compare_days.py <before.txt> <after.txt>` | Compares two dumps day by day: same items? which times moved? any overlaps? |

## Probes (measure one behaviour)

| Script | Measures | Used for |
| --- | --- | --- |
| `sleep_probe.py <export> [--json]` | Where the day ends for different sleep anchors and clock times | `docs/scheduling/sleep_after_midnight.md` |
| `midnight_probe.py <export>` | What breaks downstream when the day ends at 24:00 or later | same |
| `gap_probe.py <export> [--json]` | Where work goes around a fixed slot, and how tightly | `docs/scheduling/gaps_and_breathing_room.md` |
| `break_probe.py <export>` | Whether an authored break block reaches the timer as a break | issue 6 (`91dc4b9`) |
| `routine_probe.py <export>` | How routines with and without their own length are placed | `docs/scheduling/item_lengths.md` |

## What Home would show

`python scripts/regression/e2e_home.py <export>` prints `home_api._today()` for the export: today's blocks as Home lists them. Use it after a real `python modules/console.py today reschedule` inside the export.

## In a real browser

`brain_dump_check.js` drives the dashboard in headless Chrome: Home's **no length** tag, then the Brain Dump wizard with a Length field. Copy its pattern for other dashboard checks.

`onboarding_check.js` walks the dashboard's onboarding to the end (added 2026-11-19, issue 32): types a nickname with the keyboard, prints every step's text, opens Life Setup from step 4, saves a day template as the Day Builder does, closes Life Setup and prints what step 4 says then, and at the end prints what is on disk (nickname, day templates, routines, habits, goals, commitments, rewards, achievements) through the server's API. To walk Life Setup itself to the end from inside onboarding, see the 2026-11-19 work-log entry (it used the scratch driver `drive.js` with `W.check` / `W.click` on Life Setup).

`when_and_skip_check.js` (added 2026-11-20, decisions D8 and D9) uses Home's capture box (How often, When), the Routine Builder (How often, When: save, reload, clear), plans the day, and presses "Skip this week" on a weekly item; it prints what is on disk after every step. Copy a day template into the export first (the plan runs at the real clock).

`appointment_check.js` (2026-12-07, issues 17, 33, 34) makes an appointment in Home's capture box (also without a time, which must be refused), prints what is on disk, plans the day at the real clock with a habit, a plain task and a task too long for any gap, and prints Home's Today card. Needs a day template in the export whose waking hours include the next hours; pass the appointment time as the third argument.

`goal_steps_check.js` (2026-12-07, D10; since 2026-12-08 also a goal with only names, #37) creates a goal in Goal Planning with three key steps (one "Make it a task" box unticked), saves, prints the tasks and the milestone's checklist and note on disk, then reopens the goal for editing, ticks the third step, saves again and checks for duplicates. Run it against a fresh export (it creates "Speak German").

`chore_setup_check.js` walks the Chore Setup wizard to the end (six built-in chores and one custom weekly chore, days picked where offered) and prints what the wizard says; `python scripts/regression/chore_files.py <export>` then lists what it really wrote (`frequency`, `day`, `duration`, `created`, and any nested `data` field). Always compare the two: the dashboard reported a console command as done whenever it exits normally (issue 23, fixed 2026-12-07; still compare, the screen is only as honest as the command).

`missed_and_streak_check.js` (2026-12-07, issues 14, 55, 7) on a pilot-like export (seed in the work log of 2026-12-07): Plan my day, then Home's "Missed today" (Done writes the log), the Habit Tracker's streak 0 for a broken streak, and whether the Yesterday check-in opens by itself (with an open task yesterday, and once it is all logged). `checkin_rule_check.mjs` tests the popup's rule (`hasOpenItems`) in Node.

`honest_failures_check.js` (2026-12-07, issue 23) captures a task on Home, plans the day, hides the day's plan file and presses Done: Home must give the reason ("Could not update ... There is no plan for <date> yet") and the day's log on disk must not have the task; then it puts the plan back, presses Done again and checks the log. Usage: `node honest_failures_check.js <base url> <export dir> <screenshot dir>` (it renames the plan file in the export, so pass the export's folder).

`fresh_install_check.js` (2026-12-08, roadmap phase 2; issues 35, 36, 37, 11, 66) walks a fresh install as a new friend meets it, against an export with an empty `user/` folder: the splash (version, newest changelog entry), onboarding with no status card over it, Home's "Introduce yourself" ticked, Life Setup (a ticked section's first row has its name; the review and Apply name sections without times; Commute's auto-add), the day template on disk, a habit with a Cyrillic name planned and marked Done (its history on disk), and the Today widget's options (hidden ones hidden; Buffers and Quick wins reach the run). Since `9a13e1d` it uses Work 09:00-17:00 and checks that it is saved split around Lunch with Monday to Friday (#65, #67). 23 checks, each printed PASS or FAIL. Warm the server first (load `/dashboard.html` once): on a cold first load the splash checks can time out. Run it as `NODE_PATH=<scratch>/node_modules node scripts/regression/fresh_install_check.js <base url> <export dir> <screenshot dir>`.

```bash
npm install playwright-core@1.48.2            # in any scratch folder
cd <export> && CHRONOS_DASH_PORT=8799 python utilities/dashboard/server.py &
NODE_PATH=<scratch>/node_modules node scripts/regression/brain_dump_check.js http://127.0.0.1:8799 <screenshot dir>
```

Notes: it uses the installed Chrome (`channel: 'chrome'`); it opens `/dashboard.html`, clicks the splash's Enter, and removes the Startup popup (`.alpha-launch-overlay`), which otherwise covers everything; a wizard is opened with `import('/wizards/<name>/index.js')` and `launch(...)`. Stop the server afterwards (on Windows: `Get-NetTCPConnection -LocalPort 8799` then `Stop-Process`).

`bad_day_check.js` (2026-12-08, `20be677`; issues 68 to 71 and 73) lives a bad day as the pilot would, under a fake clock: on Monday 14 December 2026 Home's capture box makes Walk, Gym, a "Gym 3 times a week" commitment, Short walk as a lighter version of Walk (How often hidden, no rhythm saved, the field empty after saving) and Short gym; the Status Mapping wizard (nothing ticked at the start; only Gym ticked; Energy Medium or better; Short gym as its lighter version; then Walk; Undo restores Walk's earlier need); a well Monday plans Gym and Walk, Sick day and a re-plan plan Short gym and Short walk; Done on both gives the commitment 1 of 3 and Walk and Gym streaks of 1; on Tuesday, well again, the full ones are back. It writes its own `profile.yml` and day template into the export. 20 checks.

`how_often_check.js` (2026-12-08, `20be677`; issues 26 and 74), Monday 14 to Wednesday 16 December 2026 under a fake clock: "On certain days…" (refuses with no day ticked; Stretch saved as `monday, thursday`, planned Monday, not Tuesday), a hand-written "Read" habit with `every 2 days` named on the Habits card, and a "Gym 3 times a week" commitment with Spread out ticked (saved on disk; Gym done Monday, resting and not planned Tuesday, back Wednesday). 14 checks.

Both take `<base url> <export dir> <clock file> <screenshot dir>` and need the server started with the fake clock (as `lived_week/README.md` shows: `CHRONOS_FAKE_CLOCK=<clock file> PYTHONPATH=<repo>/scripts/regression/lived_week/fakeclock CHRONOS_DASH_PORT=8799 python utilities/dashboard/server.py`, in the export); the script writes the clock file itself. Warm the server first (load `/dashboard.html` once). The first page load after the clock jumps to a new day can come back blank while the server is still busy; both scripts reload once and say so ("retrying once"), which is the harness, not Chronos.

**`fresh_install_check.js` and the time of day** (found 2026-12-08 22:12): run at the real clock after 22:00 it fails 3 checks (the habit is not planned, so it cannot be marked Done), on the old code too: Life Setup's default Core Sleep starts at 22:00, so the rest of the day has no room (the day ends at bedtime, issue 9). Run it before 22:00, or start the server with the fake clock (a clock file at 15:00 the same day): 23 of 23. Tracked as issue 75 (the pilot, 2026-12-14: a minor bug, fix later).

`lived_week/` (2026-12-07): a stress test of the daily loop. Seven simulated days of a pilot-like life driven through Home in headless Chrome under a fake clock (`lived_week/fakeclock/sitecustomize.py` for the server, `page.clock` for the browser), printing what Home says and what is on disk each day (`lived_week/disk.py`). How to run it: `lived_week/README.md`; the first run's findings: `docs/scheduling/lived_week.md`.
