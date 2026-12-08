# A week lived in a copy of the pilot's setup (stress test)

Status (branch `usable-chronos`, 2026-12-07 19:20-19:45): **run once; two bugs fixed (#58, #60; `8967174`), three open questions for the pilot (#61, #62, #63), one proposal (#59).** **Update 2026-12-07 22:03 (`161c50d`): the pilot answered all four and they are built (#59 and #62 as recommended, #63 the forgiving way plus "Did it", #61 their own way: shorter but in its part); the week was run a second time on the result, with a new day `d8`. See "Decided and built" below.** Step 2 of the path to 8/10 (`docs/NEXT_SESSION.md`). The pilot's words: "make a stress test i guess for the live week challenge".

The stress test lives in `scripts/regression/lived_week/` (driver, disk reader, fake clock, and how to run it). It can be run again after any change to the daily loop.

## How it was run

- **A throwaway export** of `6741468` (D3 built) in the scratchpad, with a copy of the pilot's real day template (`life_skeleton.yml`: Core Sleep moved from 02:00 to **00:00**-10:30, as the pilot decided for issue 9; Breakfast 11:00, exercise 11:30, work 12:00-15:00, Lunch 15:00, work 18:00-21:00, Dinner 21:00), their three real tasks (due 2026-12-01 and 2026-12-11, no length) and their settings (tracked, so in the export; `light_day_layout: balanced`). The repository's `user/` folder was only read.
- **A fake clock**: the dashboard server ran with `fakeclock/sitecustomize.py`, so every `datetime.now()` / `date.today()` in Chronos was the simulated time; the browser used Playwright's `page.clock`. One server ran through the whole week (it crossed four midnights), restarted once on Saturday to load the #58 fix.
- **Headless Chrome on Home**, the way the pilot uses it: the capture box, Plan my day, Right now's Done / Skip / Skip this week, "Missed today", the Yesterday check-in, Goal Planning for the goal. Each simulated day also printed what was on disk, not only the screen (issue 23's lesson).
- **The week:** Monday 14 to Sunday 20 December 2026. The table in `scripts/regression/lived_week/README.md` lists what was done each day.

## What worked

Checked on disk each day:

- **Capture**: five habits with how often and when, a commitment, a task, an appointment and a goal through Goal Planning (three key steps became tasks) were all written as typed. No page errors all week.
- **Planning**: the appointment on Wednesday stayed at 16:30 on a late start; the overdue tasks went into a due window; items without a length were planned for 30 minutes and tagged "no length"; balanced light days (D3) spread the evening (21:35, 22:22, 23:09, 23:44).
- **Missed slots (D4)**: on Wednesday at 15:40 and on Sunday at 23:30, the morning Stretch was not moved to the afternoon but listed under "Missed today"; Done there wrote the day's log and the habit's history.
- **Recurring and commitments**: the weekly habit (no day given) had its turn on Thursday, the day the app was not opened, and was still on the plan Friday and Saturday ("at risk" on Saturday) until done. "Run 3 times a week" brought Run in on Monday, Tuesday and Friday, and not on Saturday once the 3 were done.
- **One record of Done**: Home's Done, the check-in and "Missed today" all wrote the day's log, the item's `completion_dates` and streak, and points once per item per day (169 points in 22 ledger entries by Saturday night). Changing Monday's Read from "skipped" to done in Tuesday's check-in wrote Monday into Read's history.
- **Streaks (#55)**: a broken streak showed 0 on the Habit Tracker the next morning (Journal on Wednesday, Read and Run on Friday after the unopened Thursday), and started again at 1.
- **The check-in (#7)**: it opened by itself when yesterday had open items (Tuesday, Wednesday, Saturday, Monday 00:20), not on Friday (Thursday had no plan) and not on Sunday (Saturday was all done).

## Findings

| # | What | Status |
| --- | --- | --- |
| 58 | **Done on an appointment never closed it.** The plan wrote an appointment (and any fixed library item) as a `timeblock`, so Done found no appointment file and only logged the day. On Friday, "Due soon" still listed Wednesday's dentist as "overdue by 2d", and the check-in would not have counted it as something to log. | **Fixed** (below). |
| 59 | **Fixed time blocks look like undone work.** On Home, every past fixed block (work, Lunch, Dinner, exercise) is tagged "not marked"; the check-in lists them as "auto-missed" and the day's log records `work: missed`, `Lunch: missed` every day. The check-in rule from #7 already treats time blocks as time, not to-dos. | **Proposal, for the pilot.** Decided ("agree") and built, `161c50d`. |
| 60 | **Home said two opposite things about one item.** At 23:30: "Read was meant for the evening, but there was no free time in the evening, so Chronos planned it in free time instead." and then "Too long for any free time today (the longest free stretch is 14m): Read (30m)." Read was not planned. | **Fixed** (below). |
| 61 | **A morning item planned at night.** On Friday at 11:20 the morning had 10 minutes left, so the 15-minute "morning" Stretch went to the next free time: 22:47. That follows D7 (a part of the day is a wish; when it cannot be kept, free time) but not the spirit of D4 (a missed morning item comes back for 3 hours, then it is "missed"). | **Question for the pilot.** Decided: shorter, but in its part; built, `161c50d`. |
| 62 | **A goal's later key steps are planned before the first is done.** On Monday all three steps of "A1 level" were planned (Pick a course 17:30, Book the A1 test 22:22, Learn 500 words 23:09). D12 pushes only a milestone's next step, but the later ones are open tasks, and open tasks fill free time (#13). | **Question for the pilot.** Decided: only the next step; built, `161c50d`. |
| 63 | **A Skip breaks a streak.** Stretch done Monday to Wednesday, skipped Friday in the check-in, done Saturday: streak 1. With #30 a streak counts turns done in a row, and a Skip is not done. | **Question for the pilot.** Decided: a Skip neither adds nor breaks; built, `161c50d`. |

Also seen, not counted as problems: the "Due soon" popup opens right after the check-in closes and covers Home's buttons until closed; saving the check-in takes a few seconds; after midnight (bedtime 00:00) Home shows the new day as not planned and the check-in asks about the evening just ended (issue 9, postponed by the pilot).

## Fixes

### Issue 58: Done on an appointment closes it

`modules/scheduler/kairos_v2.py`, where the plan's blocks are built: an anchor that came from the library (`source_rule` `appointment` or `fixed_library_item`, issues 17 and 47) keeps its own type (`appointment`, `task`, `habit`). Without a type the runtime (`runtime._normalize_conceptual_node`) calls an anchor a `timeblock`, which stays so for the day template's fixed blocks. Now Done (`mark`) finds the appointment's file and closes it (a one-off, issue 53); a finished appointment is not planned again (as before), "Due soon" drops it, and the check-in counts an unmarked appointment as open.

- `tests/test_appointment_done.py`, 4 tests written first: **2 failed, 2 passed** (the controls: Done on an appointment row already closes it; the template's blocks stay `timeblock`). After: 4 passed.
- End to end in the lived week (`d6b`): Done on Right now's "Haircut" at 16:05 wrote `status: completed` to `user/appointments/haircut.yml`.
- Not changed: an appointment that passed without Done stays in "Due soon" as overdue. It is a reminder to mark it.

### Issue 60: a wish that was not planned does not claim free time

`utilities/dashboard/home_api.plan_notes`: when an item's time or part of the day could not be kept and the item is also in `schedule.not_placed`, the note ends at the reason ("Read was meant for the evening, but there was no free time in the evening."), and the not-placed note says what happened. Test: `tests/test_wished_time.py`, one new test, failed before.

### Checks

- Full suite in a fresh export: **718 passed, 0 failed** (713 + 5 new).
- The six regression dumps (`rich_dump`, `status_week`, `status_matrix`, `fixed_week`, `plan_dump`, `chores_month`): **identical** before and after.

## Questions for the pilot

Asked at 19:45; the answers and what was built are in "Decided and built" below.

1. **#59: fixed time blocks.** Recommended: Home shows a past fixed block without "not marked"; the check-in lists time blocks in a folded "Time blocks" section, and auto-miss leaves them unlogged, so the log has only what you did or did not do. The other way: keep them, if you want to log whether work or exercise happened (then exercise could become a habit with a fixed time, and work stays time).
2. **#61: a part-of-day item that does not fit its part.** Recommended: treat it like D4: it may go up to 3 hours after its part of the day ends (a morning item until 15:00), else it is "missed" and Home lists it. The other way: keep D7 as is (anywhere in free time, with a note).
3. **#62: a goal's later steps.** Recommended: plan only the next open step of a milestone; the later ones wait (shown in Goals), so the order you wrote is the order you get. The other way: let them fill free time as any open task (today's behaviour).
4. **#63: Skip and streaks.** Recommended, forgiving: a Skip neither adds to nor breaks a streak (the streak counts done turns and steps over skipped ones); only a turn with nothing logged breaks it. The other way: a Skip breaks it (today's behaviour).

## Decided and built (2026-12-07, `161c50d`)

The pilot's answers, in their words, and what was built. Every new rule has a setting in `user/settings/scheduling_settings.yml`, so any of them can be changed back without code.

| # | The pilot | Built | Setting |
| --- | --- | --- | --- |
| 59 | "agree" | The check-in's rows carry `time_block`; auto-miss leaves time blocks unlogged; the popup folds them into "Time blocks (N): not logged unless you change one" (log one by hand if it matters, for example exercise). Home: no "not marked" on a past time block. | none (time blocks are time) |
| 61 | "if i have only 10 minutes to stretch then so be it. then i wont do 15 but only 10. thats way better than just skipping my morning stretch ... if its in my morning routine than i much rather do that in the morning" | An item with a part of the day (`when: morning`, afternoon, evening, before bed) whose part has free time but no stretch long enough takes the longest free stretch of its part, shortened, if that is at least 5 minutes. Home: "Stretch is 10 min today, not 15, so it fits in the morning." Less than 5 minutes free in its part, or the part is full: as before, free time elsewhere with a note. Its part over: D4, "Missed today" after 3 hours. | `part_of_day_shortest_minutes: 5` (0 = never shorten) |
| 62 | "ill go with your recommendation but make sure you dscribe that everywhere in case we want ot change that" | Only a milestone's next open key step is planned; the later ones wait until the step before is done, unless they have a reason of their own (a due date, deadline, frequency, commitment). Home: "A1 level: Book the A1 test and Learn 500 words wait until the step before them is done." | `goal_later_steps: wait` (`free_time` = D12 as first built) |
| 63 | "lets go with the slightly forgicing way cause thats part of the philosophy ... if i truly skip smth then i mean so be it ... if i skip smth that i can do later today ... it shouldnt break the day streak cause i can still do it later" | A Skip (Home's Skip or "Skip this week", the check-in, "Missed today") neither adds to nor breaks a streak; a turn with nothing logged, or "missed", still breaks it. Home's Today list has **Did it** on a row skipped earlier today: it logs the item done for its slot, replacing the Skip. | `skip_breaks_streak: false` (`true` = a Skip breaks it) |

How "morning things" are told apart (the pilot's question for #61): by the item's "When" (the `when` field; Home's capture box writes it). Every item with a part of the day gets the rule, not only morning ones, so an evening Read is shortened to fit the evening the same way. A routine placed on the day template has a clock time, not a part: when its slot passes it follows D4 (back within 3 hours, then "Missed today").

What the forgiving streak does not forgive: a day with nothing logged. In this week Thursday had nothing (the app was not opened), so Stretch still restarted at 1 on Saturday even with the new rule; the Yesterday check-in only covers yesterday. Whether a day the app was not opened should count as skipped is a separate question, now in the tracker as #64. (Decided and built 2026-12-08, `52a21f9`: one free day, and days can be logged up to 7 days back; see "Issue 64" at the end.)

### The second run

The same seven days, on `161c50d` (a fresh export of the working tree, the same template and tasks), plus `d8` (Monday 21, 10:40: Skip the first item, re-plan, then Did it on its row). No page errors.

- **#59**: past work, Lunch, Dinner and exercise show no tag; none of the seven days' logs holds a time block (before: `work`, `Lunch`, `Dinner`, `exercise` as missed every day); the check-in shows the folded "Time blocks (5)" section.
- **#61**: Friday 11:20, "Stretch is 10 min today, not 15, so it fits in the morning.", planned 11:20-11:30 (22:47 in the first run). Sunday 23:30: "Read is 14 min today, not 30, so it fits in the evening." (23:30-23:44, before Journal; in the first run Read was not planned).
- **#62**: Monday to Saturday only "Pick a course" was planned, with the note about the two waiting steps; after it was done on Saturday, Sunday's plan had "Book the A1 test" (too long for Sunday's last half hour) and "Learn 500 words waits until the step before it is done."
- **#63**: Saturday: Stretch 1 (Thursday had nothing logged, see above); `d8`: Skip on Stretch, re-plan, the row shows "Skipped" and **Did it**; Did it: "Done: Stretch", the log says completed, `completion_dates` has 2026-12-21.
- Everything that held in the first run held again (capture, the appointment lock and #58, D3, D4, recurring, commitments, points, live streaks, the check-in rule).

Checks: full suite **754 passed, 0 failed** (718 + 36 new; 25 of the new failed before the change); the six regression dumps identical; docs drift check passed.

## Issue 64: a day not opened, and logging it later (2026-12-08, `52a21f9`)

The pilot's answer: a day with nothing logged "shouldnt be penalised that much. i should have the option to backlog check in things. but if i skip 2 or more days ... the streak should go to 0". Built: one free day for a daily item (or one on listed weekdays), at most one in any 7 days; weekly items get none; streaks counted from the history; the Yesterday check-in can be opened for any of the last 7 days (`docs/scheduling/recurrence_design.md`, "One free day").

### The third run

The same week on `52a21f9` (a fresh export of the working tree, the same template and tasks), plus a new day `d9` (Monday 21, 11:30: the check-in opened by hand, Thursday 17 picked, Stretch logged as done there). No page errors on any day.

- **Saturday**: Stretch 4 (done Monday to Wednesday, Thursday not opened = the free day, Friday skipped, Saturday done). In the first two runs: 1.
- **Read and Run on Friday**: 1. Read and Run were not done Wednesday or Thursday: two empty days end a streak.
- **Monday (`d8`)**: Stretch 1. Sunday was empty, 3 days after Thursday's free day: one free day in any 7 days.
- **`d9`**: the Day picker offered Yesterday (Sunday 20) back to Monday 14; Thursday loaded as "Check-in: 2026-12-17 | Nothing changes until you apply" with no rows (no plan that day) and nothing auto-missed; Apply wrote only `Stretch: completed` to Thursday's log and 2026-12-17 into Stretch's history. Stretch's streak became **6**, on disk and in the Habit Tracker (Monday to Thursday, Friday skipped, Saturday, Sunday now the free day, Monday); `last_completed` stayed Monday 21.

Checks: full suite **769 passed, 0 failed** (754 + 15 new; 9 of the new failed before the change; 11 older expectations that one empty day breaks a streak updated, each with a dated note); the six regression dumps identical (streaks do not change plans).
