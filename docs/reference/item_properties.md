# Standard Item Properties

Last verified: 2026-11-17 (timeblock breaks and the timer, and assumed lengths: 2026-11-18; recurrence, `day`, `created`: 2026-11-19; sleep marks, template choice, an item's own time: 2026-11-19 late) against `modules/scheduler/recurrence.py`, `modules/scheduler/periods.py`, `modules/scheduler/kairos_v2.py`, `modules/scheduler/runtime.py`, `modules/scheduler/direction.py`, `modules/scheduler/v1.py` (template helpers), `modules/scheduler/sleep_gate.py` and `modules/item_manager.py`.

This is a practical reference of item properties that Chronos actively uses today, with the emphasis on what the active scheduler (**Kairos v2**) does with each one. Where a property is written by a builder or wizard but ignored by Kairos v2, it is listed under [Not read by Kairos v2](#not-read-by-kairos-v2).

Keys are case-insensitive at the top level of an item file: `Name:` and `name:` are the same (`ItemManager.read_item_data` and Kairos both lowercase top-level keys). Nested keys, such as those inside `status_requirements` or `filters`, are matched as written but compared case-insensitively.

## General (all item types)

- `name` (string): Human-readable name. The scheduler identifies an item by `type` + `name`, and completion logs match by name.
- `type` (string): Item type (task, habit, routine, ...). Determines the storage folder and behavior.
- `status` (string): Common values `pending`, `completed`, `skipped`, `partial`. Kairos skips items whose `status` is `inactive`, `archived`, `disabled` or `paused`. It does **not** skip `status: completed`; see the note under `due_date`.
- `tags` (list): Used by window filters, dashboards and `list`/`find`/`for` filters. Always stored as a list; a comma string given on the console is split.
- `category` (string): Ranked in `user/settings/category_settings.yml`; used in scoring and in window filters.
- `priority` (string): Ranked in `user/settings/priority_settings.yml`; used in scoring.
- `duration` (number or string): Length in minutes. Accepted: `30`, `"30"`, `1h`, `1.5h`, `15m`, `90 min`, `1h30m`, `2h 15m`. Since 2026-11-18 an item without a usable length is still planned (see [Lengths Kairos assumes](#lengths-kairos-assumes)); before, it could never be placed.
- `created` (YYYY-MM-DD): The day the item was made. Since 2026-11-19, `new` (and so the dashboard, wizards and an AI using it) writes it on habits, tasks, routines, subroutines, microroutines and timeblocks; a `created` you give wins. Kairos reads it for weekly to yearly items only: one added after its turn this period starts with its next turn (see [Recurrence](#recurrence)).
- `sleep` (bool): Marks a block on a day template as sleep. **Changed 2026-11-19 (decision D5, `modules/scheduler/sleep_blocks.py`):** only a block (a timeblock, or a node with no type) on a day template can be sleep. `sleep: true`, category `sleep` or a `sleep` tag marks it (Life Setup and the Sleep Settings widget write these), with or without `reschedule: never`. On a habit, routine, microroutine or task these marks and the name change nothing: it is planned like any other item (a "Bedtime Routine" and the Sleep Settings wind-down pack are planned). A day template with no marked block falls back to a fixed timeblock whose name contains "sleep"; the plan records it (`schedule.sleep_blocks.by_name`) and Home says so. (Before: any anchor counted when its category or tag was `sleep` or its name contained "sleep" or "bedtime", and a sleep block without `reschedule: never` did not count.) A sleep block sets where the plan ends; see [Bedtime: where the plan ends](#bedtime-where-the-plan-ends).

### Lengths Kairos assumes

Decided 2026-11-18 (D1). Full rule, tests and verification: `docs/scheduling/item_lengths.md`.

- An item's own length always wins; a block with a start and an end time is as long as that span.
- A **task or habit** with no length (or `duration: 0`, which `new` writes) is planned for `default_duration_minutes` from `user/settings/scheduling_settings.yml`, 30 minutes when not set.
- A **routine, subroutine or microroutine** with no length of its own is planned as one block for the total of its steps' lengths (steps without a length count 0; nested routines add up). If none of its steps has a length, the routine gets the default once. Its steps are covered by that block, so they are not planned a second time.
- Anchors, sleep blocks, windows and timeblocks are left alone.
- Every assumed length is listed in `schedule.assumed_lengths` (`source`: `default` or `steps`). Home tags blocks planned with the default **no length** and says why in their tooltip.

## How an item gets into a day (Kairos v2)

Kairos considers two sources of work:

1. **The chosen day template.** Every direct child of the day template is a candidate, except anchors (placed separately), windows, and `free`/`buffer` blocks.
2. **The item library** (`user/habits`, `user/tasks`, `user/routines`, `user/subroutines`, `user/microroutines`, `user/timeblocks`). An item from these folders is a candidate only if at least one of these is true:
   - its `frequency` puts it on the day (see [Recurrence](#recurrence));
   - it has a `due_date`;
   - it has a `deadline`;
   - a goal it serves is active, or a commitment that counts it is unmet (see [Goals and commitments](#goals-and-commitments));
   - (since 2026-12-07, issue 13) it is an **open task**: a task with no `frequency` that is not finished, paused or archived. It has no push of its own and comes after everything above, in free time and in windows: highest `priority` first, then the oldest `created` first.

   Any other item (a habit with no frequency that no goal or commitment asks for, a routine with no frequency) never reaches the plan, even if a window's tag filter would match it. Until 2026-12-07 this was true of undated tasks too, and `task_defaults.yml` gave every new task a due date of tomorrow to hide it; that default is gone.

Library items are always skipped when they are bad habits (`polarity: bad`), anchors (`reschedule: never`; issue 47), sleep blocks (since 2026-11-19 only a *block* marked as sleep, never a habit or routine), windows, or `free`/`buffer` blocks.

### Recurrence

Verified 2026-11-19 (`modules/scheduler/recurrence.py`). Full rule, decisions, tests and examples: `docs/scheduling/recurrence_design.md`.

- `frequency` (string or list), case-insensitive:
  - `daily`: on the plan every day. The day after a missed day it gets a small push (only once it has been done at least once before).
  - weekday names (`monday` ... `sunday`, written out), one or several as a list or a comma/slash string (`monday, thursday`): on those days only. A missed day is gone until next time, with no push.
  - `weekly`, `monthly`, `quarterly`, `yearly`: **once per period** (weeks run Monday to Sunday; calendar months, quarters and years). On the plan from its **turn** until it is done (or its lighter version is; the item's own `completion_dates` and the daily completion logs both count), then gone until the next period. A missed turn comes back every day until done, with a push that grows as the period runs out (on track, tightening, at risk, last chance), plus a little more when the previous period was missed too. A period that ends without it starts fresh: never a double portion.
  - anything else (`biweekly`, `every 2 days`, `weekdays`, `mon`): not understood, never planned; listed in `schedule.recurring.unrecognised` (issue 26). Since 2026-12-08 (`20be677`) Home names such items on the Habits, Routines and Tasks cards, and its capture box writes chosen days as full names ("On certain days…"). Every N days: proposed, not built (`docs/scheduling/recurrence_design.md`, "Proposed: every N days").
  - **Skip this week** (since 2026-11-20, decision D9): a weekly to yearly item skipped with `skip: period` (Home's "Skip this week" button, or `mark "<name>":skipped skip:period`) is handled for that period: not on the plan again before its next turn, no push, and not "missed last time" afterwards. It is not done: streaks, commitments and goals do not count it.
  - With several values, `daily` wins, then the first period word, then weekday names.
- `day` (string or number): the item's turn, for `weekly` items a weekday (`saturday` or `sat`), for `monthly` items a day of the month (`15`; a day the month does not have means its last day, so `31` is always the last day). Not read for quarterly and yearly items yet. **Without a usable `day`, Chronos spreads the item**: all items of the same period without a day, in name order, are spaced evenly over it (7 weekly chores: one a day; 6 monthly: the 3rd, 8th, 13th, 18th, 23rd, 28th), avoiding days that hold a picked day. The spread is worked out again on every plan; adding, removing or renaming an item in the middle of a period can move the others.
- `created` (see [General](#general-all-item-types)): a weekly to yearly item whose turn this period came before `created` starts with its next turn instead of counting as missed.
- Before 2026-11-19 (issue 10): `weekly` matched every day and `monthly`, `quarterly` and `yearly` none.

What happened is recorded in `schedule.recurring` (each once-per-period item's turn, where it came from, whether it is on the plan, its push and reason); Home shows the reason on the block ("Once a week: missed its day (Saturday), last chance this week.").

### Due dates

- `due_date` (YYYY-MM-DD): Brings the item into scope and adds urgency: overdue or today +20, tomorrow +10, within 3 days +5 (at the shipped weights in `scheduling_priorities.yml`).
- `deadline` (YYYY-MM-DD): Same, stronger: +25 / +12 / +6.

### Finished one-off items

An item with no `frequency` whose `status` is `completed`, `complete`, `done`, `cancelled`, `canceled`, `abandoned` or `dropped` is not brought back by its due date, deadline or goal. `mark "<name>":completed` and `complete task <name>` both write `status: completed` onto such items. To reopen one, set its `status` back to `pending`.

**Since 2026-12-07 (issue 53):** Done (`mark`, and Start day and `did` through the same function) closes only a **task or an appointment** without a `frequency` (`status: completed`); a habit, routine or timeblock without one gets its history instead (`completion_dates`, streaks). Every path that records a Done writes that history (issue 24).

**Streaks count turns** (since 2026-12-07, issue 30): `current_streak` and `longest_streak` count turns done in a row in the item's own rhythm: days for a daily item (and for one with no or an unknown `frequency`), weeks for `weekly`, months for `monthly`, quarters, years, and the listed days for `frequency: monday, thursday` (done a day late still counts for its turn). Done twice in one turn keeps the streak; a skipped or missed turn ends it. `current_streak` is written at a Done, so it still shows an old streak after one ends (issue 55). (Changed 2026-12-07, issue 55: readers now show `recurrence.live_streak`, 0 once the streak is broken; the file keeps the stored number until the next Done starts again at 1.) **Changed 2026-12-07, issue 63 (the pilot: "the slightly forgiving way"):** a skipped turn no longer ends a streak: a turn with a Skip logged (Home's Skip or "Skip this week", the check-in, "Missed today") and no Done neither adds to nor breaks it; a turn with nothing logged, or "missed", still ends it. `skip_breaks_streak: true` in `scheduling_settings.yml` is the strict way. Home's Today list has **Did it** on a row skipped earlier today. **Changed 2026-12-08, issue 64 (the pilot):** a daily item, or one on listed weekdays, gets one **free day**: a day with nothing done and no Skip (the app not opened, or "missed") neither adds to nor breaks its streak, at most one in any 7 days, so two empty days in a row end it; weekly to yearly items get no free turn (`streak_free_day: false` turns it off). The streak is counted from `completion_dates` (`recurrence.streak_at`), so a day logged later (the check-in's Day picker, up to 7 days back) mends it; a hand-set `current_streak` holds while no break follows it. `docs/scheduling/recurrence_design.md`, "Streaks".

**Points** for a completion are given once per item per day (since 2026-12-07, issue 4), by every path that records a Done; the ledger (`user/Rewards/points.yml`) notes the day they are for (`for`). A milestone gives its points once, also when completed by hand (issue 44).

**A routine on today's plan holds its steps** (since 2026-12-07, issue 51): its steps (from its file, nested routines too) are not planned on their own while it is on the plan, whether it comes from the day template or the library.

An unmet commitment can still bring a finished one-off back, because commitment targets are meant to repeat. Recurring items (with a `frequency`) are never hidden by their `status`. The decision log lists what was left out under `finished_one_offs_skipped`.

### Skipped today

An item marked skipped today is not handed back by `today reschedule` for the rest of the day.

## Day templates

- `days` (list or string): Weekday names the template is eligible for (`[monday, tuesday]`). A template with no `days`, or with `days: []`, is eligible every day (`days: []` matched no day before 2026-11-19). The Day Builder has no Days field yet: type it in the Extra box.
- `days` on a block inside the template (since 2026-12-08, issue 67): the block is part of the day only on those weekdays (Life Setup writes them: Work Monday to Friday). No `days`, `days: []`, or values that are not weekdays (full names or their first three letters, any case): every day. The template's own `days` decide whether it is chosen; a block's own `days` decide whether the block is in it today. Days a block inherits from its template do not matter here (only the block's own). The blocks left out today are listed in `schedule.day_template_blocks_not_today`.
- `status_requirements` (map): See [Status](#status). On a day template it makes the template a closer or worse match for today.
- `children` (list): The template's structure. `sequence` at the root of a template is also read for ordering. Kairos v2 does not expand `items`.

How the template is chosen:

1. Templates eligible for the weekday are collected from `user/days/`.
2. They are ranked by: the `prioritize:` preferences passed to `today`, then closest status match, then most matched status dimensions, then (since 2026-11-19, D6) a template whose `days` names today before one without, then **name**.
3. The first wins, so with several general templates and no status requirements, the alphabetically first one is used. `template:<name>` on the command line forces one.
4. Since 2026-11-19 the plan says why: `schedule.day_template_choice` (`name`, `reason`: chosen / only / preference / status / weekday / name / none, `why` in words), shown on Home's Today card ("Day template: Weekend (it is set for Saturdays).").

### Inheritance

A template child takes these properties from its parent template unless it sets its own: `category`, `theme`, `status_requirements`, `priority`, `priority_property`, `happiness`, `planet`, `days`, `tags`, `window`, `filters`. The item file the child points at can override the parent, and the child node in the template can override both.

## Fixed times, anchors, windows

### Times

- `start_time` / `end_time` (HH:MM): The fields Kairos places by.
- `late_window` (since 2026-12-07, issue 14): how long after its slot has ended an item still comes back when the rest of today is planned (`"1h"`, `"90m"`, `90`, `0` / `"never"`, `"always"`). Default `missed_slot_window_minutes` in `scheduling_settings.yml`, else 180 minutes. After that the item is "missed": not planned, listed on Home with Done and Skip. On the item or on its day-template block. `docs/scheduling/missed_slots.md`.
- `ideal_start_time` / `ideal_end_time`, `start` / `end`: Accepted as fallbacks when `start_time` / `end_time` are missing; the Day Builder and Routine Builder write `ideal_*`. An explicit `start_time` / `end_time` always wins.

**`when` (since 2026-11-20, decision D8):** a clock time (`when: "21:00"`, the same as `start_time`) or a part of the day: `morning` (from waking up, the end of the day's sleep block, to 12:00), `afternoon` (12:00-17:00), `evening` (17:00 to bedtime), `before bed` (the last two hours before bedtime; placed as late as possible). A wish like a clock time: kept when its part has a free stretch, else planned like any item, and Home says why. `modules/scheduler/day_parts.py`. **Since 2026-12-07 (issue 61, the pilot: "if i have only 10 minutes to stretch then so be it"):** when its part has free time but no stretch as long as the item, it takes the longest free stretch of its part, shortened, if that is at least `part_of_day_shortest_minutes` (`scheduling_settings.yml`, default 5; 0 = never); Home: "Stretch is 10 min today, not 15, so it fits in the morning." A clock time is never shortened. `docs/scheduling/missed_slots.md`, "A part of the day with too little room". Home's capture box and the Routine Builder write it.

**An item's own time (since 2026-11-19, decision D7): a wish.** A habit, routine, task or chore in your library (not on the day template) with `start_time` (or `ideal_start_time` / `start`) is planned at that time when its whole length is free (no anchor, timed block, window or earlier wish there), the time has not passed, and it ends before bedtime. Otherwise it is planned like any item, in free time. Every such item is listed in `schedule.wished_times` (`placed`, `why`); Home says when one moved. It only applies on days the item is on the plan anyway (its frequency, due date, goal, commitment). Fixed items in the library (`reschedule: never`) are still not planned at all (issue 47).

A template node with a start and an end (or a start and a duration) that is not an anchor, window, free or buffer block is placed as a **fixed-time block** at that time. On a day that falls short of its `status_requirements` (on the node or on the item it points at), the same scale-down rule as for flexible items applies, keeping the start time: the lighter version takes the slot for its own length, or the slot is kept (within grace, urgent, important) or freed so other work can use the time. See [Status](#status).

### Anchors

- `reschedule: never`: The only rule that makes something a hard anchor in Kairos v2. `reschedule: false` does not. Anchors are placed first and are never moved, trimmed or cut. Kairos v2 does not check authored anchors against each other, so keep them from overlapping; a hard injection that overlaps an anchor is rejected unless it is forced.

Anchors come only from the chosen day template (at any depth under `children`) and from hard injections. A library item marked `reschedule: never` that is not in the day template is not scheduled at all. `anchor "<name>" scope:item` writes exactly this onto the item file, so only use it on items that are in your day template.

**Changed 2026-12-07 (issues 17, 47):** two more sources of anchors, for the day being planned: **appointments** (`user/appointments`: `date`, `time` or `start_time`, `duration` in minutes or `end_time`; Home's capture box and the Clock widget write `date`, `time`, `duration`) on their `date`, and **fixed library items** (`reschedule: never` with a `start_time`) on their `date` / `due_date`, on the days their daily or weekday `frequency` names, or on their weekly / monthly `day:`. The paragraph above holds for a fixed item that is not on that day. Cancelled, done and paused ones are left out; overlaps are kept and reported on Home; an appointment without a time is reported, not placed. Recorded in `schedule.anchor_skeleton.library_anchors`. Details: `docs/scheduling/appointments_and_what_did_not_fit.md`.

**What did not fit** (since 2026-12-07, issues 33, 34): `schedule.not_placed` lists every item Kairos meant to plan but could not place (`reason`: `too_long` / `no_room`; `open_task_only`), and Home's Today card says it.

### Bedtime: where the plan ends

Verified 2026-11-18 (`model_day_budget`, `_resolve_next_bedtime`). Full rule, decisions and tests: `docs/scheduling/sleep_after_midnight.md`.

Sleep anchors (the day template's sleep blocks, see `sleep` above; until 2026-11-19 only `reschedule: never` nodes, issue 46) are not placed as blocks. Their `start_time` is the bedtime, and flexible work is planned only up to the next bedtime:

- A sleep anchor starting at **12:00 or later** is a bedtime today (`23:30` ends the plan at 23:30).
- A sleep anchor starting **between 00:00 and 11:59** is a bedtime **after midnight**. It ends the day *before* it, so the plan runs to **23:59** and nothing is placed past the end of the calendar day. Only after midnight, while it is still ahead (00:30 with a `02:00` bedtime), does the plan run up to it.
- With several sleep anchors, the soonest upcoming bedtime wins. Other sleep anchors (naps) are not kept free of work, and a nap at 14:00 ends the day at 14:00 (known issue 8 in `docs/ISSUES_AND_NEXT_STEPS.md`).
- **No sleep anchor**: the plan runs to 23:59 (before 2026-11-18 it stopped at 16:00, 24 hours minus the target sleep).
- After "go back to sleep" or "Shift today later" in the sleep prompt, the plan starts when the sleep block ends.

`schedule.day_budget` records where the plan stops (`sleep_boundary_time`, `sleep_boundary_source`: `sleep_anchor`, `sleep_anchor_after_midnight` or `no_sleep_anchor`) and the real bedtime (`bedtime_time`, `bedtime_day`: `today` / `tomorrow`, `bedtime_anchor`).

### Windows

A window is a template node that Kairos fills with the best-ranked matching candidates.

- `window: true`
- `start` / `end` (HH:MM), or `start_time` / `end_time`, or `ideal_start_time` / `ideal_end_time`.
- `filters` (map): Only two keys are honored:
  - `tags`: a candidate must share at least one tag.
  - `category`: a candidate's category must match exactly.

  Other filter keys (type, priority, custom properties) are not applied.
- `category` on the window itself (without a filter) is a soft preference: matching items score higher but others can still fill it.

### Gaps and breathing room

Verified 2026-11-18; light days 2026-12-07. Full rule and decisions: `docs/scheduling/gaps_and_breathing_room.md`.

- Flexible work fills the free gaps between fixed blocks, highest score first, earliest gap first. Urgent work (due today, deadline, a strong goal or commitment push, added by hand) opens a helper window in the **earliest gap it fits in**. `scheduling_settings.yml` `runtime_helper_windows.minimum_gap_minutes` can demand a bigger gap; the default is any gap that fits (it was 30 minutes).
- **Breathing room**: `buffer_settings.yml` `global_dynamic_buffer` (`buffer_duration_minutes`, `buffer_interval_minutes`, shipped 5 and 5). Kairos leaves that margin after a fixed block, between items once the interval of work has run, and before the next fixed block, but only where the stretch has spare time. It never changes which items are planned. The margin before a fixed block wins when there is room for only one. With no `global_dynamic_buffer` section it is off. `template_buffers` are not applied.

- **Light days** (decision D3, 2026-12-07): `scheduling_settings.yml` `light_day_layout`. `packed` (the default without the setting): back to back from now. `balanced` (shipped): the first item starts now, the spare time of each free stretch is shared out between items, at most `light_day_max_gap_minutes` (30, breathing room included) between two, the rest free at the end. `spread`: the whole stretch shared evenly. Like breathing room, it never changes which items are planned.

### Timeblocks

- `type: timeblock`
- `subtype`: Only `free` and `buffer` have scheduler meaning (the same words as tags work too). A `free` block is intentionally open time; a `buffer` block absorbs overflow. Other subtypes (`category`, `break`) are treated as ordinary blocks. A `break` with a fixed time keeps its time, and the timer (`start day`) runs it as a break, like a buffer: no completion prompt, no points (since 2026-11-18; before, it was run as work).
- `duration`: Total block time.

## Status

- `status_requirements` (map): Status dimension to an allowed value or list of values, for example `{energy: [high, medium], health: good}`. Dimensions and their value order come from `user/settings/status_settings.yml` and `user/settings/<dimension>_settings.yml`.

- `status_grace` (number, optional): Steps this item may fall short on any dimension before it can be left out. Overrides the dimension's `Grace`. `0` = strict, larger = more forgiving.

Each dimension's values are ordered by the `value` number in its settings file, 1 = best (Energy: High 1, Medium 2, Low 3, Exhausted 4). The importance of each dimension is its `Rank` in `status_settings.yml` (1 = most important); a row may also set `Grace: <steps>` (default 1). `place` is skipped, and unknown dimensions or values are ignored. Keys and values are case-insensitive.

### On an item: one-way fit and scale-down

For an item, only being **worse** than it needs counts; being better than needed is never a mismatch. For each dimension it names, Kairos counts how many steps today is below the worst value it accepts. Then:

1. **Nothing short**: scheduled.
2. **Short, and a lighter version exists** (`mini_of` / `mini_variant`, not more demanding than the full one): the lighter version is scheduled instead, even if it is short too. It keeps the goal and commitment pressure.
3. **Short, no lighter version, within grace** on every dimension (default: one step): scheduled.
4. **Further short**:
   - **urgent** (due date or deadline today or overdue, or a commitment at "last chance" / "behind"): scheduled;
   - else **importance vs strain**: scheduled if importance >= strain - 0.1, otherwise **saved for a better day** (left out today, recorded with the reasons).

Strain = sum over dimensions of (steps short - grace) x dimension weight, where the top-ranked dimension weighs 1.0 and the rest fall by rank (shipped: Health 1.0, Energy 0.71, Focus 0.43). Importance = the strongest of the item's commitment pressure, goal pressure and own `priority` (critical 1.0, high 0.7, medium 0.4), each times its weight in `scheduling_priorities.yml` / 5 (Commitment Pressure, Goal Alignment, Priority Property).

Fixed slots in the day template follow the same rule at their own time (see [Fixed times](#fixed-times-anchors-windows)). Items added by hand (`today inject "<name>"`, which is what Home's **Add back** button runs) and anchors are never removed by status; a fixed slot added back keeps its own time. Home lists what was saved under "Saved for a better day". What happened is in `schedule.status_scale_down` (`swapped`, `kept` with the reason, `saved` with strain and importance). Full design, worked examples and decisions: `docs/scheduling/status_scale_down_design.md`.

The same one-way distance also sets what is cut first when the day overflows (a poor fit is easier to sacrifice) and ranks `inject:next`.

### On a day template

Template choice keeps the **two-way closest match** (see "How the template is chosen"), so a "Sick Day" template does not also win on a healthy day.

Legacy top-level status keys (for example `energy: high` directly on an item) are not read by Kairos v2; use `status_requirements`.

## Trimming and cutting

When the day overflows, Kairos only shortens or removes items that allow it. Everything else is protected by default.

- `trim: allow` together with `max_trim_percent: <0-100>`: The item may be shortened by up to that share, never below a minimum length. `trim: allow` with no `max_trim_percent` is treated as not trimmable.
- `cut: allow`: The item may be removed entirely.

Order of relief:

1. Items that did not fit are swapped for a shorter authored lighter version (`mini_of`), if one exists.
2. Trims, least important first.
3. Cuts, least important first.
4. Whatever still does not fit is reported, not forced in.

"Least important" is the lowest keep-score: category, priority, happiness, urgency, goal and commitment pressure, and status fit (a poor fit lowers it). Trimming and cutting can be switched off per run (`repair_trim`, `repair_cut` in the Today widget).

## Goals and commitments

Full detail and the numbers: `docs/scheduling/direction_goals_commitments.md`.

- `milestone` (string, on a task; since 2026-12-07, D10): the milestone a Goal Planning key step belongs to. Informational: the milestone's checklist (`criteria.checklist.items`) is what counts it.
- On a milestone (since 2026-12-07, D10): `metric` is the success signal as a note (Goal Planning wrote it into `criteria` before, where nothing could count it); `criteria: {checklist: {items: [{type: task, name: ...}], require: all}}` is written by Goal Planning from the ticked key steps; `key_step_tasks_off` (in the goal's own milestone list) remembers unticked steps. **One step at a time** (D12): only the first unfinished task of the checklist gets the goal's push; the later ones are planned as open tasks when the day has room. **Changed 2026-12-07, issue 62 (the pilot):** the later ones are **not planned** until the step before them is done, unless they have a reason of their own (a due date, deadline, frequency or commitment); Home lists them ("A1 level: Book the A1 test and Learn 500 words wait until the step before them is done."). `goal_later_steps: free_time` in `scheduling_settings.yml` brings back the D12 way. `docs/scheduling/direction_goals_commitments.md`, "Only the next step is planned".
- **A finished routine counts its steps** (since 2026-12-07, D11, `utilities/routine_steps.py`): Done on a routine writes a completion-log entry with `via: <routine>` for each step and the step's history; a step done on its own that day is not counted again; Skip on the routine skips its steps for that day.
- `goal` (string, on a task or habit): The goal this item serves. Also read: a goal's `supporting_habits`, a milestone's `criteria` / `links`, and a task's `project` when that project has a `goal`.
- On a goal: `target_date`, `priority`, `status` (completed, archived, cancelled and on-hold goals push nothing).
- On a commitment: `rule: {kind: frequency, times: N, period: day|week|month|quarter|year}` and `targets: [{type: habit, name: ...}]` (quarter and year since 2026-11-19; periods come from the shared helper `modules/scheduler/periods.py`). "Never" commitments are not scheduled.
- `spread_out` (boolean, on a commitment; since 2026-12-08, issue 74; Home's "Spread out" tick box): the day after one of its targets was done, the commitment rests (state `resting`, no push) while the period has a day to spare; it is back the day after. Not for `period: day`. Without it, as before.
- `mini_of` (string, on the lighter item) or `mini_variant` (string, on the full item): Links a full item to a lighter version. The lighter one is used on days the full one's `status_requirements` do not fit, and when the full one does not fit in the day (if the lighter one is shorter). It inherits the goal and commitment pressure and counts toward the commitment. Since 2026-12-08 (`20be677`): it also counts for the full item's **streak** and adds to it (issue 68; `recurrence.streak_at`); a lighter version typed on Home gets no `frequency` of its own (issue 69), so it is only ever planned in place of the full one; and the Status Mapping wizard links one to an item that already exists by writing `mini_of` on the lighter item (issue 71).

## Scoring inputs

- `happiness` (string or list): Keys from `user/settings/map_of_happiness.yml`; the best-ranked one adds to the score.
- `category`, `priority`, `due_date`, `deadline`, goal and commitment pressure: see above.
- Recurring pressure (since 2026-11-19): a weekly to yearly item on the plan gets `24 x level` points (on track 4.8 to last chance 24), a daily item missed yesterday 4.8, times the Recurring Pressure weight / 5. It also counts as importance on a tough day (status scale-down), never as urgency.
- The weight of each factor is set in `user/settings/scheduling_priorities.yml`. (`today ... prioritize:key=value` only steers which day template is chosen; it does not change these weights.)

## Not read by Kairos v2

These are still written by some builders and wizards, and were used by the archived v1 scheduler, whose code in `commands/today.py` is unreachable. Kairos v2 ignores them.

| Property | Written by | Notes |
| --- | --- | --- |
| `essential` | Life Setup wizard, Sleep Settings widget, `template` command | Only read by the sleep-conflict check (`sleep_gate.py`), where it marks a sleep block as fixed. Not used to protect items from cuts; use the defaults above (everything is protected unless `cut: allow`). |
| `flexible` | Template Builder, Life Setup, Sleep Settings | No effect. |
| `absorbable` | Life Setup, Sleep Settings | Recorded on free/buffer blocks; no effect on placement. |
| `depends_on` | Template Builder | Kairos v2 has no dependency ordering. |
| `variants` | | Use `mini_of` / `mini_variant` instead. |
| `auto_inject` | | Use a manual injection, or `inject:next`. |
| `reschedule_policy` | | No effect. |
| `environment` | | Deferred in v2. |

## Notes

- Defaults can be set per item type in `user/settings/<type>_defaults.yml`.
- Project and goal planning fields like `state`, `stage`, `priority` and `target_date` are supported in dashboard planning views. `stage` is free text.
