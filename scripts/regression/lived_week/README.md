# Lived week: a stress test of the daily loop

Seven simulated days of a pilot-like life, driven through Home in headless Chrome against a throwaway export, under a fake clock. Each day prints what Home says and what is on disk (the plan, the day's log, every habit's history and streak, task and appointment status, points), so a screen that says "Done" for something that did not happen shows up. First run 2026-12-07; findings in `docs/scheduling/lived_week.md`.

| File | What it is |
| --- | --- |
| `week.js` | The driver: one day per run (`d1` Monday, `d2`, `d3`, `d5`, `d6`, `d6b`, `d7` Sunday night and 00:20 Monday, `d8` Monday 10:40). Thursday (`d4`) is a day the app is never opened. |
| `disk.py` | Prints what is on disk for one date: `python disk.py <export> <YYYY-MM-DD>`. |
| `fakeclock/sitecustomize.py` | A fake clock for every Python process that has this folder on `PYTHONPATH` and `CHRONOS_FAKE_CLOCK` set: `datetime.now()`, `datetime.today()` and `date.today()` return the time in the clock file plus the real time since it was written, so the clock keeps ticking; rewrite the file to jump. `time.time()` is untouched (Chronos uses it only for elapsed times). Not part of Chronos; it does nothing without `CHRONOS_FAKE_CLOCK`. |

## The week

| Day | What happens |
| --- | --- |
| Mon 10:40 | First open. Capture on Home: habits Stretch (daily, morning), Read (daily, evening), Journal (daily, before bed), Guitar practice (weekly), Run (only when asked) and a commitment "Run 3 times a week"; a task; an appointment on Wednesday 16:30; a goal with a milestone and three key steps through Goal Planning. Plan my day. Follow Right now: Done, Skip, Done. |
| Tue 10:45 | The Yesterday check-in opens (open items on Monday); change Read from skipped to done, apply. Plan; Done on three items. |
| Wed 15:40 | A late start: the check-in (dismissed), Due soon, plan. The morning item is under "Missed today"; Done there. The appointment at 16:30 stays in place; Done on it. |
| Thu | The app is not opened. |
| Fri 11:20 | No check-in (Thursday had no plan). Streaks show 0 where broken. The weekly habit, due Thursday, is still on the plan ("at risk" on Saturday). |
| Sat 10:35 | Check-in (all missed set to skipped), capture an appointment for 16:00 today, plan, then Done on every item by following Right now. `d6b`: Done on the appointment at 16:05. |
| Sun 23:30 | First open at 23:30: plan (only Journal fits). Then 00:20 Monday, past a midnight bedtime: Home and the check-in. |
| Mon 10:40 (`d8`, added 2026-12-07 for issue 63) | Dismiss the check-in, plan, Skip the first item, re-plan (it drops out of the plan), then **Did it** on its row in Today; the log must say completed and the history must have the day. |
| Mon 11:30 (`d9`, added 2026-12-08 for issue 64) | The check-in opened by hand; the Day picker; Thursday 17 (never opened) picked and Stretch logged as done there. Thursday's log must have only Stretch (an older day is not auto-missed by looking), and Stretch's streak is counted again from its history (6). |

## Run it

Needs `playwright-core` (1.48 or later, for `page.clock`) and Chrome. All paths are examples; never use the repository's own `user/` folder (the pilot's real data).

```bash
S=<scratch folder>
git archive HEAD | tar -x -C $S/week
mkdir -p $S/week/user/days $S/week/user/tasks $S/week/user/habits
# copy a day template (and tasks) into the export: the 2026-12-07 run used a copy of the
# pilot's template with Core Sleep moved to 00:00-10:30 (their midnight bedtime, issue 9)
python -c "import time; open('$S/fc.txt','w').write('2026-12-14T10:40:00 %f' % time.time())"
cd $S/week && CHRONOS_FAKE_CLOCK=$S/fc.txt PYTHONPATH=<repo>/scripts/regression/lived_week/fakeclock \
  CHRONOS_DASH_PORT=8799 python utilities/dashboard/server.py &
for d in d1 d2 d3 d5 d6 d6b d7 d8 d9; do
  NODE_PATH=<pw>/node_modules node <repo>/scripts/regression/lived_week/week.js \
    http://127.0.0.1:8799 $S/week $S/fc.txt $S/shots $d | tee $S/$d.log
done
```

The driver writes the clock file itself at the start of each day and at every jump, so the server and the browser agree. A screenshot is saved on a failure (`<day>_failure.png`) and for the plan and the check-in.

Things a real user also meets, and the driver handles: the startup splash (Enter), the Yesterday check-in, then the "Due soon" popup, which opens after the check-in closes and covers Home's buttons (the driver closes it). Saving the check-in takes a few seconds.
