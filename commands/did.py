import os
import yaml
from datetime import datetime

from modules.scheduler import get_flattened_schedule, build_block_key, schedule_path_for_date, load_schedule_payload_for_date
from commands.today import load_completion_payload
from modules import quality_utils
from modules import command_result as CommandResult
from utilities import routine_steps as RoutineSteps
try:
    from utilities import points as Points
except Exception:
    Points = None


def _normalize_time_str(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    text = str(value).strip()
    try:
        parsed = datetime.strptime(text, "%H:%M")
    except ValueError:
        print(f"Invalid time '{value}'. Use HH:MM (24h).")
        return None
    return parsed.strftime("%H:%M")


def _minutes_between(start_str, end_str):
    if not start_str or not end_str:
        return None
    try:
        start_dt = datetime.strptime(start_str, "%H:%M")
        end_dt = datetime.strptime(end_str, "%H:%M")
    except Exception:
        return None
    minutes = int((end_dt - start_dt).total_seconds() // 60)
    if minutes <= 0:
        return None
    return minutes


def _load_schedule(date_str):
    schedule_path = schedule_path_for_date(date_str)
    if not os.path.exists(schedule_path):
        return []
    payload = load_schedule_payload_for_date(date_str, path=schedule_path)
    return payload if isinstance(payload, (list, dict)) else []


def _find_block(schedule, name, desired_start):
    if not schedule:
        return None
    candidates = [
        item for item in get_flattened_schedule(schedule)
        if item.get("name", "").strip().lower() == name.strip().lower()
        and not item.get("is_buffer")
    ]
    if not candidates:
        return None
    if desired_start:
        for item in candidates:
            if _normalize_time_str(item.get("start_time") or item.get("ideal_start_time")) == desired_start:
                return item
    now = datetime.now()
    upcoming = []
    for item in candidates:
        start_label = _normalize_time_str(item.get("start_time") or item.get("ideal_start_time"))
        if not start_label:
            continue
        try:
            start_dt = datetime.strptime(start_label, "%H:%M").replace(year=now.year, month=now.month, day=now.day)
        except Exception:
            continue
        if start_dt >= now:
            upcoming.append(item)
    return upcoming[0] if upcoming else candidates[-1]


def run(args, properties):
    """
    Log what actually happened for a scheduled block.
    Usage: did "Block Name" [start_time:HH:MM] [end_time:HH:MM] [status:completed|skipped|partial] [quality:<value>] [note:"..."]
    """
    if not args:
        CommandResult.fail('Usage: did "Block Name" [start_time:HH:MM] [end_time:HH:MM] [status:completed|skipped|partial] [quality:<value>]')
        return

    block_name = args[0]
    target_date = properties.get("date") or datetime.now().strftime("%Y-%m-%d")
    try:
        datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        CommandResult.fail("Use YYYY-MM-DD for date overrides.")
        return

    start_time_prop = properties.get("start_time")
    end_time_prop = properties.get("end_time")
    actual_start_override = properties.get("actual_start")
    actual_end_override = properties.get("actual_end")
    note = properties.get("note")
    quality_raw = properties.get("quality")
    normalized_start_prop = _normalize_time_str(start_time_prop) if start_time_prop else None
    if start_time_prop and not normalized_start_prop:
        CommandResult.fail(f"Invalid time '{start_time_prop}'. Use HH:MM (24h).", show=False)
        return
    normalized_end_prop = _normalize_time_str(end_time_prop) if end_time_prop else None
    if end_time_prop and not normalized_end_prop:
        CommandResult.fail(f"Invalid time '{end_time_prop}'. Use HH:MM (24h).", show=False)
        return
    normalized_actual_start = _normalize_time_str(actual_start_override) if actual_start_override else None
    if actual_start_override and not normalized_actual_start:
        CommandResult.fail(f"Invalid time '{actual_start_override}'. Use HH:MM (24h).", show=False)
        return
    normalized_actual_end = _normalize_time_str(actual_end_override) if actual_end_override else None
    if actual_end_override and not normalized_actual_end:
        CommandResult.fail(f"Invalid time '{actual_end_override}'. Use HH:MM (24h).", show=False)
        return

    completion_data, completion_path = load_completion_payload(target_date)
    entries = completion_data.setdefault("entries", {})

    schedule = _load_schedule(target_date)
    scheduled_block = _find_block(schedule, block_name, normalized_start_prop)

    scheduled_start = None
    scheduled_end = None
    item_type = None
    if scheduled_block:
        scheduled_start = _normalize_time_str(scheduled_block.get("start_time") or scheduled_block.get("ideal_start_time"))
        scheduled_end = _normalize_time_str(scheduled_block.get("end_time") or scheduled_block.get("ideal_end_time"))
        item_type = scheduled_block.get("type")

    # Not on the plan (Home's "Missed today", issue 14): the caller names the type,
    # so the item's history, points and follow-ups are written as for a planned block.
    if not item_type and properties.get("type"):
        item_type = str(properties.get("type")).strip().lower() or None

    if not scheduled_start:
        scheduled_start = normalized_start_prop
    if not scheduled_end:
        scheduled_end = normalized_end_prop

    if not scheduled_start or not scheduled_end:
        CommandResult.fail("Provide start_time/end_time when the block isn't found in today's schedule.")
        return

    actual_start = normalized_actual_start or scheduled_start
    actual_end = normalized_actual_end or scheduled_end

    status = str(properties.get("status", "completed")).lower()
    quality, err = quality_utils.canonicalize_quality(quality_raw)
    if err:
        CommandResult.fail(err)
        return
    block_key = build_block_key(block_name, scheduled_start)
    entry = {
        "name": block_name,
        "status": status,
        "scheduled_start": scheduled_start,
        "scheduled_end": scheduled_end,
        "actual_start": actual_start,
        "actual_end": actual_end,
        "logged_at": datetime.now().isoformat(timespec="seconds"),
    }
    if note:
        entry["note"] = note
    if quality:
        entry["quality"] = quality
    extra_keys = {
        "date",
        "start_time",
        "end_time",
        "actual_start",
        "actual_end",
        "status",
        "quality",
        "note",
    }
    for prop_key, value in properties.items():
        if prop_key in extra_keys or prop_key in entry:
            continue
        entry[prop_key] = value

    entries[block_key] = entry

    with open(completion_path, "w") as fh:
        yaml.dump(completion_data, fh, default_flow_style=False)

    # The item's own history, as Home's Done writes it (issue 24, 2026-12-07): before,
    # `did` and the Yesterday check-in wrote only the day's log, so streaks and
    # milestone counts missed them.
    if status == "completed" and item_type:
        try:
            RoutineSteps.record_history(str(item_type), block_name, target_date)
        except Exception as exc:
            print(f"Warning: could not record '{block_name}' in its history: {exc}")

    # A finished or skipped routine counts its steps (D11, utilities/routine_steps.py);
    # also for the Yesterday check-in, which logs through this command.
    if RoutineSteps.is_routine_type(item_type):
        try:
            line = RoutineSteps.describe(
                RoutineSteps.record_routine_steps(item_type, block_name, status, target_date, routine_start=scheduled_start),
                status)
            if line:
                print(line)
        except Exception as exc:
            print(f"Warning: could not count the steps of '{block_name}': {exc}")

    # The follow-ups every Done path runs (step 3, 2026-12-07): commitments,
    # milestones and points, once per item per day for the day logged (issue 4;
    # the Yesterday check-in's points are for yesterday). A partial still earns
    # points here, as before, but does not move milestones.
    if status in {"completed", "partial"} and item_type:
        try:
            from utilities.completion_effects import run_completion_effects
            minutes = _minutes_between(actual_start, actual_end)
            run_completion_effects(
                str(item_type), block_name,
                minutes=minutes if isinstance(minutes, int) else None,
                count_as_completion=True, run_milestones=(status == "completed"),
                date_str=target_date)
        except Exception:
            pass

    print(f"Logged {status} for '{block_name}' ({scheduled_start}-{scheduled_end}).")


def get_help_message():
    return """
Usage: did "Block Name" [start_time:HH:MM] [end_time:HH:MM] [status:completed|skipped|partial] [quality:<value>] [note:"..."] [date:YYYY-MM-DD]
Description: Log what actually happened for a scheduled block and persist completion data.
Examples:
  did "Deep Work"
  did "Workout" status:partial note:"Stopped early"
  did "Planning" start_time:09:00 end_time:09:45 date:2026-03-01
"""


