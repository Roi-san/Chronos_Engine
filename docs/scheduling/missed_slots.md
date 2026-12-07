# A missed fixed-time item (issue 14, decision D4)

Decided by the pilot 2026-12-07 ("Late window, then 'missed'", the recommended option of four: never comes back / late window then missed / always comes back / a fixed cut-off at 12:00). Built the same evening (about 19:00 to 19:15). Status: built and checked, committed as `ba61d6e` (19:17) and pushed.

## The problem

When you plan the rest of today ("Plan my day" / "Re-plan from now" run `today reschedule`, which plans from now), an item whose time had already passed went into the next free gap. Measured on a pilot-like day (sleep 00:00-08:30) planned at 15:00: a 10:30 Morning Routine at **15:10**, a habit with its own time 10:45 at 15:50, a "when: morning" habit at 15:40. Two side effects: a plain time block of the template (Lunch) and a template habit without a length of its own showed on Home as "Didn't fit today", although their time had simply passed.

## The rule

An item's **slot** is a timed block of the day template, an item's own clock time (`start_time`, or `when: "21:00"`), or its part of the day (`when: morning` and so on; the slot ends where the part ends, `day_parts.py`).

When the rest of today is planned after a slot has ended:

| What | Now |
| --- | --- |
| A plain time block of the template (types `timeblock`, `anchor`, `buffer`, `break`, `free`, `sleep`, or category sleep: Lunch, Work) | It is time, not a to-do: it simply goes. Not "missed", not "didn't fit". |
| An item, within its late window after the slot ended | Comes back as before (the next free time). A template block without a length of its own keeps its slot's length. |
| An item, past its late window | **Missed**: not planned; recorded in `schedule.missed`; Home lists it under **Missed today** with Done and Skip. A missed routine takes its steps with it (they are not planned one by one). |

**The late window:** `late_window` on the template block or the item (`"1h"`, `"90m"`, `90`, `0` / `"never"`: never comes back, `"always"`: no limit), else `missed_slot_window_minutes` in `user/settings/scheduling_settings.yml`, else **180 minutes**.

Not affected: a whole-day plan (not "from now"), something done or skipped today, anchors and appointments (fixed, never moved), and slots still running (they start now, as before).

**Home:** "Missed today" card under Today: "Morning Routine · 10:30 – 11:00 [Done] [Skip] Its time (10:30 – 11:00) passed more than 3h ago, so Chronos did not move it to later. Done if you did it anyway, Skip if not." Done and Skip run `did "<name>" start_time:<slot start> end_time:<slot end> type:<type> status:completed|skipped`, so the day's log, the item's history, points and follow-ups are written as for a planned block, and Today shows it as done at its slot. A part of the day is logged at the end of its part (for example 11:50-12:00 for a 10-minute morning item). The card is gone once the item is done or skipped. The "was meant for 10:45, but ..., so Chronos planned it in free time instead" note is not shown for a missed item (it was not planned).

**`did`:** for a block not on the plan, it now takes the item's `type` from the call, so it writes the item's history and runs the follow-ups (before, only the day's log). The Yesterday check-in benefits too.

## A part of the day with too little room (issue 61, 2026-12-07)

Found in the lived week (`docs/scheduling/lived_week.md`): at 11:20 the morning had 10 minutes left, so a 15-minute `when: morning` Stretch was planned in the next free time, 22:47. Its part had not passed, so this rule (D4) did not apply, and D7 / D8 (a part is a wish; when it cannot be kept, free time) put it at night. Recommended to the pilot: a late window like D4. **The pilot chose differently:** "if i have only 10 minutes to stretch then so be it. then i wont do 15 but only 10. thats way better than just skipping my morning stretch ... if its in my morning routine than i much rather do that in the morning".

**The rule as built (`161c50d`, `kairos_v2._place_wished_times`):** an item with a part of the day whose part still has free time, but no free stretch as long as the item, takes the **longest free stretch of its part, shortened to fit**, when that stretch is at least `part_of_day_shortest_minutes` (`scheduling_settings.yml`, default **5**; `0` = never shorten). Of two equally long stretches, the one its part prefers (the first; for "before bed" the last). The plan's `wished_times` row says `shortened_from` (its length) and `minutes` (today's); Home's plan note: "Stretch is 10 min today, not 15, so it fits in the morning."

| The item's part | Now |
| --- | --- |
| Has a free stretch as long as the item | As before: the first one (before bed: the last). |
| Has a free stretch of at least 5 minutes, none long enough | **Shortened** to the longest one. |
| Has less than 5 minutes free in one stretch, or none | As before (D7, D8): planned in free time elsewhere; Home says why. |
| Has passed | This rule (D4): back within its late window, then "Missed today". |

"Morning things" are every item with a part of the day (the "When" Home's capture box writes), not only morning ones: an evening Read is shortened to fit the evening the same way. A clock time (`when: "21:00"`, `start_time`) is never shortened: it is a time, not a part. A routine on the day template has a clock slot and follows D4.

Tests: `tests/test_part_of_day_fit.py` (9; 4 failed before). In the lived week's second run: Friday 11:20, Stretch 11:20-11:30.

## Time blocks in the Yesterday check-in (issue 59, 2026-12-07)

The same idea as "a plain time block simply goes" above, now also for the check-in: it no longer auto-marks a time block "missed" (the log said `work: missed`, `Lunch: missed` every day), it folds time blocks into "Time blocks (N): not logged unless you change one", and Home shows no "not marked" on a past time block. Same list of time kinds (`kairos_v2.TIME_BLOCK_TYPES`). Built in `161c50d`; `tests/test_time_blocks_are_time.py`.

## Where in the code

- `modules/scheduler/kairos_v2.py`: `MISSED_SLOT_DEFAULT_WINDOW_MINUTES`, `TIME_BLOCK_TYPES`; `populate_day_and_windows` keeps the template's timed blocks before the "from now" clip and calls `_set_aside_missed_slots` after `_place_wished_times`; missed names join the "closed today" names so a missed routine covers its steps (`_identities_covered_by_structure`); `_late_window_minutes`; `_place_wished_times` records `passed_end_minutes` for a passed wish; candidates carry `late_window`.
- `utilities/dashboard/home_api.py`: `missed_rows`, `out["missed"]`; `plan_notes` skips missed wishes.
- `utilities/dashboard/views/home/index.js`: `renderMissed`, `logMissed`.
- `commands/did.py`: `type` for a block not on the plan.

## Tests and checks

`tests/test_missed_slots.py`, 17 tests, written before the code: **11 failed, 6 passed** (the 6 were controls: comes back within the window, a whole-day plan, done today, "always", the setting's other side, the item file's `late_window`). After: 17 passed. Full suite **702 passed, 0 failed** (with #55, #7 and the two server fixes). Plan dumps (`rich_dump`, `status_week`, `status_matrix`, `fixed_week`, `plan_dump`, `chores_month`): identical before and after (they plan whole days). Headless Chrome, `scripts/regression/missed_and_streak_check.js`, on a pilot-like export at 19:12: Morning Routine (10:30-11:00, late until 14:00) not planned, on Home under Missed today; Done: "Done: Morning Routine", the entry in the day's log, the card gone.

## Build log

- ~19:01 Probe (`scratchpad/missed_probe.py`): reproduced 15:10 / 15:40 / 15:50; a template-only routine is a candidate too (`template_membership`), so one filter on the candidates covers every case; Lunch and a length-less Gym showed as "didn't fit".
- ~19:03 Tests written, 11 failed. Built the filter in `populate_day_and_windows`; the 14 Kairos tests passed at once; then `did`'s type and Home.
- 19:05 Full suite 694 passed; dumps identical.
