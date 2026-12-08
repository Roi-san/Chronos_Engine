# Chronos Scheduling Algorithm Overview (Kairos v2)

Written 2026-12-08 on branch `usable-chronos`, for reviewing the branch. It describes the scheduler that runs today, Kairos v2, and what the branch changed in it and around it. The old v1 overview is kept unchanged below ("Archived: the v1 overview"). Details live in the design docs named in each section (`docs/scheduling/`); the order of work and the reasons are in `docs/ROADMAP.md`; every issue number (#14, D3 ...) is in `docs/ISSUES_AND_NEXT_STEPS.md`.

## In short

Kairos v2 (`modules/scheduler/kairos_v2.py`, class `KairosV2Scheduler`) builds one day's plan from the YAML files under `user/`. It runs when you press **Plan my day** or **Re-plan from now** on Home (both run the console command `today reschedule`), or `today` / `today reschedule` in the console. It plans from now (a re-plan) or from wake-up, until the bedtime of the day template, and writes `user/schedules/schedule_<date>.yml` plus a decision log (`user/logs/kairos_v2_decision_log_latest.md`). Nothing else plans: v1 (`kairos.py`, `weekly_generator.py`) only raises an error, and `today kairos week` is disabled.

The branch's guiding rules (the pilot's, `docs/START_HERE.md`): forgiving by default and strict only by a setting; keep things visible (Home says what did not fit and why); one shared helper per idea (what day and period it is, whether something was done, an item's length) so features cannot disagree.

## How one plan is made

`generate_schedule()` runs these phases in order (`docs/dev/architecture.md`, section 3, lists them with more detail):

| # | Phase (method) | What it does | Changed on this branch |
| --- | --- | --- | --- |
| 1 | `gather_information`, `model_reality` | Settings, current status, today's completion log, manual injections and edits. | |
| 2 | `model_sleep`, `commit_sleep` | Sleep blocks and sleep debt. | D5: sleep is found by its marks (`category: sleep`, the tag), not by a name containing "sleep" (`sleep_blocks.py`). |
| 3 | `ensure_week_context` ... `select_day_template` | Picks the day template. | D6: a template set for today's weekday beats a general one; the choice and its reason go into the plan and Home shows them. #67: a block with its own `days` that leave out today is taken out of the chosen template here. |
| 4 | `commit_anchor_skeleton` | Places fixed (`reschedule: never`) blocks of the template. | #17, #47: appointments and fixed library items are placed here too, locked at their time; #58: they keep their own type, so Done closes an appointment. |
| 5 | `model_day_budget` | Where the plan ends: the next bedtime; 23:59 when bedtime is after midnight (#9, postponed; `sleep_after_midnight.md`). | |
| 6 | `build_candidate_universe` | Which items are wanted today, each with its reasons (below). | D1, D2, D10-D12, #13, #62 (below). |
| 7 | `remove_reality_impossible_candidates` | Drops what was done or skipped today; scales down to today's status (lighter versions, grace, urgent stays). | Status scale-down (`status_scale_down_design.md`); #53: only a task or appointment is "finished" for good by Done. |
| 8 | `populate_day_and_windows` ... `select_window_contents` | Lays out the timed structure, fills the template's windows by filter and score. | D7/D8 wishes and #61 (below); D4/#14 missed slots (below). |
| 9 | `handle_gaps_buffers_and_recovery`, `build_runtime_helper_windows`, `place_remaining_structure` | Fills gaps; opens helper windows for urgent work the template has no place for (Due, Deadline, Commitment, Goal windows). | |
| 10 | `run_pressure_relief_pipeline` | On overflow: lighter versions, then trims, then cuts, only where items allow it. | |
| 11 | `fill_quick_wins`, `finalize_conceptual_schedule` | The final blocks; breathing room and the light-day layout are applied here, in one place. | D3 light days; breathing room (below). |
| 12 | `_record_not_placed`, `build_timer_handoff`, `persist_decision_log_artifact` | Records what was wanted but not placed, and why; hands the plan to the timer (Start day); writes the log. | #33/#34: `schedule.not_placed`, which Home shows. |

### What is wanted today (phase 6)

An item becomes a candidate for one of these reasons (it keeps the reason, and Home can say it):

- **On the day template** (its children, windows and fixed blocks).
- **Recurring** (`recurrence.py`, `recurrence_design.md`, D2): `daily`; weekday names (`monday, thursday`); `weekly` to `yearly` once per period, from its turn (a picked `day:`, or spread evenly over the period) until it is done, with a push that grows as the period runs out (and a small one the day after a missed daily item). Frequencies it does not understand are listed, not planned (#26, open).
- **A due date or deadline** (points that grow as the date nears).
- **Pushed by a goal or commitment** (`direction.py`, `direction_goals_commitments.md`): a commitment that is behind ("Run 3 times a week" at 1 of 3 on Friday); a milestone's next key step (D10: Goal Planning's key steps are tasks). **#62: only a milestone's next open step is planned; the later ones wait until the step before is done** (`goal_later_steps: wait`; `free_time` brings back the first build, where later steps fill free time).
- **An open task** with no date, goal or commitment (#13): it fills free time after everything else.
- **A fixed library item or appointment** for today (#17, #47): placed in phase 4, not here.

Every candidate gets a length (D1, `item_lengths.md`): its own, else `default_duration_minutes` (30), and a routine the total of its steps. An item planned on a default length is tagged "no length" on Home.

### Where things go (phases 8 to 11)

- **Fixed first**: template blocks and appointments at their times.
- **An item's own time is a wish** (D7, D8; `day_parts.py`): `when: 21:00`, or a part of the day (`morning`, `afternoon`, `evening`, `before bed`). Kept when that time is free; else planned elsewhere with a note. **#61: an item with a part of the day that has some free time, but not enough, is shortened to the longest free stretch of its part (at least `part_of_day_shortest_minutes`, 5)**, so a morning stretch stays in the morning: "Stretch is 10 min today, not 15, so it fits in the morning."
- **A slot that has passed** (D4, #14; `missed_slots.md`): a re-plan after a fixed item's time brings it back only within a late window (3 hours, `missed_slot_window_minutes`, or `late_window` on the item); after that it is not planned and Home lists it under "Missed today" with Done and Skip. A time block (work, meals, sleep) simply passes: it is time, not a to-do (#59).
- **A light day** (D3, `gaps_and_breathing_room.md`): `light_day_layout: balanced` (shipped): the first item starts now, spare time is shared out with at most 30 minutes between two items, the rest stays free at the end. `packed` and `spread` are the alternatives; the code's default without the setting is `packed` (the old behaviour).
- **Breathing room**: a few minutes around work, only from spare time, never at the cost of an item (`buffer_settings.yml`).
- **What did not fit** goes to `schedule.not_placed` with the reason ("too long for any free time today; the longest free stretch is 14m"); Home shows it (#33, #34, #60).

## After the plan: doing it and the record of it

The plan is only half; the other half is what counts as done. The branch made one record of Done (roadmap step 3; `planning_and_tracking_model.md`):

- **Every Done path does the same thing**: Home's Done (`mark`), `did`, Start day (the timer), the Habit Tracker, "Missed today", "Did it" and the Yesterday check-in all write the day's log (`user/schedules/completions/<date>.yml`) and call `utilities/completion_effects.py`, which writes the item's history (`routine_steps.record_history`: `completion_dates`, `last_completed`, streaks), gives points once per item per day (#4), closes a one-off (a task, an appointment; #53), counts a routine's steps (D11), and fires milestone effects (#44).
- **Streaks** (`recurrence.streak_at`, the one rule for every writer and reader; `recurrence_design.md`, "Streaks"): turns in the item's own rhythm (days, weeks, the listed weekdays; #30); a Skip neither adds nor breaks (#63, `skip_breaks_streak`); **one free day** for a daily or listed-weekday item, at most one in any 7 days, so two empty days in a row end it; no free week for weekly items (#64, `streak_free_day`). Counted from the history, so a day logged later mends a streak. A broken streak shows 0 (#55).
- **Commitments** count days unless they say "times" (#28); periods come from `periods.py`, the one helper for "what day / week / month is it".
- **The Yesterday check-in** (`popups/yesterday_checkin/`): opens by itself only when yesterday's plan has open items (#7); time blocks are folded and not auto-missed (#59); **since #64 any of the last 7 days can be picked**, and an older day is not auto-missed just by looking at it.
- **Honest failures** (#23, `honest_failures.md`): a command that fails says so (`modules/command_result.py`); the dashboard no longer shows "Done" for something that did not happen.

## Settings the branch added

All in `user/settings/scheduling_settings.yml` (commented with the shipped value where it is the code's default). Each changes one rule back without code.

| Setting | Shipped | What | Issue |
| --- | --- | --- | --- |
| `default_duration_minutes` | 30 | Length for an item without one. | D1 |
| `missed_slot_window_minutes` | 180 | How long a passed fixed item still comes back. | D4, #14 |
| `light_day_layout`, `light_day_max_gap_minutes` | balanced, 30 | How a light day is laid out. | D3 |
| `part_of_day_shortest_minutes` | 5 | Shortest a part-of-day item is cut to, to stay in its part (0 = never). | #61 |
| `goal_later_steps` | wait | `free_time`: later key steps fill free time. | #62 |
| `skip_breaks_streak` | false | `true`: a Skip breaks a streak. | #63 |
| `streak_free_day` | true | `false`: one empty day breaks a streak. | #64 |

## Reviewing it

- **Code**: `kairos_v2.py` (phases above; each branch change has a comment with its issue number), `recurrence.py` (turns, streaks), `periods.py` (days, periods, logs), `direction.py` (goals, commitments), `day_parts.py` (parts of the day), `sleep_blocks.py`; outside the scheduler `utilities/completion_effects.py`, `utilities/routine_steps.py`, `utilities/dashboard/home_api.py` (what Home says), `modules/command_result.py`.
- **Proof**: the test suite (`python -m pytest tests -q -p no:cacheprovider --ignore=tests/test_kairos.py`, in a throwaway export; 769 passed, 0 failed on 2026-12-08); six plan dumps of fake lives compared before and after every scheduler change (`scripts/regression/README.md`); the lived week, a stress test that drives Home in headless Chrome through simulated days under a fake clock and checks the files on disk (`scripts/regression/lived_week/`, results in `lived_week.md`).
- **What changed, commit by commit**: the "Done" table of `docs/ISSUES_AND_NEXT_STEPS.md` and `docs/WORKLOG.md`; for the friend's earlier branches, `docs/HOME_HUB_HANDOVER.md`.
- **Still open** (tracker): a day that lasts past midnight (#9, postponed by the pilot, bedtime set to midnight for now), routine steps in Home and the timer (#15), breaks inside long blocks in Start day (#18), Today widget switches that do nothing in v2 (#11), unknown frequencies (#26).

---

# Archived: the v1 overview (as written 2026-03-07, kept unchanged)

> **Out of date (noted 2026-11-18).** This page describes the archived v1 scheduler (`kairos.py`, `weekly_generator.py`), which now only raises an error. The live scheduler is Kairos v2 (`modules/scheduler/kairos_v2.py`): its phases are in `docs/dev/architecture.md` (section 3), what it reads from items is in `docs/reference/item_properties.md`, and each recent change has a design doc in `docs/scheduling/`. Several things below do not exist in v2: the `chronos_core.db` candidate gather, dependency enforcement, `today kairos week`, and the `buffers:`, `breaks:`, `sprints:`, `quickwins:N` and `ignore-trends` options.

Last verified: 2026-03-07  
Primary code: `commands/today.py`, `modules/scheduler/kairos.py`, `modules/scheduler/weekly_generator.py`

## Scope

This document describes the active Chronos scheduler: **Kairos**.

- Active production path: `today`, `today reschedule`
- Diagnostics/preview path: `today kairos ...`, `today kairos week ...`
- Legacy mode exists only as compatibility fallback and is intentionally out of scope here.

Related:
- `docs/scheduling/kairos_elements_reference.md` (definitions of windows, timeblocks, buffers, anchors, injections, dependencies)

## Active Execution Paths

1. `today`
- Runs Kairos with current context and shows today’s schedule.

2. `today reschedule`
- Rebuilds today from current time and current state.
- Carries manual edits/injections into the rerun context.

3. `today kairos ...`
- Shadow/diagnostic generation using explicit runtime options.

4. `today kairos week [days:N]`
- Rolling horizon skeleton generation via `WeeklyGenerator`.

## Kairos Pipeline

1. Runtime load
- Status context (`status_settings.yml` + current status)
- Scheduling priorities and per-run overrides
- Buffer/timer/quick-wins settings
- Trend reliability from behavior mirror
- Completion logs and recent misses

2. Template and window resolution
- Forced template wins if supplied.
- Otherwise strict selection (day eligibility + place + status, then day + place).
- Collects `window` nodes and template `timeblock` nodes.

3. Candidate gather + hard filter
- Pull executable rows from `chronos_core.db`.
- Remove completed/skipped rows, non-executables, place/status mismatches, pathological durations.

4. Additive scoring
- Weighted contributions from priority/category/environment/due/deadline/happiness/status/trends/custom property.
- Optional missed-work promotion.

5. Timeline construction
- Anchors first (fail-fast on unresolved anchor conflicts).
- Manual injections, auto-injections, window placement.
- Template timeblocks and quick-win gap fill.
- Synthetic buffers/breaks insertion if enabled.

6. Repair + dependency enforcement
- Shift-first overlap repair with optional trim/cut fallback.
- `depends_on` propagation to keep prerequisite ordering.

7. Completion marker rehydration
- Completed entries reinserted as informational markers after planning.

8. Output + observability
- Persist active schedule to `user/schedules/schedule_YYYY-MM-DD.yml`.
- Emit decision logs to `user/logs/kairos_decision_log_*`.

## `today reschedule` Semantics

Kairos reschedule behavior is intentionally "live-day aware":
- Uses remaining-day capacity (`start_from_now=true`).
- Promotes recent misses when configured.
- Applies manual modifications and injection records.
- Writes auto-cut outcomes as skipped completion entries for consistency.

## Runtime Controls (Chronos syntax)

- `template:<name|path>`
- `status:key=value,key=value`
- `prioritize:key=value,key=value`
- `custom_property:<property_name>`
- `buffers:true|false`
- `breaks:timer|none`
- `sprints:true|false`
- `timer_profile:<profile_name>`
- `quickwins:N`
- `ignore-trends` or `ignore-trends:true|false`
- `days:N` (weekly mode)

## Key Files

- `commands/today.py`
- `modules/scheduler/kairos.py`
- `modules/scheduler/weekly_generator.py`
- `user/settings/scheduling_priorities.yml`
- `user/settings/status_settings.yml`
- `user/settings/buffer_settings.yml`
- `user/settings/timer_settings.yml`
- `user/settings/timer_profiles.yml`
- `user/settings/quick_wins_settings.yml`
- `user/data/chronos_core.db`
- `user/data/chronos_behavior.db`

## Debug Baseline

1. Run: `today kairos ...`
2. Inspect:
- `user/logs/kairos_decision_log_latest.md`
- `user/logs/kairos_decision_log_latest.yml`
3. Adjust status/template/anchors/settings.
4. Apply with `today reschedule`.



