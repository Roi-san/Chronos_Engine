# Start here

For anyone, a person or a new AI session, picking up work on this repository. Ten minutes here saves hours.
**Coming back to continue the work? Read `docs/NEXT_SESSION.md` first**: where things stand, what to do next in what order, and the biggest obstacles to smooth scheduling.
Last updated: 2026-12-07 (update this line, and "Where things stand", every work session).

## What Chronos is

Chronos Engine is a local "life engine". You describe your life once: goals, commitments, habits and chores, routines, a day template with your fixed times, and the status dimensions you track (health, energy, focus, ...). Its scheduler, **Kairos**, then plans each day around all of that and around how you feel today.

- Data: YAML files under `user/`, one file per item.
- Ways in: the CLI (`python modules/console.py <command>`), a local dashboard (`utilities/dashboard/server.py`, with Home as the landing page), and a background listener (alarms, reminders, the timer).
- An AI copilot, Nia, runs through ADUC (`Agents Dress Up Committee/`) and supports only the Gemini and Codex CLIs. It has never been tested here, because it sends personal data to an external service.

## Who is who

- **The friend** is Chronos's original author and works upstream. Their newest branch is `alpha_v0.3` (`07a2bf1`, 2026-04-17). Git remotes: `upstream` (theirs) and `origin` (the pilot's fork).
- **The pilot** is the person this work is for. They use Chronos themselves and want a few friends to use it.
- Work happens on **`usable-chronos`** (since 2026-11-19), branched from `home-hub-fixes` at `b1f223e`, which is built on `home-hub`; all pushed to `origin`. (Until 2026-11-19 the work was on `home-hub-fixes`.) Nothing is merged upstream; scheduler changes are a prototype for the friend to review.

## The philosophy (do not skip this)

The friend's: life's problem is structure, not motivation. Chronos makes structure visible as nested layers (week, day, routine, subroutine, microroutine, item), and each weekday can be dedicated to one part of life (`docs/philosophy.md`, `docs/guides/what_is_chronos/`).

The pilot's, which decides every behaviour choice:

1. Chronos is a kind, outsourced planner that helps you plan, start and switch tasks. A plan so strict that you do not dare open it has failed.
2. Forgiving by default, strict only by choice. Every rule that could feel strict gets a setting.
3. Keep things visible. Seeing an item and skipping it beats not seeing it; nothing silently disappears.
4. Never punish. Missed things come back with a little more push, never as penalties or double portions.
5. Philosophical choices belong to the pilot. Offer the options with a recommendation, then write the decision down.
6. Usable first. Fix what breaks or lies in the daily loop before building new features.

What that looks like in the code: status scale-down with one step of Grace, lighter versions and "saved for a better day" (`docs/scheduling/status_scale_down_design.md`); "the day starts when you wake up" (`sleep_after_midnight.md`); breathing room only from spare time (`gaps_and_breathing_room.md`); items without a length still get planned (`item_lengths.md`).

## Read in this order

1. This file.
2. `docs/ROADMAP.md`: the agreed strategy, the phases, the open decisions (D1-D4).
3. `docs/ISSUES_AND_NEXT_STEPS.md`: every known issue with a number, next tasks, and what is done (with commits).
4. `docs/WORKLOG.md`: every change in order. Read the last few entries.
5. The design doc of whatever you touch, in `docs/scheduling/`.
6. `docs/reference/item_properties.md`: what Kairos v2 does with each item field (checked against the code).
7. `docs/dev/architecture.md`: the runtime overview.
8. `docs/HOME_HUB_HANDOVER.md`: what the branches changed, written for the friend.

Two old pages, `docs/scheduling/scheduling_algorithm_overview.md` and `scheduling_algorithm_deep_dive.md`, describe the archived v1 scheduler (they carry a banner).

## Where things live

| Path | What |
| --- | --- |
| `commands/*.py` | One file per console command (`run(args, properties)`). `today.py` routes `today` / `today reschedule` to Kairos v2. |
| `modules/console.py` | The CLI: parsing, dispatch, scripts. |
| `modules/item_manager.py` | Item files: create, read, write. |
| `modules/scheduler/kairos_v2.py` | **Kairos v2, the only scheduler that runs** (about 7600 lines; map below). |
| `modules/scheduler/direction.py` | Goal, commitment and recurring pressure (the signals Kairos scores and Home explains). |
| `modules/scheduler/periods.py` | **The one shared helper for days and periods** (since 2026-11-19): what day it is, where a day / week / month / quarter / year starts and ends, and on which days something was done (item history, the daily completion logs, lighter versions). Commitments and recurring items both use it. Anything new that needs "today" or "this week" should too. |
| `modules/scheduler/sleep_blocks.py` | **What counts as sleep** (since 2026-11-19, D5): only a day-template block marked as sleep; names never decide except on a day with no marked block. Kairos and the sleep gate use it. |
| `modules/scheduler/day_parts.py` | **Parts of the day** (since 2026-11-20, D8): what `when: morning / afternoon / evening / before bed` means, from waking up to bedtime. Kairos's `_place_wished_times` uses it. |
| `utilities/routine_steps.py` | **A finished routine counts its steps** (since 2026-12-07, D11): what a routine's steps are, and recording them (log entries with `via`, the steps' own history) when the routine is done or skipped. Every completion path calls it (`mark`, `complete`, `did`, the timer); `record_history` is also `mark`'s history code. |
| `modules/command_result.py` | **Did a command work?** (since 2026-12-07, issue 23): a command that fails calls `CommandResult.fail("reason")`; the dashboard (`ok: false`, the reason in `stderr`) and a one-shot console command (exit 1) read it; a last printed line starting with "❌" or "Error" also counts as failed. Use `fail()` in any new command. |
| `modules/milestone/key_steps.py` | **Goal Planning's key steps become tasks** (since 2026-12-07, D10) and the milestone's checklist; behind `/api/milestone/key_steps`. |
| `modules/scheduler/recurrence.py` | Recurring items (D2): what `frequency` means, each weekly to yearly item's turn (a picked `day:` or spread over the period), and whether it is on today's plan. `docs/scheduling/recurrence_design.md`. |
| `modules/scheduler/runtime.py` | The day file format and the timer's plan (`build_schedule_plan`). |
| `modules/scheduler/v1.py` | Template helpers Kairos uses, and the schedule-file editors behind `trim`, `cut`, `shift`, `mark` and friends. |
| `modules/scheduler/kairos.py`, `weekly_generator.py`, `verify_kairos.py` | Kairos v1 stubs that only raise. The full v1 is in git history: `git show b1b0bb2:modules/scheduler/kairos.py`. |
| `modules/timer/main.py` | The timer, including Start day. |
| `modules/<type>/main.py` | Per-type behaviour (habit, commitment, task, ...). |
| `utilities/dashboard/server.py` | The dashboard's HTTP server. |
| `utilities/dashboard/home_api.py` | Home's data: turns Kairos's records into sentences (`status_effects`, `length_notes`). |
| `utilities/dashboard/views/`, `widgets/`, `wizards/`, `popups/`, `gadgets/` | Drop-in dashboard components (`views/home/` is Home). |
| `user/` | Data. Shipped defaults are tracked in git; **the pilot's real data lives here too: never test in it.** |
| `tests/` | The suite. `chronos_fixture.py` builds a temporary fake user. |
| `scripts/regression/` | Fake-life plan dumps and probes for before/after comparisons (see its README). |
| `docs/` | Everything above, plus feature pages and references. |

There have been three schedulers: an unreachable pre-Kairos one at the bottom of `commands/today.py`, Kairos v1 (archived), and **Kairos v2**. Only v2 runs.

## Kairos v2 in one page

`KairosV2Scheduler(context).generate_schedule(date)` runs these phases in order (method names are searchable):

| Phase | Decides | Notes on what this branch added |
| --- | --- | --- |
| `gather_information`, `model_reality` | Settings, current status, today's completions, manual injections and adjustments | |
| `model_sleep`, `commit_sleep` | Sleep debt; whether you are inside a sleep block now; the sleep prompt's answer | |
| `select_week_template`, `derive_week_days`, `select_day_template` | Which day template applies | Template choice: weekday, `prioritize:` preferences, closest status, a template naming today's weekday (2026-11-19), then name; why it chose: `schedule.day_template_choice`; sleep blocks: `schedule.sleep_blocks` |
| `commit_anchor_skeleton` | Anchors (`reschedule: never`) and hard injections | |
| `model_day_budget` | Where the plan ends (the next bedtime) | `_resolve_next_bedtime`, `PLAN_LAST_MINUTE_OF_DAY` |
| `build_candidate_universe` | What is in scope today | Goals/commitments push items in (`direction.py`); recurring items are in scope when `recurrence.py` says it is their turn and they are not done this period (`schedule.recurring`); every candidate passes through `_normalize_candidate`, where items without a length get one (`_effective_length`) |
| `remove_reality_impossible_candidates` | Drops done/skipped items; scales down to today's status | `_scale_down_for_status` |
| `populate_day_and_windows` and the window phases | Fixed-time slots, windows | `_fill_structure_length`, `_scale_down_fixed_time_nodes`; an item's own time as a wish, `_place_wished_times` (2026-11-19, `schedule.wished_times`) |
| `handle_gaps_buffers_and_recovery`, `build_runtime_helper_windows`, `place_remaining_structure` | Gap filling; helper windows for urgent work | `_runtime_helper_settings` (earliest gap) |
| `run_pressure_relief_pipeline` | Overflow: lighter versions, then trims, then cuts, only where allowed | |
| `fill_quick_wins`, `finalize_conceptual_schedule` | Final blocks | Breathing room in `_apply_breathing_room` |
| `build_timer_handoff`, `persist_decision_log_artifact` | The timer's units; the decision log | `_build_timer_execution_units` |

Scoring: `_urgency_bonus` adds due date, deadline, goal, commitment and recurring points; weights come from `user/settings/scheduling_priorities.yml` (0-10, 5 neutral, 0 off; rows include Goal Alignment, Commitment Pressure and, since 2026-11-19, Recurring Pressure).

**Output.** `user/schedules/schedule_YYYY-MM-DD.yml` with `kind: kairos_v2_day_runtime` and a `schedule` map of records: `day_template`, `day_budget`, `candidate_universe`, `assumed_lengths`, `recurring`, `reality_filtered_candidates`, `status_scale_down`, `direction`, `day_population`, `conceptual_schedule`, `breathing_room`, `timer_handoff`, and more. The decision log is `user/logs/kairos_v2_decision_log_latest.md`. Home reads the day file through `home_api.py`; the view only displays.

**Settings Kairos v2 reads.** `scheduling_priorities.yml` (weights), `scheduling_settings.yml` (`default_duration_minutes`, `runtime_helper_windows`), `buffer_settings.yml` (`global_dynamic_buffer`), `status_settings.yml` with each `<dimension>_settings.yml`, `quick_wins_settings.yml`, category and priority settings, `map_of_happiness.yml`. It does not read `scheduling_defaults.yml`, and it ignores several options the Today widget sends (issue 11).

## How to work: the checklist for every change

1. `git fetch`, compare with `origin`, read `git log -5`.
2. Read the tracker entry and the design doc.
3. Philosophical choice? Ask the pilot with options and a recommendation. Technical choice? Decide, and write the reason down.
4. Write the tests first and run them on the unchanged code. Record how many fail.
5. Change the code. One shared helper per idea; comments say why, not what.
6. Run the full suite in a throwaway export. The baseline is in "Where things stand"; any failure is new.
7. Scheduler changes: fake-life dumps before and after (`scripts/regression/`) and an end-to-end run of the real `today reschedule`.
8. Dashboard changes: a headless-browser check (`scripts/regression/README.md`).
9. Docs in the same piece of work: the design doc, the reference docs, the tracker, the roadmap, a `docs/WORKLOG.md` entry, and the handover if the friend should know.
10. Commit the code, then the docs with the code's hash. Push.

## Testing recipes

- **Throwaway export:** `git archive HEAD | tar -x -C <dir>`, then copy your changed files over. Run everything there, never in the repo's `user/`.
- **Suite:** `python -m pytest tests -q -p no:cacheprovider --ignore=tests/test_kairos.py` (`test_kairos.py` tests archived v1). Runs in about 30 seconds.
- **Docs checker:** `python scripts/check_docs_drift.py`.
- **The real command:** `python modules/console.py today reschedule`. Inside a sleep block it asks the sleep question; answer on the command line with `sleep_policy:stay_awake` (or `go_back_to_sleep`). `template:<name>` forces a day template.
- **What Home would show:** `python scripts/regression/e2e_home.py <export>`.
- **Dashboard:** `CHRONOS_DASH_PORT=8799 python utilities/dashboard/server.py` in the export, then the browser script in `scripts/regression/`.

## Gotchas

- `python -I` hides PyYAML on the pilot's machine (it is in user site-packages). Run project code without `-I`.
- After switching branches on Windows, folder casing can stay stale (`Modules` vs `modules`) and break imports.
- A new file missing from `git status`? Check `git check-ignore -v <file>` (the `debug_*` rule used to hide files).
- `new` writes `duration: 0` when no length is given; Kairos then plans the default length.
- The Startup popup covers the dashboard in a headless browser; remove `.alpha-launch-overlay` before clicking.
- Old dumps have LF line endings and new ones CRLF; compare with `diff --strip-trailing-cr`.

## Where things stand

- 2026-11-19: on `home-hub-fixes`, step 1c (recurring items, D2) committed as `0d0578a` and pushed. Full suite with it: **486 tests, 486 pass** (after midnight; the 2 in `tests/test_timer_anchor_wait.py` fail between 22:30 and midnight, issue 21, a test bug). Any other failure is new.
- Roadmap phase 1, "nothing silently missing": 1a item lengths (D1), 1b habit tests and 1c recurring items (D2) are done. Next: phase 2, the fresh-install walkthrough (`docs/ROADMAP.md`). The pilot (2026-11-19): small things first, and build so nothing needs rebuilding.
- Gotchas added on 2026-11-19: the dashboard reports a console command as done whenever it exits normally, even after an error (issue 23; fixed 2026-12-07, `modules/command_result.py`), so check the result on disk; Playwright for the browser checks is installed in an old scratchpad (`.../cb8fab29-.../scratchpad/pw/node_modules`; reinstall `playwright-core@1.48.2` if Temp was cleared).
- 2026-11-19, late evening, on **`usable-chronos`** (`feec244`, `19353dc`, `4ee70d3`, `5566407`, pushed): decisions D5 (sleep by marks, not names), D6 (template choice explained, weekday tie-break) and D7 (an item's own time is a wish) built; onboarding fixed (#32); milestone progress (#41 c, d); issue 21 fixed. **Full suite: 536 passed, 0 failed, at any hour** (the 22:30-midnight failures are gone). Tests can no longer write into the pilot's item mirror (`tests/conftest.py`), but still run them only in a throwaway export. Next: `docs/NEXT_SESSION.md`.
- 2026-11-20 ~00:10 (`a5c0f63`, pushed): D8 (parts of the day; When and How often in Home's capture box and the Routine Builder) and D9 ("Skip this week") built. **Full suite: 563 passed, 0 failed.** Next: `docs/NEXT_SESSION.md`.
- 2026-12-07 ~01:50 (`ea75403`, pushed): D10 (Goal Planning's key steps become tasks), D11 (a finished routine counts its steps), issue 13 (a task needs no date or goal to be planned) and D12 (a goal's steps one at a time) built. **Full suite: 609 passed, 0 failed.** Playwright for the browser checks is now in this session's scratchpad (`.../c66229cb-.../scratchpad/pw/node_modules`, `playwright-core@1.47.2`); reinstall if Temp was cleared. Next: `docs/NEXT_SESSION.md`.
- 2026-12-07 ~03:15 (`682669e`, pushed): appointments locked in place (#17, #47) and Home says what did not fit (#33, #34). **Full suite: 631 passed, 0 failed.**
- 2026-12-07 ~03:20 (`247578d`): #51, #53, #24 (step 3, first part). **Full suite: 641 passed, 0 failed.**
- 2026-12-07 17:20 (`c2607b5`): step 3 finished: points once per item per day (#4), commitments count days unless "times" (#28), streaks count turns (#30), hand-completed milestones (#44), the same follow-ups for every Done path. **Full suite: 660 passed, 0 failed.** #9 decided (the day ends at bedtime), build postponed. Next: `docs/NEXT_SESSION.md`.
- 2026-12-07 18:02: the pilot postponed #9 (bedtime at midnight for now). **The next steps (path to 8/10) are at the top of `docs/NEXT_SESSION.md`, "Start here".**
- 2026-12-07 18:27 (`778e412`, pushed): #23 fixed, the dashboard no longer says "done" when a command failed (`modules/command_result.py`, `docs/scheduling/honest_failures.md`). **Full suite: 677 passed, 0 failed.** The pilot decided D3, D4, #7 and #54 (all as recommended; `docs/NEXT_SESSION.md`).
- 2026-12-07 19:17 (`ba61d6e`): #14 (missed fixed-time items, `docs/scheduling/missed_slots.md`), #55 (a broken streak shows 0, `recurrence.live_streak`), #7 (the check-in popup) and #57 (two dashboard scoping bugs) built. **Full suite: 702 passed, 0 failed.** Gotcha found: an `import` inside the dashboard's `do_GET` / `do_POST` makes the name local to the whole method; import in your own branch.
- 2026-12-07 19:23 (`6741468`): D3 built, light days are balanced (`light_day_layout` in `scheduling_settings.yml`; "Light days (decided)" in `docs/scheduling/gaps_and_breathing_room.md`). **Full suite: 713 passed, 0 failed.** Next: the lived week, `docs/NEXT_SESSION.md`.
- 2026-12-07 19:44 (`8967174`): the lived week, a repeatable stress test of the daily loop (`scripts/regression/lived_week/`, `docs/scheduling/lived_week.md`); fixed #58 (Done closes an appointment) and #60. **Full suite: 718 passed, 0 failed.** All five steps to 8/10 built; four questions wait for the pilot (#59, #61, #62, #63). To test anything that depends on the date, use the fake clock there (`lived_week/fakeclock/sitecustomize.py`).
- 2026-12-07 22:03 (`161c50d`): the lived week's four questions answered by the pilot and built: #59 (time blocks are time: no "not marked", not auto-missed in the check-in), #61 (a part-of-day item is shortened to stay in its part, `part_of_day_shortest_minutes`), #62 (only a goal's next key step is planned, `goal_later_steps`), #63 (a Skip keeps a streak, `skip_breaks_streak`; "Did it" on a skipped row). **Full suite: 754 passed, 0 failed.** Open: #64. `docs/scheduling/lived_week.md`, "Decided and built".
- 2026-12-08 02:00 (`52a21f9`): #64 decided by the pilot and built: one free day for a daily streak (at most one in any 7 days; two empty days end it; none for weekly items), streaks counted from the history (`recurrence.streak_at`), and the Yesterday check-in can log any of the last 7 days. **Full suite: 769 passed, 0 failed.** A Kairos v2 overview for reviewing the branch: `docs/scheduling/scheduling_algorithm_overview.md`.
- 2026-12-08 03:15 (`aed1f9d`): a fresh install walked as a new friend (`scripts/regression/fresh_install_check.js`, 20 checks); fixed #35 (Cyrillic names), #36 (Life Setup sections without times), #66, #11 (Buffers and Quick wins work in v2; the rest hidden), #37 in part. **Full suite: 776 passed, 0 failed.** Questions for the pilot: #65, Goal Planning's required fields (#37).
- 2026-12-08 18:35 (`9a13e1d`): #65 (a meal inside Work: Work is split around it), #67 (Life Setup rows keep their days; Kairos honours a block's own `days`), Goal Planning's notes optional (#37). **Full suite: 782 passed, 0 failed.**
- 2026-12-08 22:40 (`20be677`): bad days and how often, the pilot's batches 1 and 2: #68 (a lighter version counts for the streak), #69, #70 (Status Mapping wizard rewritten), #71, #73, #74 ("Spread out" commitments), #26 in part; #72 open; every N days proposed. **Full suite: 801 passed, 0 failed.**
