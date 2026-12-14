# Merge guide: branch `usable-chronos` against your Chronos

Written 2026-12-14 for the main developer of Chronos and the AI agent comparing their copy with this branch. It is built for a fast comparison: one table per area, with files, functions and what each change depends on, so an area you trimmed or gated can be skipped in one step. Nothing here has been merged anywhere; the pilot (the friend who uses Chronos daily) and you decide that together.

## 1. The facts

- **Base:** `07a2bf1` ("v0.3 initial commit", `alpha_v0.3`, 17 April 2026). On GitHub (`Jeetski/Chronos_Engine`) nothing is newer than that as of 2026-12-14, so this branch is a straight line on top of it.
- **This branch:** `usable-chronos` on `Roi-san/Chronos_Engine`, about 65 commits, about 198 files, +24,000 / -1,250 lines (most of the additions are tests, regression scripts and docs). **No file was deleted.**
- **Your side:** we expect you have local work since April that we have not seen (trimming, alpha gates, fewer features). Section 4 says what each of our changes needs, so you can tell quickly which of ours still apply.
- **Goal of the branch:** make Chronos usable every day by the pilot and a few friends: nothing silently missing from the plan, the day laid out sensibly, one record of Done, forgiving streaks, honest buttons. Every behaviour change below was decided by the pilot (decision ids D1 to D12, issue numbers #1 to #75 in `docs/ISSUES_AND_NEXT_STEPS.md`).
- **The scheduler is Kairos v2** (`modules/scheduler/kairos_v2.py`) throughout. v1 is untouched and unreachable (#19).

## 2. How to compare (for the agent)

```bash
git remote add pilot https://github.com/Roi-san/Chronos_Engine.git
git fetch pilot usable-chronos
git merge-base HEAD pilot/usable-chronos     # 07a2bf1 if your work starts from alpha_v0.3
# What we changed, by file (ignore docs/, tests/, scripts/regression/ for a first pass):
git diff --stat 07a2bf1 pilot/usable-chronos -- . ':!docs' ':!tests' ':!scripts/regression'
# What you changed since the same base:
git diff --stat 07a2bf1 HEAD
# Files both sides touched (the only places a merge can conflict):
comm -12 <(git diff --name-only 07a2bf1 HEAD | sort) <(git diff --name-only 07a2bf1 pilot/usable-chronos | sort)
```

A suggested order: (1) list the files both sides touched; (2) for each area in section 4 you removed or gated, mark our rows for it as "skip"; (3) read section 3 (gates) first, because it touches your work directly; (4) bring over the shared helpers in section 5 before anything that uses them; (5) run the tests (section 9).

The tests and the regression scripts describe every behaviour in a runnable way; when in doubt about what one of our changes does, its test file (named in section 4) is the shortest exact answer.

## 3. Alpha gates: where this branch touches your gating

| What | Where | What to do on a merge |
| --- | --- | --- |
| **A tracked gate file that turns the gates off.** `user/settings/alpha_gate_settings.yml` (new in `f44cd71`) says `release_profile: alpha_v0_3`, `show_hidden_items: true`, `disable_hidden_features: false`, `show_alpha_gate_toggle: false`. It is the pilot's own setting and should **not** override yours. | `user/settings/alpha_gate_settings.yml` | Drop it (or keep yours). Nothing in our code needs it. |
| Home respects the gate: it offers only views, widgets and wizards the active profile allows, and item types the engine refuses (`disabled_item_types`) are shown as off. | `utilities/dashboard/views/home/index.js` (`gateBlocks`, `canView`, `canWidget`, `canWizard`, `typeOff`); `home_api._alpha_gate` | Reads `utilities/dashboard/config/alpha_gate_profiles.json` and `modules/alpha_gate.py` as they were in `alpha_v0.3`. If you renamed keys there, adjust these functions. |
| Home's **Turn on** button (on a gated Goals / Commitments / Projects card) writes `show_hidden_items: true` and `disable_hidden_features: false` to the gate file and reloads. | `home/index.js`, around line 480 | Keep, change or remove to match your gating policy. |
| The Today widget hides the options Kairos v2 does not read (#11). | `utilities/dashboard/widgets/today/index.js` | Independent of the gates. |

We did not change `modules/alpha_gate.py` or `alpha_gate_profiles.json`.

## 4. Changes by area

Each row: what changed, the main code, the test, and what it needs. "Needs" lists the features it builds on: if you trimmed one, the row is moot.

### 4.1 Scheduler (Kairos v2): `modules/scheduler/kairos_v2.py` (+2,300 lines) and new helpers

| Change (decision / issue) | Main code | Test | Needs |
| --- | --- | --- | --- |
| Status scale-down: an item worse-fitted than today's status is swapped for its lighter version, kept (grace, urgency, importance) or "saved for a better day"; fixed template slots too | `_scale_down_for_status`, fixed-slot pass | `test_kairos_v2_status_scale_down.py`, `test_kairos_v2_status_fixed_slots.py` | status dimensions, `status_requirements`, `mini_of`/`mini_variant` |
| Goals and commitments push their items; weights in `scheduling_priorities.yml` (Goal Alignment, Commitment Pressure, Recurring Pressure; 0 switches a factor off) | `modules/scheduler/direction.py` (new) | `test_kairos_v2_direction.py`, `test_commitment_periods.py` | goals, commitments |
| A bedtime after midnight no longer empties the day; the plan ends at bedtime (#1) | `kairos_v2` (`PLAN_LAST_MINUTE_OF_DAY`, bedtime resolution) | `test_kairos_v2_sleep_after_midnight.py` | sleep blocks |
| Sleep found by marks, not by names (D5): only a template block marked `sleep: true` or `category: sleep` + `tags: [anchor, sleep]` is sleep | `modules/scheduler/sleep_blocks.py` (new), `sleep_gate.py` | `test_sleep_blocks.py` | day templates |
| Urgent work in the earliest gap; 5-min breathing room only where the day has room (#2) | gap fill | `test_kairos_v2_gaps_and_breathing_room.py` | - |
| Items without a length are planned (30 min, `default_duration_minutes`); a routine gets its steps' total (D1, #12) | length resolution | `test_kairos_v2_item_lengths.py`, `test_home_api_item_lengths.py` | - |
| Weekly to yearly items once per period, from their turn until done, with a growing push (D2) | `modules/scheduler/recurrence.py`, `periods.py` (new) | `test_recurrence.py`, `test_periods.py`, `test_kairos_v2_recurrence.py` | `frequency` |
| An item's own time is a wish, kept when free (D7); parts of the day `when: morning / afternoon / evening / before bed` (D8) | `_place_wished_times`, `modules/scheduler/day_parts.py` (new) | `test_wished_time.py`, `test_wished_parts.py`, `test_part_of_day_fit.py` | - |
| Template choice: a template for today's weekday beats a general one, and the reason is recorded (D6) | `select_day_template` | `test_template_choice.py` | day templates |
| A block's own `days` inside a template is honoured (#67) | `_template_without_blocks_not_on` | `test_template_block_days.py` | Life Setup |
| Finished one-off tasks do not return the next day | candidate filter | `test_kairos_v2_finished_tasks.py` | - |
| Tasks need no date or goal to be planned (#13), always after items with a reason | open-task fill | `test_open_tasks.py` | - |
| Appointments locked at their time (#17, #47); what did not fit is recorded (`schedule.not_placed`) | anchors, overflow | `test_appointments.py`, `test_not_placed.py` | appointments |
| A missed fixed-time item comes back within a late window (3 h), then is "missed" (D4, #14) | `_set_aside_missed_slots` | `test_missed_slots.py` | - |
| Light days are "balanced": first item now, spare time shared out (D3; `light_day_layout`, code default `packed`) | light-day layout | `test_light_days.py` | - |
| Time blocks (work, meals) are time, not to-dos (#59); a part-of-day item is shortened to stay in its part (#61) | `_place_wished_times` | `test_time_blocks_are_time.py`, `test_part_of_day_fit.py` | - |
| Only a milestone's next key step is planned (D12, #62; `goal_later_steps`) | direction | `test_key_step_tasks.py` | goals, milestones |
| One unreadable item file no longer stops the whole plan (#31); files read as UTF-8 (#35) | loaders, `v1.read_template` | `test_unreadable_files.py`, `test_utf8_names.py` | - |
| Authored break blocks run as timer breaks (#6) | `modules/timer/main.py` | `test_kairos_v2_timer_breaks.py` | timer |

### 4.2 One record of Done (the biggest cross-cutting change)

Every way of marking something done (Home's Done / `mark`, `complete`, `did`, Start day, the Yesterday check-in, the Habit Tracker) now goes through the same follow-ups.

| Change | Main code | Test | Needs |
| --- | --- | --- | --- |
| A finished routine counts its steps; Skip on a routine skips them (D11); a routine on the plan covers its steps (#51) | `utilities/routine_steps.py` (new), `commands/mark.py` | `test_routine_steps.py`, `test_routine_members.py` | routines |
| Every Done path writes the item's history (#24); Done never closes a habit (#53) | `mark.py`, `complete.py`, `did.py`, `tracking.py`, `modules/habit/main.py` | `test_one_record.py`, `test_habits.py` | - |
| Points once per item per day (#4) | `utilities/points.py` | `test_one_record.py` | points |
| Commitments count days, unless the commitment says "times" (#28) | `modules/commitment/main.py` | `test_commitment_periods.py` | commitments |
| Streaks count turns in the item's own rhythm (#30); a broken streak shows 0 (#55); a Skip neither adds nor breaks (#63; `skip_breaks_streak`); one free day per 7 days (#64; `streak_free_day`); a lighter version done counts and adds (#68) | `recurrence.streak_at` (the one rule), `live_streak` | `test_live_streak.py`, `test_skip_keeps_streak.py`, `test_streak_free_day.py`, `test_lighter_version_streak.py` | habits |
| "Skip this week" for weekly to yearly items (`skip: period` in the day log, D9) | `mark.py`, `recurrence` | `test_skip_turn.py` | - |
| A milestone completed by hand gives points and fires triggers (#44); milestone progress from text measures, completed = 100% (#41) | `modules/milestone/main.py` | `test_milestone_progress.py` | milestones |
| Done on an appointment closes it (#58) | `mark.py` | `test_appointment_done.py` | appointments |
| **Honest failures (#23):** a command that fails records it; the dashboard answers `ok: false` with the reason instead of "Done" | `modules/command_result.py` (new), `console.py`, `server.py` | `test_honest_failures.py` | - |

### 4.3 Dashboard

| Change | Main code | Needs |
| --- | --- | --- |
| **Home view** (new): Right now, Today, status card, capture box (task, habit with How often / When / lighter version, appointment, goal, commitment with Spread out), life areas, "Saved for a better day", "Missed today", what did not fit | `views/home/index.js`, `views/home/view.yml`, `utilities/dashboard/home_api.py` (routes `/api/home/...`) | most of 4.1 and 4.2; respects gates (section 3) |
| Life Setup: a row per ticked section, days kept, a meal may sit inside Work (Work is saved split around it, #65) | `wizards/life_setup/index.js` | day templates |
| Onboarding opens the wizards that build the real thing (#32) | `wizards/onboarding/index.js`, `modules/onboarding_wizard.py` | the wizards it opens |
| Chore Setup: correct files, a day picker (#22, #29) | `wizards/chore_setup/index.js` | chores |
| Goal Planning: key steps become tasks (D10); description and metrics optional (#37) | `wizards/goal_planning/index.js`, `modules/milestone/key_steps.py` (new), `/api/milestone/key_steps` | goals, milestones |
| Status Mapping wizard rewritten in plain words; links lighter versions to existing items (#70, #71); `/api/items` sends `status_requirements`, `mini_of`, `mini_variant` | `wizards/status_mapping/index.js` (rewritten), `server.py` | status |
| Routine Builder: How often and When (D8) | `views/routine_builder/index.js` | routines |
| Yesterday check-in: opens by itself only with open items (#7); log any of the last 7 days (#64); time blocks not auto-missed (#59) | `popups/yesterday_checkin/index.js`, `server.py` | - |
| Brain Dump has a Length field; Debug Console TRICK manifest committed (#5) | `wizards/brain_dump/index.js`, `widgets/debug_console/trick.yml` | - |

### 4.4 Commands and modules (small edits)

`commands/` `mark`, `complete`, `did`, `today`, `start`, `set`, `new`, `list`, `for`, `review`, `status`, `timer`, `listener`, `achievements`; `modules/item_manager.py` (`coerce_property_value`, `normalize_tags`, `created` on new items); `modules/console.py` (command results); `modules/sound_fx.py` (the done chime no longer crashes one-shot commands, #3); `modules/task`, `note`, `reward`, `achievement`, `sequence/trends_builder.py`, `scheduler/runtime.py`, `utilities/completion_effects.py`, `registry_builder.py`. Mostly a few lines each, for the rows above.

## 5. Shared helpers (bring these first)

The pilot's rule was one helper per idea, so later features cannot drift. Most rows above call these:

| Helper | One idea |
| --- | --- |
| `modules/scheduler/periods.py` | days, weeks (Monday to Sunday), months, quarters, years; done this period; skipped days |
| `modules/scheduler/recurrence.py` | how often (`parse_frequency`), an item's turn, the push, streaks (`streak_at`) |
| `modules/scheduler/direction.py` | goal and commitment pressure, commitment states |
| `modules/scheduler/sleep_blocks.py` | what is sleep |
| `modules/scheduler/day_parts.py` | morning / afternoon / evening / before bed |
| `utilities/routine_steps.py` | what Done on any path writes (history, routine steps, one-off or repeating) |
| `modules/command_result.py` | a command's success or failure, for the dashboard |

## 6. New item fields and settings (all optional; without them the old behaviour holds)

Item fields (full list with examples: `docs/reference/item_properties.md`): `when`, `late_window`, `created`, `days` on a template block, `status_grace`, `spread_out` (commitment), `milestone` (task), `metric` (milestone), `mini_of` / `mini_variant` (existed; now also counted for streaks), `frequency` values (`weekly` to `yearly`, weekday names), `skip: period` (day log entries).

`user/settings/scheduling_settings.yml`: `default_duration_minutes` (30), `light_day_layout` (`balanced`; code default `packed`); commented and optional: `light_day_max_gap_minutes`, `missed_slot_window_minutes`, `part_of_day_shortest_minutes`, `goal_later_steps`, `skip_breaks_streak`, `streak_free_day`. `user/settings/scheduling_priorities.yml`: three new weights (Goal Alignment, Commitment Pressure, Recurring Pressure, 5 = neutral). `task_defaults.yml` no longer makes up "due tomorrow"; `appointment_defaults.yml` no longer makes up a date and time. `status_settings.yml` rows may carry `Grace`.

New API: `/api/home/...` (Home), `/api/milestone/key_steps`; `/api/items` sends three more fields.

## 7. Where a trimmed or gated copy matters most

- **Goals, commitments, milestones gated or removed:** skip `direction.py`'s callers in `kairos_v2`, D10/D12, #28, #44, #74, Goal Planning rows, Home's Goals and Commitments cards (they already hide themselves under the gate). The rest of the branch does not need them.
- **Status dimensions trimmed:** status scale-down reads every dimension in `status_settings.yml`; fewer dimensions just means fewer reasons to swap. `place` is skipped by design.
- **Points, achievements removed:** #4, #44 and #55 (streak achievements read the live streak) touch `utilities/points.py`, `modules/achievement/evaluator.py` and `commands/achievements.py`.
- **Timer / Start day trimmed:** #6 and the Start day part of one record of Done.
- **Item types removed:** Home's capture box offers task, habit, appointment, goal, commitment, project, note; `typeOff` hides what the engine refuses.
- **Files both sides likely edited:** `kairos_v2.py`, `server.py`, `console.py`, `commands/today.py`, `item_manager.py`, the wizards in 4.3, `app.js`, `dashboard.html`. Compare these by hand.

## 8. Open on this branch (not a reason to wait)

From `docs/ISSUES_AND_NEXT_STEPS.md`, the ones that touch a merge: #19 (v1 leftovers: `kairos.py`, `weekly_generator.py` stubs, `tests/test_kairos.py`, unread settings; clean-up is your call), #25 and #56 (two more copies of period code, in `commands/review.py` and `modules/milestone/main.py`), #26 (every N days not understood yet; rules proposed, the pilot wants your advice before it is built), #72 (Chronos should ask for the status each morning; to build), #9 (a day that lasts until bedtime, postponed).

## 9. Tests and checks

```bash
python -m pytest tests -q -p no:cacheprovider --ignore=tests/test_kairos.py   # 801 passed, 0 failed at 3ae4e27
```

Run tests in a throwaway export (`git archive pilot/usable-chronos | tar -x -C <dir>`), not a working copy with real data: item writes also update the SQLite mirror in `user/data/` (`tests/conftest.py` turns the mirror off for tests). `tests/test_kairos.py` is v1 and cannot pass. Before/after plan dumps of fake lives and browser checks (headless Chrome, a fake clock): `scripts/regression/README.md`.

## 10. Deeper reading, if needed

- How Kairos v2 plans now, in one place: `docs/scheduling/scheduling_algorithm_overview.md`.
- Every change with its commit and the pilot's words: `docs/ISSUES_AND_NEXT_STEPS.md`, "Done on this branch".
- The decisions D1 to D12 and why: `docs/ROADMAP.md`, `docs/scheduling/planning_and_tracking_model.md`.
- What users see changed: `docs/changelog.md`, newest entry.
- The first two commits of the branch (`f44cd71`, `7768099`, the Home hub and goals/commitments in Kairos): `docs/HOME_HUB_HANDOVER.md`.
