# Appointments locked in place; what did not fit is said

Status: built 2026-12-07 (issues 17, 47, 33, 34), on the pilot's go: "for 2. yes go for the suggested solution ... also do the 1. as you said it needs no decision". Code: `682669e`.

## Why

- **Appointments** (#17): a doctor's or hairdresser's appointment was ignored by the plan unless it was added to the day template by hand. The pilot's own task list held one ("Must not forget about Wednesday hairdresser"), which Chronos would have planned as half an hour of work in any free gap. The pilot, 2026-11-19 (D7): "appointments should be locked in place obviously".
- **Fixed library items** (#47): an item marked fixed (`reschedule: never`) outside the day template was never planned at all, even when due today.
- **What did not fit** (#33, #34): on a full day the items that did not fit were only in the schedule file's overflow record, and a task longer than every free gap never appeared, on any day, with no word on Home. Since issue 13 (same day) every open task is planned in free time, so a full day leaves more out: it had to be said.

## How it works

### Appointments and fixed items (`kairos_v2._library_anchors_for`, `commit_anchor_skeleton`)

For the day being planned, these join the day template's fixed blocks (anchors) through the same path (`_normalize_anchor`, clipped to the planning horizon), so everything after them plans around them, and Start day waits for them like any fixed block:

- an **appointment** in `user/appointments` whose `date` is that day: at its `time` (or `start_time`), for its `duration` in minutes (or until `end_time`; without either, the default item length, 30, as for any item without a length, D1);
- a **fixed library item** (`reschedule: never`, a `start_time`, not a sleep block): on a day when its `date` or `due_date` is that day, or its `frequency` is daily or names the weekday, or it is weekly or monthly and its `day:` is that day. A fixed slot does not follow you to the next day the way a missed weekly chore does.

Left out: cancelled, done and paused ones; one that the day template already has (by name). Nothing else gives way: an appointment that overlaps another fixed block keeps its time, and Home says "Doctor (14:00-15:00) overlaps Work. Both are fixed, so decide which one gives way." An appointment on the day without a time is not placed, and Home says "Dentist is today but has no time, so it is not on the plan. Give it a time." Recorded in `schedule.anchor_skeleton.library_anchors` (`name`, `why`: appointment / fixed_library_item / no_time, times, `overlaps`, `placed`).

**Where you make one.** Home's capture box has a new kind, **Appointment**: name, **On** (a date, today by default), **At** (a time, required) and the length. It writes `date`, `time`, `duration` (minutes), the same fields the Clock widget's appointment form writes, so the two agree. `appointment_defaults.yml` no longer gives a new appointment "tomorrow at 09:00" (a made-up time would now block a real hour). Reminders and alarms stay notifications: they do not take time.

### What did not fit (`kairos_v2._record_not_placed`, `home_api.not_placed_notes`)

After the plan is final, every viable candidate that is not on it is recorded in `schedule.not_placed`, except what is on the plan another way: a step inside a routine on the day template (`covered_by_structure`), or a full item whose lighter version is planned. Each row: `reason` `too_long` when it is longer than every free stretch the day had for flexible work (gaps and free blocks before anything was placed, template windows, and the gaps that helper windows such as "Due Window" were cut from; `longest_free_minutes`), else `no_room`; `open_task_only` for a plain open task (issue 13). Home's Today card says:

- "Too long for any free time today (the longest free stretch is 2h): Big job (10h). Split it into smaller tasks, or make room."
- "Didn't fit today: Walk, Read a book and 3 more." (anything that had a reason to be today: the day's rhythm, a date, a goal or commitment)
- "Waiting for free time: 4 tasks (Call the bank, Sort photos, ...)." (plain open tasks, one quiet line)

What Kairos chooses to leave out on a full day (which items win) is unchanged; that is part of the free-time policy, decision D3.

## Checked (2026-12-07)

- Tests: `tests/test_not_placed.py` (9: 7 failed before; the 2 others check that nothing is listed when everything fits or a routine step is covered), `tests/test_appointments.py` (13: 9 failed before; the 4 others check what must stay off the plan).
- Full suite 631 passed, 0 failed. The nine fake-life dumps identical (no fake life has an appointment or a fixed library item; `not_placed` is a new record, not a change of placement).
- Headless Chrome (`scripts/regression/appointment_check.js`) on a throwaway copy with a test day template, at 03:08: the Appointment kind shows On and At, Length is enabled, the date is today; without a time Home refuses with the reason; saved "Dentist, today at 07:00" (on disk `date: 2026-12-07, time: 07:00, duration: 60`); the plan: Walk 03:09, Sort photos 03:44, Work 05:00-06:00, Dentist 07:00-08:00, both tagged FIXED on Home; Home: "Too long for any free time today (the longest free stretch is 2h): Big job (10h). ..."; no page errors.

## Done closes it (issue 58, 2026-12-07)

Found by the lived week (`docs/scheduling/lived_week.md`): the plan wrote an appointment (and any fixed library item) as a `timeblock`, so Home's Done only logged the day and never closed the appointment; "Due soon" still called it overdue days later. Since `8967174` an anchor that comes from the library keeps its own type on the plan (`appointment`, `task`, ...), so Done closes it like any one-off and a finished one is not planned again. Tests: `tests/test_appointment_done.py`.

## Later

- Appointments that repeat (a weekly therapy slot) work as fixed library items with `frequency: weekly`, `day:`; Home's capture box makes one-off appointments only.
- An overlap is only reported; trimming the other block (leave work early for the doctor) is not attempted.
- "Didn't fit" covers today only; it does not yet say that a long task will never fit any day (#34's "on any day").
