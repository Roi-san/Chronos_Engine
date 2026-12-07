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
