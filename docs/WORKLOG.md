# Work log

Every change made on the `home-hub` and `home-hub-fixes` branches, oldest first: what was wrong, what changed, where, how it was checked, and where the details are. It exists so that a person or a new AI session can catch up without the chat history.

- New here? Read `docs/START_HERE.md` first.
- Add an entry with every commit, at the bottom. Keep the format: why, changed, checked, details. Name files and functions so they can be searched.
- The tracker (`docs/ISSUES_AND_NEXT_STEPS.md`) says what is open; the roadmap (`docs/ROADMAP.md`) says in what order. This log says what happened.

## Before the first commit (2026-11-15 and 2026-11-16)

- **2026-11-15.** An earlier session rebuilt the dashboard on an outdated copy and stripped it down to a to-do page. The pilot rejected it: Chronos is a "life engine" where you load goals, commitments, routines and habits once and it plans around your state. Lessons that still apply: add, do not remove (keep every wizard, builder and widget); always `git fetch` and compare with `origin` before starting, because an outdated copy was handed over twice.
- **2026-11-16.** The local `main` was stale (1 March 2026); the newest upstream is `alpha_v0.3` (`07a2bf1`, 2026-04-17). Branch `home-hub` was cut from it. The pilot asked for Chronos to be bug-free for their own use (not power-user complete), allowed real changes to the scheduler as a prototype for the friend to review, and had the alpha gate unlocked (`user/settings/alpha_gate_settings.yml`) so goals, commitments and projects work.

## 2026-11-17 00:45 · `f44cd71` · Home page, builder-made days, about fifteen bug fixes

- **Why.** The dashboard had no landing page. A day built in the Day Builder, Routine Builder or Life Setup wizard came out of Kairos almost empty (five independent causes). Many console commands were broken.
- **Changed.**
  - Home view: `utilities/dashboard/views/home/`, read-only `GET /api/home/summary` in `utilities/dashboard/home_api.py`. Right now, today's plan, status check-in, quick capture with `#tags`, a setup checklist, one card per area of life.
  - Kairos v2 (`modules/scheduler/kairos_v2.py`) reads the builders' `ideal_start_time` / `ideal_end_time` (helpers `normalize_template_times`, `lowercase_top_level_keys`, `prepare_day_template` in `modules/scheduler/v1.py`), finds timed blocks under `children`, understands `15m` / `90 min` / `1h30m`, finds `Name:` files, lets a routine placed as one block cover its steps (`_identities_covered_by_structure`), and does not re-queue items skipped today. `sleep_gate.py` was missing `import os`.
  - Bug fixes: `new` ignored properties; `set` and `mark` from the console; `today` view crash; tags saved as text; `find` matched nothing; `{{end_of_year}}` literal; playlists recursion; `widget:show` listener in `app.js`; Cockpit panel paths; Canvas save.
- **Checked.** 12 new tests (`tests/test_kairos_v2_builder_templates.py`). A realistic fake life through every view, widget and wizard in a headless browser.
- **Details.** `docs/HOME_HUB_HANDOVER.md`, `docs/scheduling/builder_templates_prototype.md`, `docs/guides/home.md`.

## 2026-11-17 14:47 · `7768099` · Goals and commitments become scheduling factors

- **Why.** The pilot found Kairos ignored goals and commitments ("what's the point then").
- **Changed.** `modules/scheduler/direction.py` (new): goal pressure (priority and closeness of the date), commitment pressure (slack in the period, extra push after a missed period, interchangeable targets). Wired into `kairos_v2.py`: linked items come into scope, `_urgency_bonus` adds points, helper windows open for strong pressure. Lighter versions (`mini_of` / `mini_variant`) are swapped in when today's status does not fit; `modules/commitment/main.py` counts them. Two weight rows in `user/settings/scheduling_priorities.yml`: Goal Alignment, Commitment Pressure. Home shows the reasons.
- **Checked.** `tests/test_kairos_v2_direction.py`. Suite 205 passed, 2 failed; the third upstream failure (`test_console_plugins`) was fixed on this branch.
- **Details.** `docs/scheduling/direction_goals_commitments.md`.

## 2026-11-17 19:05 · `e6c65f5` · The habit module loads again; stale docs

- **Why.** `modules/habit/main.py` had a syntax error upstream since polarity was added, so every habit command silently fell back to the generic handlers.
- **Changed.** Fixed the module; `new`, `append` and `delete` stay on the generic handlers, because that is what had really been running. Docs and the docs-drift script corrected.
- **Lesson.** When fixing a module that never loaded, check what the fallback path was doing first, because "fixing" it reroutes callers. No habit tests existed (tracker next task 3).

## 2026-11-17 19:27 · `e01ac10` · Docs say what Kairos v2 actually reads

- **Changed.** `docs/dev/architecture.md` lists the v2 phases; `docs/reference/item_properties.md` was rewritten from real runs, including a "Not read by Kairos v2" table (`essential`, `flexible`, `depends_on`, `auto_inject`, `variants`, `environment`).

## 2026-11-17 21:13 · `9c3383f` · Finished one-off tasks stop coming back

- **Why.** A completed one-off task returned the next day as overdue.
- **Changed.** Kairos skips items without a `frequency` whose status is finished (`_is_finished_one_off`), unless a commitment needs them; `complete task` writes `status: completed` like `mark` does.
- **Checked.** `tests/test_kairos_v2_finished_tasks.py`; a 7-day before/after plan diff on a fake life.

## 2026-11-17 21:14 · `30ea006` · A weight of 0 switches a factor off

- **Why.** `_priority_factor_weights` dropped rows with rank 0, so callers fell back to their defaults.

## 2026-11-17 21:48 · `4b2c818` · Status scale-down, step 1: flexible items

- **Why.** How you feel barely shaped the plan, and a better-than-needed day got the lighter version (fit was measured both ways).
- **Changed.** One-way fit with one step of grace (`Grace` per status dimension, `status_grace` per item); a lighter version as soon as today falls short; urgent items stay; otherwise importance against strain (close calls keep); the rest is "saved for a better day". Recorded in `schedule.status_scale_down`. Functions: `_score_status_shortfall`, `_scale_down_for_status`, `_status_unfit_verdict`.
- **Checked.** 37 tests (20 failed before); suite 255 passed, 2 failed (the 2 upstream ones).
- **Details.** `docs/scheduling/status_scale_down_design.md`, decisions 1 to 13 by the pilot.

## 2026-11-17 21:57 · `9c7da21` · Status scale-down, step 2: fixed template slots

- **Changed.** A fixed slot keeps its time and takes the lighter version, or is freed (`_scale_down_fixed_time_nodes`). Fixed a duplicate: the slot stayed and its lighter version was also placed elsewhere.
- **Checked.** 14 tests; suite 269 passed, 2 failed.

## 2026-11-17 22:14 · `04bc2f0` · Status scale-down, step 3: Home; the tracker is born

- **Changed.** Home's "Saved for a better day" card with **Add back** (`today inject "<name>" type:<type>`), the **tough today** tag and "Kept although ..." sentences (`home_api.status_effects`). Add back returns a fixed slot to its own time. `docs/ISSUES_AND_NEXT_STEPS.md` created at the pilot's request: one file for open issues and next tasks.
- **Checked.** 18 tests; suite 287 passed, 2 failed; end to end in headless Chrome.

## 2026-11-18 02:52 · `d652300` · Issue 1: a bedtime after midnight emptied the day

- **Why.** The pilot's Core Sleep starts at 02:00; Kairos read it as 02:00 this morning, so every re-plan planned nothing flexible. Also: no sleep block stopped the plan at 16:00; "go back to sleep" planned nothing flexible.
- **Changed.** `model_day_budget` and `_resolve_next_bedtime`: a sleep anchor starting 00:00-11:59 is a bedtime after midnight; the plan runs to 23:59 (`PLAN_LAST_MINUTE_OF_DAY`), or to the bedtime when it is past midnight and still ahead. `_derive_emergent_gaps` honours the sleep prompt's answer.
- **Checked.** 27 tests (24 failed before); suite 314 passed, 2 failed; regression dumps identical; end to end with the real clock at 02:44.
- **Details.** `docs/scheduling/sleep_after_midnight.md` (with the "day lasts until bedtime" idea for later).

## 2026-11-18 03:22 · `7c35976` · Issue 2: urgent work takes the earliest gap; breathing room

- **Why.** Urgent work only opened helper windows in gaps of 30+ minutes, so it jumped past small gaps (a deadline task went after the gym). Kairos left no margin anywhere.
- **Changed.** `RUNTIME_HELPER_DEFAULT_MIN_GAP_MINUTES = 1`. Breathing room: `_apply_breathing_room` / `_space_items` read `buffer_settings.yml` `global_dynamic_buffer` (5 minutes) and add margins only from spare time, never changing what is planned. "Light days" (pack or spread) left as an open decision.
- **Checked.** 19 tests (13 failed before); suite 333 passed, 2 failed; two fake weeks with breathing room on plan the same items.
- **Details.** `docs/scheduling/gaps_and_breathing_room.md`.

## 2026-11-18 evening · no commit · Full review of the documentation

- All 176 files in `docs/`, the ADUC and Thoughtforms docs were read; memory notes refreshed; the pilot asked for small sure fixes and an open list.

## 2026-11-18 19:50 · `03b980e` · Issue 3: the exit crash was the "done" chime

- **Why.** `python modules/console.py today reschedule` exited with 139 after saving the schedule. `python -X faulthandler` put the crash in `modules/sound_fx.py` `_play_sync`, on a daemon thread still inside pygame while Python shut down.
- **Changed.** The chime thread is no longer a daemon (Python waits for it before exit handlers run).
- **Checked.** Crashed 3 of 3 runs before, 0 of 3 after; `tests/test_sound_fx_threads.py`.

## 2026-11-18 19:50 · `91dc4b9` · Authored break blocks are breaks for the timer (issue 6)

- **Why.** `tests/test_timer_break_buffer_behavior.py` failed upstream for the wrong reason (it patched a function the timer no longer uses). Rewritten to test the live path, it exposed a real bug: Kairos v2 dropped `subtype: break` on fixed blocks, so Start day ran a break as work (completion prompt, points).
- **Changed.** The fixed-time block and its timer unit keep the subtype (`_build_conceptual_blocks`, `_build_timer_execution_units`); `runtime._normalize_execution_unit` treats subtype break/buffer as a break.
- **Checked.** `tests/test_kairos_v2_timer_breaks.py`; seven fake-life dumps identical.

## 2026-11-18 19:50 · `b085852` · TRICK manifest, skill template, a JavaScript typo (issues 5, 6)

- **Changed.** `.gitignore`'s `debug_*` hid every new file in `utilities/dashboard/widgets/debug_console/`, so its `trick.yml` never reached the repository; anchored to `/debug_*` and the manifest added. `utilities/registry_builder.py` skips the blank skill skeleton (`docs/agents/skills/template/`). `app.js` `findTrickElement` used Python's `".".join(...)`.
- **Checked.** Full suite 345 passed, **0 failed**: the first fully green suite (upstream has 3 failures).

## 2026-11-18 19:57 · `b99d81a` and 19:59 · `f44f0b4` · Docs aligned with Kairos v2

- **Changed.** The agent scheduling skill rewritten for v2; CLI reference, Kairos elements reference, settings, workflows, dashboard guide, overview and readme corrected (what v2 does not read); out-of-date banners on the two v1 algorithm pages; a dead link removed. New issues logged: 10 (weekly every day, monthly never) and 11 (options v2 never reads).

## 2026-11-18 ~20:30 · no commit · Strategy agreed

- The pilot asked for a strategy before more fixes: "usable by me and some friends first; fix the breakpoints, then build on top; build seamlessly; document everything". `docs/ROADMAP.md` written: the "usable" definition, rules for seamless changes (one shared helper per idea), Kairos v1 vs v2, where inconsistency risk really is (days and periods, free time, item lengths, routines), phases, decisions D1-D4. The tracker became one numbered list (issues 12-19 added). Committed later in `4453c88`.

## 2026-11-18 22:27 · `969cabb` · D1: items without a length get planned (issue 12)

- **Why.** Kairos cannot place a 0-minute item. `new`, Brain Dump and Chore Setup can create items with `duration: 0`. Worse, found while testing: a routine without a length of its own vanished from the plan together with its steps.
- **Decided by the pilot.** A global default length (30); a length field in Brain Dump; a routine is "a placeholder for the things inside it", never left out.
- **Changed.** `kairos_v2._effective_length` (own length or start-end span; routines: total of their steps' known lengths, else the default once; tasks and habits: `default_duration_minutes`), used in `_normalize_candidate` (every candidate) and `_fill_structure_length` (top-level structure, before fixed slots are found). `schedule.assumed_lengths`. Home: **no length** tag and sentences (`home_api.length_notes`), Tasks card wording. Brain Dump: Length field. `user/settings/scheduling_settings.yml`: the setting, and notes on what v2 reads. One builder test changed on purpose (a length-less routine is now one block).
- **Checked.** 20 new tests (17 failed before); suite 365 passed, 0 failed; dumps identical; end to end with the real CLI; headless Chrome (Home tag, Brain Dump field).
- **Details.** `docs/scheduling/item_lengths.md`.

## 2026-11-18 22:27 · `4453c88` · D1 documented; roadmap; D2 proposal

- **Changed.** `docs/ROADMAP.md`, `docs/scheduling/item_lengths.md`, `docs/scheduling/recurrence_design.md` (proposal for issue 10), tracker, handover, item properties, architecture, Home guide, Brain Dump page.

## 2026-11-18 ~22:45 · `0454ff7` · START_HERE, this work log, regression scripts in the repo

- **Changed.** `docs/START_HERE.md` (orientation for a new session), `docs/WORKLOG.md` (this file), `scripts/regression/` (the fake-life dumps, probes and browser check that only lived in temporary folders), links at the top of `docs/index.md`.

## 2026-11-18 ~22:50 · `65355e2` · Step 1b: habit tests; item modules found next to item_manager

- **Why.** The habit module once went months without loading and nothing noticed; recurring items (D2) will depend on habit completion history.
- **Changed.** `tests/test_habits.py` (15 tests): the habit module loads and is reached by dispatch; new, complete (completion_dates, last_completed, streaks, bad-habit incidents), track, delete; `complete habit` writes today's completion log and Kairos then drops the habit (`already_completed_today`).
- **Found and fixed.** The test fixture points `item_manager.ROOT_DIR` at a temporary folder, and `dispatch_command` looked for `modules/<type>/main.py` under `ROOT_DIR`, so in every test all item commands silently used the generic handlers. The lookup is now relative to `item_manager.py` (same folder in a normal run).
- **Found, logged.** Issue 20 (tests that write items also write the core mirror `chronos_core.db` of the checkout they run in). Issue 21 (`tests/test_timer_anchor_wait.py` fails between 22:30 and midnight: "90 minutes from now" wraps past midnight). Issue 4 confirmed for habits: the module refuses a second completion today, but `complete` still runs the completion effects (points).
- **Checked.** Full suite 378 passed; the 2 failures are issue 21 and fail the same way on the unchanged code.
- **Next.** Step 1c, recurring items (D2), as written in `docs/scheduling/recurrence_design.md`; not started.

## 2026-11-19 ~00:20 · no commit · A new session picks up

- The previous session (2026-11-18) had stopped at its usage limit right after committing step 1b (`7acaa59`); everything was committed and pushed, and step 1c (D2) had not started. The text the pilot pasted as "the last message" was two earlier messages drawn over each other in the terminal; the session transcript showed the real end. All docs, the tracker, the roadmap and the pilot's messages from every session were read again before any work.

## 2026-11-19 ~01:35 · `0d0578a` · Step 1c: recurring items (D2); the Chore Setup wizard works

(This entry replaced an "IN PROGRESS" note written at the start of the step, which only said the step was being built and where its build log was.)

- **Why.** Issue 10: `weekly` was planned every day, and `monthly` / `quarterly` / `yearly` never; the Chore Setup wizard writes exactly these.
- **Decided.** The D2 proposal (pilot, 2026-11-18). Then, before building, a check against the wizard showed that items without a `day:` would all join on the first day of their period (the 6 monthly chores, 3 hours, on the 1st; 14 chores on 1 January): the pilot chose option B, spread them ("most definitely B", 2026-11-19, with "be EXTREMELY CAREFUL ... i dont want that to interfere with other things"). Added while building (design decision 9, reported to the pilot): an item added after its turn this period starts with its next turn, so setting up chores mid-period does not put every passed turn on the plan as "missed".
- **Changed.**
  - `modules/scheduler/periods.py` (new): the one shared helper for days and periods (`today`, `normalize_period`, `period_bounds` and `previous_period_bounds` for day to year, `period_length`, `period_key`, `parse_day`, `completed_names_by_date` with the fast YAML parser, `mini_names_for`, `done_dates`).
  - `modules/scheduler/recurrence.py` (new): the rules (`parse_frequency`, `preferred_day`, `spread_turns`, `evaluate`, `pressure_signal`, `read_library`, `log_window_start`, `evaluate_library`, `load_recurring`; constants `RECURRING_MAX_BONUS = 24`, `MISSED_PUSH = 0.2`).
  - `modules/scheduler/direction.py`: its period and log functions moved to `periods.py` (the old names stay, pointing there); `load_direction` reads the logs once for commitments and recurring items and returns `recurring`; recurring pressure is a third signal; `bonus_for` adds its points. A failure in recurring items cannot cost goals and commitments.
  - `modules/scheduler/kairos_v2.py`: `build_candidate_universe` asks the recurring result whether an item is on today's plan (fallback when it is missing: shown, never hidden); `_frequency_applies_to_date` rewritten as that fallback (daily and weekday items exactly as before); `_recurring_record` writes `schedule.recurring`; `_status_importance` adds recurring pressure (never urgency); `direction.pushed_items` carries the recurring reason; phase notes for the decision log.
  - `modules/commitment/main.py`: periods, keys and "done" from the shared helper; the tracker reads the daily logs (Start-day completions count, issue 24), uses the day it is given, understands quarter and year, reads dates written without quotes; it still counts each completion (issue 28).
  - `modules/item_manager.py`: `generic_handle_new` stamps `created` on new habits, tasks, routines, subroutines, microroutines and timeblocks.
  - `utilities/dashboard/home_api.py`: recurring reasons and state on Home; the kept sentence for recurring importance; `periods.today()`.
  - `utilities/dashboard/wizards/chore_setup/index.js`: built-in chores created from the wizard's own list when no `_example` habit exists (issue 22); custom chores sent in the right shape (issue 29); only meaningful fields; each chore checked after it is made, failures named; day picker for weekly and monthly chores; `created`; the custom row on two lines.
  - `user/settings/scheduling_priorities.yml`: the Recurring Pressure row.
  - Tests (new): `tests/test_periods.py`, `test_recurrence.py`, `test_kairos_v2_recurrence.py`, `test_commitment_periods.py`, `test_home_api_recurrence.py`, `test_item_created.py`. Scripts (new): `scripts/regression/chores_month.py`, `chore_setup_check.js`, `chore_files.py`.
- **Checked.** 106 new tests, written first (98 failed before, 8 controls passed); full suite 486 passed, 0 failed (380 before); four deliberate breaks were each caught by the tests; fake-life dumps identical except `rich_dump`, where the weekly "Read" habit is no longer planned before its Thursday turn; the wizard walked to the end in headless Chrome before (said 7 created, made 1 wrong file) and after (7 correct files); the real `today reschedule` with the wizard's chores; Home's "Right now" in headless Chrome showing a missed weekly chore's reason; four simulated weeks with all 26 wizard chores (at most 2 once-per-period chores on a day; a skipped chore came back daily until done).
- **Found, logged.** Issues 22 to 30 (22, 27 and 29 fixed in this step; 24 fixed for commitments, open for habit streaks; 23, 25, 26, 28 and 30 open).
- **Details.** `docs/scheduling/recurrence_design.md` (decisions 1 to 9, the rule as built, tests, verification, limits, build log).

## 2026-11-19 ~01:50 · `0d0578a`, docs `3e12da5`, `b1f223e` · Step 1c committed; new branch `usable-chronos`

- **Handover restored.** `docs/HOME_HUB_HANDOVER.md` had been overwritten by accident in the pilot's editor (an older copy with a stray `/`); restored from the last commit with `git restore`, then the three step-1c additions put back (recurring items, the Chore Setup fix, the test count).
- **Committed and pushed** on `home-hub-fixes`: code `0d0578a`, docs `3e12da5`, regression README `b1f223e`. Every "not committed yet" placeholder replaced by the hash.
- **New branch `usable-chronos`** from `home-hub-fixes` at `b1f223e`, at the pilot's request. All future work goes there.
- **`docs/NEXT_SESSION.md`** (new): where things stand, the order of work, the biggest obstacles to smooth scheduling, how the pilot wants the work done. START_HERE points to it; the roadmap has the obstacle list.

## 2026-11-19 ~16:25-21:25 · `cfc5d38` · Evaluation as a new user; issue 31 fixed

- **Why.** The pilot asked whether a new user can already benefit from Chronos ("just test, try to break it, don't change code"), then asked why onboarding fails and to fix the crash on one broken file.
- **Evaluation (no code changed).** A fresh throwaway export, the dashboard in headless Chrome and the real commands: splash, onboarding, Life Setup, Home capture, Plan my day, Done / Skip / Re-plan, Start day, the next day, Goal Planning, Sick day; then stress scenarios on a fake user (an overloaded day, overlapping fixed blocks, odd input, night owl, a task longer than any gap, no template, an impossible commitment, a big life of 64 items, a sick day). Works: Life Setup, capture, planning, Right now, Done / Skip / Re-plan, Start day, carry-over, goals pushing their habits, chores, night owl, scale-down, odd names and lengths. Found and logged: issues 31 to 37. The summary and where to draw the line are in `docs/NEXT_SESSION.md`.
- **Issue 31 fixed.** `modules/scheduler/v1.py`: `read_template` catches YAML, decoding and file errors, returns None like a missing file (every caller already treats None as "nothing here") and notes the file in `UNREADABLE_FILES`. `modules/scheduler/kairos_v2.py`: `generate_schedule` clears that list at the start of a run; `_record_unreadable_files` writes `schedule.unreadable_files` ([{file, error}]), a decision-log note and a console line. Not changed: the reading encoding (issue 35).
- **Checked.** `tests/test_unreadable_files.py`, 7 tests written first (all 7 failed before); full suite 493 passed, 0 failed; the five fake-life dumps identical; the real `today reschedule` with a broken habit file plans the day and names the file.
- **Onboarding (issue 32), explained, not changed.** Its examples were dropped from the repository in `alpha_v0.3`; `copy` cannot find them and the dashboard reports success anyway. Needs the pilot's choice of fix.

## 2026-11-19 ~21:30-21:45 · no commit · Routines, day templates, goals and commitments checked

- **Why.** The pilot asked whether routines and templates work at all ("if I set a bedtime routine, will it get scheduled? a Perfect or Sick day template?") and how far goals and commitments are useful.
- **How (no code changed).** A fresh throwaway export (`scratchpad/tr`). Routines and templates: files shaped like the Routine Builder and Day Builder save them, planned by the real Kairos v2 at a fixed clock (`scratchpad/tr.py`, `tr2.py`). Goals and commitments: created through the dashboard server's `/api/item` with Home's exact payloads, the real `today reschedule`, `mark` (Home's Done), `commitments check`, `track goal`, `/api/milestone/update`; plans for Friday to the next Sunday at fixed clocks (`scratchpad/plan_at.py`, `cm_status.py`).
- **Found, logged.** Issues 38 ("bedtime" / "sleep" in a name hides the item), 39 (routines only on a day template), 40 (a day-specific template loses to a general one), 41 (goal and commitment forms; milestone progress and a crash).

## 2026-11-19 ~22:00-22:45 · `feec244`, `19353dc`, `4ee70d3` (conftest) · Onboarding fixed; milestone progress; tests kept out of the pilot's data; planning and tracking model

- **Why.** The pilot: commit the earlier work (done: `cfc5d38` code, `c5a631a` docs, pushed), "make sure the onboarding situation actually works", take on one or two sure fixes, and think through naming ("a wind-down routine or bedtime routine are the same"), template choice ("if I select a Perfect day, Kairos should pick up on that"), "how often / when", goal progress and skips, with Kairos as the backbone and no mismatches anywhere. Ask on architectural decisions.
- **Onboarding (issue 32), option A** (the earlier recommendation; the pilot asked for onboarding to work without choosing, so this is a call that follows from their rules: veto welcome). Dashboard: step 4 "Your Day" opens Life Setup and Chore Setup and shows what exists; step 5 "Goals & Commitments" opens Goal Planning; the last step lists only what was saved and what is on disk. **Removed** from `utilities/dashboard/wizards/onboarding/index.js`: the example-clone UI of steps 4 and 5 (10 examples), `copyItem`, `state.createdItems`, and the step titles "Templates & Routines" and "Goals, Commitments, Rewards". Console: `modules/onboarding_wizard.py` no longer writes an empty day template; the steps without examples point to the real tools; the missing-examples warning is gone. Details in the tracker's Done row.
- **Issue 41 c, d** (milestones): text measures no longer crash the evaluation, one bad milestone no longer stops the rest, completed means 100% (`settle_progress`, also called by `set`).
- **Found and contained: tests wrote into the pilot's item mirror** (`user/data/chronos_core.db`). This session's 9 rows were deleted right away (backup first, in the session scratchpad `db_backup/`; only rows from the temporary test folder with this evening's timestamp); `databases.yml`'s `last_sync` for the core mirror kept the new timestamp (2026-11-19T22:35:17). New `tests/conftest.py` switches the mirror off in tests. 13 older test rows remain for the pilot to decide (#45).
- **Checked.** 10 new tests (7 failed before); full suite in a throwaway copy: 501 passed, 2 failed (issue 21's clock window, 22:37); headless-Chrome onboarding walk before and after, plus a real Life Setup walk started from onboarding; files and the mirror checked on disk. No scheduling code changed, so no fake-life dumps were needed.
- **Design.** `docs/scheduling/planning_and_tracking_model.md`: three rules (meaning from what the user set, never from names; every form writes what Kairos reads; one record of what happened), a map of each concept, proposals A to E and decisions D5 to D11, and an order. New issues 42 (an item's own time is ignored), 43 (the sleep wind-down pack is never planned), 44 (hand-completed milestones give no points or triggers), 45 (old test rows in the mirror).
- **Docs touched.** Tracker (rows 42 to 45, three Done rows, a dated note on #32), this log, `docs/NEXT_SESSION.md`, `docs/ROADMAP.md` (decisions D5 to D11, a log line), `scripts/regression/README.md` (the onboarding walk), `docs/readme.md` (what onboarding does, dated).

## 2026-11-19 ~22:50-23:25 · `4ee70d3` (timer test), `5566407` · Issue 21, mirror clean-up, D5, D6, D7

- **Why.** The pilot: delete the two old failing tests if unhelpful, eject the 13 old test rows (#45), explain how templates work now, keep writing everything down for the next session, "don't stick to my input, discard it if that makes your work easier"; decisions: D5 "go with your gut", D6 yes, D7 a wish and appointments locked in place; "do these things before moving on".
- **Read first** (asked by the pilot): `docs/START_HERE.md` and `docs/ISSUES_AND_NEXT_STEPS.md` in full (since the conversation was compacted only `docs/NEXT_SESSION.md` had been read in full). Found that way: issue 20 already recorded the mirror leak and said to run tests only in an export; this session had run two test files in the repo anyway (now noted in the tracker and the Done row).
- **Issue 21** (`tests/test_timer_anchor_wait.py`): kept, not deleted. The tests check that Start day waits for a fixed block still ahead (useful); only their clock was wrong. Fixed clock at 08:30, one test added for the opposite case. At 23:04: new 4 passed, old 2 failed.
- **#45**: the 13 test rows deleted from `user/data/chronos_core.db` after a backup (`db_backup2/` in the session scratchpad); selected by their paths (`.tmp_test_kairos_v2_user...` and `...AppData/Local/Temp/tmp...`); the 7 relations all belong to the pilot's Life Skeleton and stay.
- **D5, D6, D7**: built as described in the Build log of `docs/scheduling/planning_and_tracking_model.md` and the tracker's Done rows. On the way: #46 (Sleep Settings sleep blocks were not sleep; fixed by D5), #47 (fixed library items are never planned; with appointments, #17), #48 (two small name-based sleep leftovers, left as they are). One of my D7 tests was wrong at first (a wish at 12:00, inside Work); corrected. Another needed the shipped status settings (the test fixture knows only energy and focus without their scales), copied into the fake user read-only.
- **Checked.** 32 new tests (13 + 9 + 10; 31 failed before, 1 guards unchanged behaviour), plus the timer test; full suite in a throwaway export: 517 (after D5), 526 (after D6), **536 passed, 0 failed** (after D7, 23:18); nine fake-life dumps and probes identical before and after; the real `today reschedule` with a copy of the pilot's day template (their Core Sleep is found by its marks; a Bedtime Routine is planned; two wishes for 23:30: one kept, one moved, Home says why); Home in headless Chrome (template line and plan note shown, no page errors).
- **Docs touched.** Tracker (notes on #16, #17, #20, #21, #38, #39, #40, #42, #43, #45; rows #46-#48; four Done rows; header now names `usable-chronos`), the design doc (status, decisions, Build log, log), `docs/ROADMAP.md` (D5-D7 decided, log), `docs/reference/item_properties.md` (sleep, days, template choice, an item's own time, sleep anchors), `docs/scheduling/sleep_after_midnight.md` (sleep anchor definition, dated), `docs/scheduling/builder_templates_prototype.md` (template choice, dated), `docs/agents/skills/scheduling/skill.md`, `docs/HOME_HUB_HANDOVER.md` (shaky bit 7, dated note for the friend), `docs/START_HERE.md` (where things live, the one-page Kairos map, where things stand), `docs/NEXT_SESSION.md`, this log.

## 2026-11-19 ~23:35-23:45 · `feec244`, `19353dc`, `4ee70d3`, `5566407`, docs after them · Committed and pushed

- **Why.** The pilot: "ok commit and push these changes".
- **Commits.** `feec244` onboarding (#32); `19353dc` milestone progress (#41 c, d); `4ee70d3` tests: `tests/conftest.py` (#20) and the timer test clock (#21); `5566407` Kairos D5, D6, D7 with their tests and Home's lines. D5 to D7 are one commit, not three as `docs/NEXT_SESSION.md` planned: they share hunks in `kairos_v2.py` and `home_api.py`, and splitting them would have produced commits whose state was never tested. The full suite on the committed tree alone (a fresh `git archive HEAD`): 536 passed, 0 failed.
- **Tracker.** Every "not committed yet" replaced by its hash. Moved out of the Known table, as the tracker's rule asks (fixed; their description lives in the Done rows and the entries above): #20, #21, #32, #38, #43, #45, #46. Still in the table with dated notes, partly open: #16 (picker later), #39 and #42 (no time or how-often fields in the forms yet), #40 (Day Builder has no Days field).

## 2026-11-19 ~23:40 to 2026-11-20 ~00:10 · `a5c0f63` · D8 parts of the day and the form fields; D9 Skip this week

- **Why.** The pilot: "commit and push these changes" (done, see the entry above), "about D8 the answer is 8, the most intuitive answer" (read as yes; written down so it can be corrected), "D9 also a yes", then commit and push "once tested to be working flawlessly"; "think in the grand scheme ... absolute modularity but also overall perfect cohesion".
- **Built.** As in the Build log of `docs/scheduling/planning_and_tracking_model.md` and the tracker's two Done rows. New modules: `modules/scheduler/day_parts.py`. Changed: `kairos_v2.py`, `recurrence.py`, `periods.py` (shared log loop), `direction.py`, `commands/mark.py`, `home_api.py`, Home, the Routine Builder. New tests: `tests/test_wished_parts.py` (13), `tests/test_skip_turn.py` (13), one more in `tests/test_wished_time.py`. New browser check: `scripts/regression/when_and_skip_check.js`.
- **Mistakes on the way, corrected.** A test read `schedule.recurring.by_identity`, a shape that exists only inside direction; the schedule records `schedule.recurring.items` (Home's helpers were fixed the same way before anything shipped). One assertion I first wrote could never fail (a fallback list); removed. A shell heredoc broke on quotes twice; the edits went through script files instead.
- **Found and logged.** #49 (a part wish cannot land inside a template window), #50 (before bed for a night owl is before 23:59 until issue 9).
- **Checked.** 27 new tests (the 3 guards of unchanged behaviour passed before, every other one failed before); full suite 563 passed, 0 failed (00:06, final tree); nine fake-life dumps and probes identical; the browser walk: run three times on a throwaway copy with the pilot's day template copied in (Core Sleep 02:00-10:30), after midnight on 2026-11-20. Home's capture box wrote `frequency: daily, when: before bed` / `frequency: ""` / `start_time: 19:30`, and the next item no longer inherits When; the Routine Builder saved, reloaded and cleared How often and When on disk; the plan put the Bedtime Routine at 01:05-01:30 and "Read in bed" at 01:30-02:00 (ending at the real 02:00 bedtime); "Skip this week" showed only on the weekly Laundry, wrote `status: skipped, skip: period`, and after a re-plan Laundry was gone and Home said "Skipped this week: Laundry. It is back next week."; no page errors. The walk found three things, fixed before the commit with a test each where Kairos was involved: (1) When and How often carried over to the next capture (Home kept the whole draft except the name; they now reset after Add); (2) a part of the day lying after where tonight's plan ends (a night owl's morning at 00:05) was placed after bedtime (parts are now clipped to the plan's end; `test_a_part_after_bedtime_is_not_in_this_plan`); (3) a clock-time wish after bedtime said "it would run into bedtime" (now "19:30 is after bedtime (02:00), where this plan ends"; `test_a_time_after_bedtime`)
- **A slip in the docs step, corrected.** The first run of the doc script for this entry used a draft that still said "not committed yet", 561 tests and the old test counts (my patch to the draft failed on one string and the next command ran anyway). Corrected in place right after: hashes, 563, the counts above, and the three findings of the browser walk in the design doc's Build log. Checked with a grep for "not committed yet" and "561".
- **Also updated.** `docs/NEXT_SESSION.md` (newest state first; next: D10, D11, then step 3), `docs/START_HERE.md` (`day_parts.py`, where things stand), the scheduling skill, the friend's handover note (shaky bit 7), `scripts/regression/README.md` (the new browser walk). Home's capture box keeps "For goal" and "Lighter version of" after Add as before (unchanged on purpose; only When, At and How often reset).

## 2026-12-07 ~01:15-01:50 · `ea75403` · D10 key steps become tasks; D11 a routine's steps count; issue 13 tasks need no date or goal

- **Why.** After two weeks away the pilot asked for an honest usability assessment and the three most important things (answered in chat: about 6/10 for daily use; appointments #17/#47, one record of Done / Skip / missed, a day that lasts until bedtime #9). Then: "let's tackle D10 and D11"; D10 "yes, the default suggestion", D11 "yes, the recommended option"; and a question about D10's sentence "an undated task with no goal would never be planned": "sometimes it's just a task ... all tasks may have a deadline or priority, and so do goals ... think about this hard". Then "let me know how things went". No commit asked for: nothing committed.
- **Read first.** `docs/NEXT_SESSION.md`, `docs/ISSUES_AND_NEXT_STEPS.md`, `docs/ROADMAP.md`, `docs/START_HERE.md`, the design doc; the pilot's `user/` read only (one day template, three tasks; last plan 16 November).
- **The pilot's question, answered:** they are right. A task needing a goal (or a date) to be planned was issue 13, a hole, not a design. Worse, `task_defaults.yml` hid it by giving every new task a due date of tomorrow, so every task was "overdue" the next day and pushed harder each day. Fixed first, since D10's step tasks would have hit both: open tasks are planned in free time after everything with a reason; the default date is gone. The pilot's three existing tasks keep their dates (one, "I Must start and schedule learning German", has been overdue since 2026-12-01; it may have come from that default).
- **Built.** As in the design doc's Build log (2026-12-07) and the tracker's three Done rows: `utilities/routine_steps.py` (new), `modules/milestone/key_steps.py` (new), `kairos_v2.py` (open tasks), `commands/mark.py` (steps; its history code now the shared `record_history`, with two small fixes), `commands/complete.py`, `commands/did.py`, `modules/timer/main.py`, `utilities/dashboard/server.py` (`/api/milestone/key_steps`), Goal Planning (boxes, `metric`, edit mode keeps metrics), `user/settings/task_defaults.yml`.
- **Tests changed on purpose (three older ones).** `test_kairos_v2_gaps_and_breathing_room._result` also removes the base fixture's two undated tasks (as it already removed its Stretch Break); `test_kairos_v2_builder_templates` Admin window now also gets the fixture's undated admin task (exactly the case #13 named); `test_kairos_v2_direction`: the test of the old rule ("no date, no goal: not planned") now checks the new one and was renamed `test_a_task_with_no_date_is_pushed_once_it_serves_a_goal`.
- **Mistakes on the way, corrected.** The D10 module was written in the same step as its tests; the "before" run was done in an export without the module (all 12 failed), so the record stands. My first draft of the key-step merge would have dropped checklist items made by hand; changed to keep them, with a test. A tracker row first quoted the removed row 13 with its `|` characters (would have broken the table); reworded. Two timestamps in the docs were estimates (~02:30); corrected to the real clock.
- **Found and logged.** #51 (a library routine's steps are planned on their own too; Brush teeth at 01:36 and inside the Bedtime Routine at 01:45), #52 (Goal Planning's edit mode lost the success metrics; fixed), #53 (`mark` sets `status` on a habit without a `frequency` key; found by reading). New question for the pilot: D12, a goal's key steps all at once (built) or one at a time (recommended).
- **Checked.** 42 new tests (12 + 18 + 12; 32 failed before, 10 guard unchanged behaviour); **full suite 605 passed, 0 failed** (01:34); fake-life dumps: three identical, six differing only by the base fixture's two undated tasks placed last or not fitting (checked line by line: no other item moved or vanished); console run on a copy of the pilot's day template at 01:36 (`new task` writes no due date; the Bedtime Routine planned before the 02:00 bedtime; `mark "Bedtime Routine:completed"`: "Also counted 2 steps as done", habits' dates and streaks written, points only for the routine; Home lists no extra blocks and shows the separately planned Brush teeth as done); a full next day on that template (goal steps first, then plain tasks); Goal Planning in headless Chrome, twice (the first run found #52).
- **Scratch tools.** The session scratchpad had been cleared of `mkexport.sh` and Playwright: `mkexport.sh` rewritten (`git archive HEAD` plus modified and untracked files), `playwright-core@1.47.2` installed in `scratchpad/pw`.
- **Docs touched.** Tracker (Done rows, rows 51 and 53, notes on 33, 37, 41, 44; row 13 moved to Done), the design doc (status, D10, D11, D12, map, Build log, log), `docs/ROADMAP.md`, `docs/START_HERE.md`, `docs/reference/item_properties.md`, `docs/HOME_HUB_HANDOVER.md` (shaky bit 2, dated), the scheduling skill, `scripts/regression/README.md` (the new browser walk), `docs/NEXT_SESSION.md`, this log.

## 2026-12-07 ~01:55-02:10 · `ea75403` · D12 one step at a time; commit

- **Why.** The pilot accepted the calls made for D10, D11 and #13 (no veto) and answered D12: "one at a time. However naturally sometimes the day might suit more than one of these steps to be done in the same day ... not strictly each step on different days ... a goal might have only 2 steps which are naturally done at the same time ... I don't want to overcomplicate things ... if there's a way to integrate that seamlessly do it, otherwise postpone". Then: "after you've tackled what you can, commit and push the work so far today".
- **Built.** The seamless way the existing pieces allow, with no new setting: the next step of a milestone gets the goal's push, later steps wait as open tasks (#13), so free time can still take them (`direction.py`). Details: the design doc's Build log (D12), the tracker's Done row.
- **Order slip.** The `direction.py` change was written before its tests this time; the "before" run used the old `direction.py` from HEAD in an export (4 new tests failed), so the tests-first record holds.
- **Checked.** Full suite 609 passed, 0 failed (02:01); nine dumps identical to before D12; a next day on a copy of the pilot's template.
- **Commit plan.** One code commit for D10, D11, #13 and D12 (they share `kairos_v2.py`, `tests/test_key_step_tasks.py` and build on each other: D10's step tasks need #13, D12 needs D10; splitting would give commits whose tree was never tested), then the docs with the hash.
- **Committed.** Code `ea75403` (the committed tree alone, a fresh `git archive HEAD`: 609 passed, 0 failed); these docs in the commit after it, with every "not committed yet" of today replaced by `ea75403`; both pushed.

## 2026-12-07 ~02:50-03:20 · `682669e` · Appointments locked in place (#17, #47); Home says what did not fit (#33, #34)

- **Why.** The pilot: "for 2. yes go for the suggested solution" (appointments: Home's capture box gets an Appointment kind with date, time and length), "also do the 1." (say what did not fit; no decision needed), "then push and commit; after that fix 3, which would be #51 and #53 ... think well about this".
- **Built.** As in the new `docs/scheduling/appointments_and_what_did_not_fit.md` and the tracker's two Done rows: `kairos_v2` (`_library_anchors_for`, `_fixed_item_is_on`, library anchors in `commit_anchor_skeleton`; `_record_not_placed` after the final plan), `home_api` (notes: overlaps, no time, too long, didn't fit, waiting), Home's capture box (Appointment kind, `localISODate`), `appointment_defaults.yml` (no made-up date and time).
- **Design calls that follow from the pilot's rules, open to veto.** An overlap keeps both blocks and Home says so (nothing is cut on its own). An appointment without a length gets the default item length (30) like any item (D1). Home's "didn't fit" separates what had a reason to be today from plain open tasks (one quiet line), so a long task list does not shout. A fixed weekly item is fixed on its `day:` only, not "until done".
- **Found on the way and fixed before the tests passed.** The longest free stretch first read 10 minutes instead of 40: helper windows ("Due Window") are cut out of gaps before the gaps are recorded; each keeps its source gap, now counted.
- **Tooling note.** In this Git Bash, `grep $'\r'` and `cat -A` do not show CR, so they reported a CRLF file as LF; the doc scripts now read and write each file's own line endings with Python (`git ls-files --eol` tells the truth too).
- **Checked.** 22 new tests (16 failed before; 6 guard what must stay out or unlisted); full suite 631 passed, 0 failed (03:07); nine dumps identical; the browser walk (03:08) with screenshot: appointment fixed at 07:00-08:00 and tagged FIXED, the too-long note shown, no page errors.
- **Docs touched.** Tracker (Done rows; #17, #34, #47 moved out of the Known table; note on #33), item reference (anchors, not placed), the new design doc, `docs/ROADMAP.md`, `docs/NEXT_SESSION.md`, `docs/START_HERE.md`, the handover note (dated), the scheduling skill, `scripts/regression/README.md`, this log.
- **Committed.** Code `682669e` (the committed tree alone: 631 passed, 0 failed); these docs in the commit after it; both pushed.

## 2026-12-07 ~03:10-03:20 · `247578d` (pushed 17:07 on the pilot's go) · Step 3, first part: #51, #53, #24

- **Why.** The pilot: "after that fix 3, which would be #51 and #53 I guess ... think well about this. If you need my input let me know. After you are confident this is solved in a wise, intelligent way we can think about how to move next." No commit asked for this part: not committed. (2026-12-07 17:10: committed as `247578d` and pushed, on the pilot's "after you're done ... commit, push" of that afternoon; docs in the commit after it.)
- **#51.** A routine on today's plan covers its steps whether it comes from the day template or the library, with the steps D11 counts (one definition, `routine_steps.steps_of`). Call made, open to veto: when the routine is on the plan but does not fit, its steps are not planned on their own (as for a template routine); Home says the routine did not fit. The alternative (plan the steps alone when the routine does not fit) needs placement after overflow and was left out as more machinery than the case is worth.
- **#53.** One rule for "Done closes it": a task or an appointment without a frequency (`routine_steps.is_one_off`), used by `mark` and `record_history`.
- **#24, added on my own** (part of step 3, no decision needed): D11 had made the gap sharper, since a routine's steps got history through Start day while the item itself did not. The timer and `did` now write the item's history too. A finished task in Start day no longer comes back the next day.
- **Checked.** 10 tests (6 failed before; 4 guard unchanged behaviour); full suite 641 passed, 0 failed (03:16); nine dumps identical; a next day on a copy of the pilot's template (Bedtime Routine before bed holds Brush teeth and Read a book; they are not planned again).
- **Left of step 3.** #4 (points once per item per day?) and #28 (commitments: days or completions?) need the pilot; then #30 (streaks per period for weekly items) and #44 (points and triggers for a milestone completed by hand).
- **Docs touched.** Tracker (three Done rows; #24, #51, #53 out of the Known table), item reference (one-offs, routine steps), the design doc's Build log, `docs/ROADMAP.md`, `docs/NEXT_SESSION.md`, `docs/START_HERE.md`, this log.

## 2026-12-07 17:06-17:24 · `c2607b5`, docs `d68691f` (pushed on the pilot's go) · Step 3 finished: #4, #28, #30, #44; #9 decided, build postponed

- **Why.** The pilot: "let's finish step 3. First answer YES once per day per item. And also YES for the other question in 3.1, so yes finish the #30 #44 as you laid them out. Now let's think about the bedtime. Do you think we can solve the whole thing if we agree that the day ends in bedtime? ... if you think it's risky we can postpone. After you're done ... commit, push and then let me know what you think then about how workable the whole thing is."
- **First (17:06-17:07, from the commit log).** Committed and pushed the earlier part of step 3 (#51, #53, #24) as `247578d`, docs `39f0d29`, on that go; replaced its "not committed yet" placeholders.
- **#4, #28, #30, #44 and the follow-ups.** See the tracker's Done rows and the design doc's Build log (2026-12-07 17:06-17:21). Calls made, open to veto: a skipped turn ends a streak; a partial in `did` still earns points but does not move milestones (as before); the Habit Tracker widget's Done goes through `mark` when the habit is on today's plan.
- **#28 needed one more look.** The older tests showed the friend's design for "post 10 times a week": a per-target `count` with the same date written several times. That is the "times" exception the pilot agreed to, so per-target counts count each time, in the tracker and now also in the scheduler (it counted days, which would push "10 a week" as always behind). Nothing in Chronos writes a date twice today (issue 54).
- **Tests.** 18 written first (all failed before), one added after; full suite 660 passed, 0 failed (17:20). Two slips, both caught before committing: two expected weekly streaks in my test were wrong arithmetic (the code was right), and a variable named `times` in `direction.py` overwrote the commitment's own `times` (21 failures, renamed). Nine dumps identical. Live checks on a real server in an export (port 7391): Habit Tracker Done off the plan (weekly streak 3 to 4, two clicks, points once) and on the plan (log entry, history, points), Milestones Complete twice (one achievement, one points entry).
- **#9.** The pilot's rule (the day ends at bedtime) is written down as D13 with a three-stage plan in `docs/scheduling/sleep_after_midnight.md`. Not built: it changes what "today" and a clock time mean for the plan, the timer, Home, the widgets and every history (about 59 Python files ask the clock, 33 dashboard scripts), and a mistake would put history on the wrong day. Seen while checking (between 17:20 and 17:23, port 7392): `mark` with no plan for the day printed "schedule file not found" and the server answered `ok: true` (issue 23), which is what Home's Done meets after midnight before a re-plan.
- **Tracker.** Done rows for #4, #28, #30, #44 and the follow-ups; those four rows moved out of the Known table (their text lives in the Done rows); `247578d` rows given backticks like the others; notes on #9 and #23; new #54, #55, #56.
- **Times corrected at 17:24.** The first docs commit (`d68691f`) used estimates (~17:30, "pushed 17:10"); corrected from the commit log: code 17:20:50, docs 17:23:44, and `247578d` / `39f0d29` at 17:06:48 / 17:07:00.
- **Docs touched.** Tracker, the design doc (decision note, Build log), `docs/scheduling/sleep_after_midnight.md` (Future: the decision and the plan), `docs/ROADMAP.md` (phase rows, decisions Step 3 and D13, log), `docs/NEXT_SESSION.md`, `docs/START_HERE.md`, `docs/reference/item_properties.md` (streaks, points), this log.

## 2026-12-07 17:58-18:02 · docs only · #9 postponed by the pilot; the path to 8/10 written down

- **Why.** The pilot: "I think I should postpone that ... I'll just say that my bedtime is midnight. You think this will just work for now? ... describe where you usually describe what is the next step for a new session ... explain what the next steps to bring this to an 8/10 are ... push and commit if you are confident."
- **Checked (18:00)** on a throwaway export, not the pilot's data: their kind of template with Core Sleep 00:00-08:30, planned at 10:45 and 23:00: plan to 23:59, "before bed" at 23:54-23:59, evening and daytime items as usual; the same at 02:00 for comparison. The pilot changes their own template; I did not touch `user/`.
- **Written.** `docs/NEXT_SESSION.md` gets a "Start here" section at the top: where it stands (about 7/10), the bedtime workaround and what stays true after midnight, and the five steps to 8/10 (#23; a week lived in a copy of the pilot's setup; D4 / #14; D3; #55, #7, #54), then what comes later. Notes on #9 in the tracker, `sleep_after_midnight.md`, `docs/ROADMAP.md`, `docs/START_HERE.md`.

## 2026-12-07 ~18:05-18:28 · `778e412` (committed 19:00) · #23: the dashboard no longer says "done" when a command failed; decisions D3, D4, #7, #54

- **Why.** The pilot, new session: "lets start tackling these ... think about all of it ... if u have any hesitation lay out questions for me". The path to 8/10 (`docs/NEXT_SESSION.md`, "Start here") starts with #23 because every later check trusts the screen.
- **Decisions, asked up front so later steps are not blocked** (four questions, the pilot picked the recommended option each time): D4 / #14, a missed fixed-time item comes back for up to 3 hours after its slot (each item can change this), then it is not planned and Home lists it as "Missed today" with Done and Skip; D3, light days are "Balanced" (the first item starts now, spare time shared out between items with at most about 30 minutes between them, the rest free at the end, a setting for packed / balanced / spread); #7, the Yesterday check-in opens by itself only when yesterday's plan still has items not marked Done or Skip; #54 ("one more"), later. Written in the tracker, `docs/ROADMAP.md` and `docs/NEXT_SESSION.md`; none built yet.
- **Found.** The dashboard's in-process runner answered `ok: true` unless the server's own call raised, and the console's `run_command` catches every exception a command raises, so even a crash came back `ok: true`; the console always exited 0. About 156 "❌" prints and 40 "Error:" prints, plus failures with no marker (`print(err)`, "Reschedule canceled", garbled emoji such as "??O Project ... not found" in `set` and "? Error" in `status`).
- **Built.** `modules/command_result.py`: `fail(reason)` prints "❌ reason" and records it (per thread, fresh per top-level command); a last printed line starting with "❌" or "Error" also counts as failed (only the last line: `mark` prints a ❌ note and may still succeed). Read by the dashboard's runner (`ok: false`, the reason first in `stderr`), the subprocess fallback, and the one-shot console (exit 1; `OutputTail` keeps the tail of what it printed). Failures recorded in the console itself and in every command the dashboard calls (table in the design doc). Changed behaviour: `complete` of an item that does not exist fails (it used to give points); Start day stops when planning fails; `mark`'s reason for a missing plan is reworded for Home. Home: Done / Skip shows the reason; a canceled Start day no longer says "Timer is running".
- **Checked.** Baseline 660 passed (18:15). `tests/test_honest_failures.py`, 17 tests, 8 failed before; after, full suite 677 passed, 0 failed (18:21, and again in a fresh export at 18:25). Console exit codes; the real server over HTTP (port 8799); headless Chrome, `scripts/regression/honest_failures_check.js`: PASS (the reason on Home and nothing in the log on disk without a plan; "Done" and the log entry with it). All in a throwaway export; the pilot's `user/` was not touched.
- **Mistakes on the way.** Python heredocs in Git Bash turned an escaped newline in replacement text into a real one twice (a broken f-string in `server.py`, a broken string in Home's script); caught by a parse check and fixed. I first wrote "18:30" in the docs as the finish time before reading the clock (18:27); corrected.
- **Docs touched.** New `docs/scheduling/honest_failures.md`; tracker (#23 moved to Done, decisions on #7, #14, #54 and next task 2), `docs/ROADMAP.md` (D3, D4, log), `docs/NEXT_SESSION.md`, `docs/START_HERE.md` (where things live, where things stand, the old gotcha marked fixed), `docs/HOME_HUB_HANDOVER.md`, `scripts/regression/README.md`, `docs/reference/dashboard_api.md` (`/api/milestone/key_steps` was missing since D10, so `scripts/check_docs_drift.py` failed already at `e534770`; it passes now), this log.

## 2026-12-07 19:00-19:18 · `ba61d6e` (committed 19:17) · #14 missed fixed-time items, #55 broken streaks, #7 the check-in popup, #57 two dashboard scoping bugs

- **Why.** After `778e412` was pushed (19:00) the pilot: "u said that None of them is built yet ... if they're not then fucking build them !?!? ... if its all good then u can go make a stress test for the live week challenge". So: build the decisions from 18:15 in order of size (#14, #55, #7; D3 next), then the lived week as a stress test.
- **#14 / D4.** Probe on a pilot-like day planned at 15:00: a 10:30 Morning Routine at 15:10, a 10:45 habit at 15:50, a "when: morning" habit at 15:40; Lunch (a time block) and a template habit without a length showed as "didn't fit". Built `_set_aside_missed_slots` (details and code map: `docs/scheduling/missed_slots.md`). Tests 17, 11 failed before. Home: "Missed today" card; `did` takes `type` for a block not on the plan.
- **#55.** `recurrence.live_streak`; readers switched: `/api/habits`, the habit's info, `review`, `trends_builder` (2 places), the streak achievements. Tests 6, all failed before.
- **#7.** `hasOpenItems` in the popup; Node check `scripts/regression/checkin_rule_check.mjs`.
- **#57 (new).** The browser check showed the popup still did not open: `GET /api/yesterday/checkin` failed with "cannot access free variable 're'". A local `import re` elsewhere in `do_GET` made `re` local to the whole method; a debug print in the export then showed `get_flattened_schedule` had the same problem (its failure was swallowed, so the check-in never listed yesterday's plan). A scan of the handler (`scratchpad/scope_scan.py`, AST: names imported locally and used in a branch with no import of its own; checked by hand, the `im()` assignments are fine) found one more: `import zipfile, time` in `do_POST` broke TRICK's WAIT. All three fixed; `tests/test_checkin_endpoint.py` runs the real handler on a free port against the fixture (both tests failed on `e534770`).
- **Checked.** Full suite 702 passed, 0 failed (19:15, fresh export of HEAD plus the changes); docs drift check passed; six plan dumps identical; headless Chrome, `scripts/regression/missed_and_streak_check.js` on a seeded export (pilot-like template: Core Sleep 00:00-08:30, Morning Routine 10:30-11:00 with two steps, Dinner 20:00; habit Read with stored streak 9, last done 10 days ago; yesterday's plan with "Pay rent" and Dinner): check-in opened by itself (lists Pay rent, Dinner), Missed today shown and Done logged, streak 0, check-in closed once yesterday was logged. All in throwaway exports.
- **Changed for the pilot without asking (technical):** `user/settings/scheduling_settings.yml` (tracked, also the pilot's file) gets a commented-out `missed_slot_window_minutes: 180` with an explanation, no behaviour change.
- **Docs touched.** New `docs/scheduling/missed_slots.md`; tracker (#14, #55 out of Known, Done rows for #14, #55, #7, #57; #7 row notes the 404s stay open), `docs/ROADMAP.md`, `docs/NEXT_SESSION.md`, `docs/START_HERE.md`, `docs/reference/item_properties.md` (`late_window`, live streaks), `docs/HOME_HUB_HANDOVER.md`, `scripts/regression/README.md`, this log.

## 2026-12-07 19:18-19:24 · `6741468` (committed 19:23) · D3: light days are balanced

- **Why.** The pilot's decision from 18:15 ("Balanced"), the next item on the path to 8/10, built before the lived week as asked ("build everything decided").
- **Built.** `_light_day_settings` reads `light_day_layout` (`packed` / `balanced` / `spread`, anything else is `packed`) and `light_day_max_gap_minutes` (30). `_apply_breathing_room` now also runs with breathing room off when the layout is not `packed`; `_space_items` gives out the whole breathing-room margins first, then each item after the first gets its share of the rest (balanced: up to the cap minus its margin; spread: spare divided by the number of items). The record `schedule.breathing_room` gets `layout`, `max_gap_minutes`, `spare_shared_minutes`.
- **A choice made without asking (technical):** the code's default stays `packed`, and the pilot's tracked `user/settings/scheduling_settings.yml` gets `light_day_layout: balanced` with an explanation. So every existing test, fixture and regression dump keeps its layout byte for byte, and the pilot gets what they chose.
- **Checked.** `tests/test_light_days.py`, 11 tests written first: 7 failed, 4 passed (controls). After: 11 passed; full suite 713 passed, 0 failed (19:19, fresh export of HEAD plus the changes); six plan dumps identical. End to end, a real `today reschedule` at 19:22 in the export with a pilot-like day (sleep 00:00-08:30, Dinner 20:00) and the shipped settings: Guitar 19:22, Journal 19:45, Dinner 20:00, then Read 20:35, Stretch 21:25, Clean desk 22:05, Reply to emails 22:50.
- **Docs touched.** `docs/scheduling/gaps_and_breathing_room.md` ("Light days (decided)"; the open decision kept as written below it), tracker (next task 2 built, Done row), `docs/ROADMAP.md`, `docs/NEXT_SESSION.md`, `docs/START_HERE.md`, `docs/reference/item_properties.md`, `docs/HOME_HUB_HANDOVER.md`.
- **Next.** The lived week (step 2), as a stress test.
