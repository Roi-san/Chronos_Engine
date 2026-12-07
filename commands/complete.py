
# In commands/complete.py

import sys
from modules.item_manager import dispatch_command, read_item_data, write_item_data
try:
    from utilities.tracking import is_trackable, mark_complete
except Exception:
    is_trackable = None
    mark_complete = None
import os
import yaml
from datetime import datetime
from modules.scheduler import get_flattened_schedule, build_block_key, schedule_path_for_date, load_schedule_payload_for_date
from commands.today import load_completion_payload
from modules import quality_utils
from modules import command_result as CommandResult
from utilities.completion_effects import run_completion_effects
from utilities import routine_steps as RoutineSteps


def _normalize_time_str(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%H:%M").strftime("%H:%M")
    except ValueError:
        return None


def close_one_off_item(item_type, item_name):
    """
    Mark a one-off task as finished by setting `status: completed`.

    `mark "<task>":completed` already does this for items without a
    `frequency`; `complete task <name>` did not, so Kairos saw an open task
    with a past due date and scheduled it again the next day. Recurring tasks
    keep their status. Only tasks are closed here. Returns True when the file
    was changed.
    """
    if str(item_type or "").strip().lower() != "task":
        return False
    data = read_item_data("task", item_name)
    if not isinstance(data, dict) or data.get("frequency"):
        return False
    if str(data.get("status") or "").strip().lower() == "completed":
        return False
    data["status"] = "completed"
    write_item_data("task", item_name, data)
    return True


def run(args, properties):
    """
    Handles the 'complete' command by dispatching it to the appropriate item handler
    to mark it as complete for the day.
    """
    if len(args) < 2 or any(arg in ['/h', '-h', '--help'] for arg in args):
        print(get_help_message())
        return

    item_type = args[0].lower()
    # Parse item name and optional properties from remaining args
    item_name_parts = []
    cmd_props = {}
    parsing_item_name = True
    for part in args[1:]:
        if ':' in part and part.count(':') >= 1:
            parsing_item_name = False
            key, value = part.split(':', 1)
            # normalize booleans
            if isinstance(value, str) and value.lower() in ('true', 'false'):
                cmd_props[key] = (value.lower() == 'true')
            else:
                cmd_props[key] = value
        elif part.startswith('--'):
            parsing_item_name = False
            key = part[2:]
            cmd_props[key] = True
        elif parsing_item_name:
            item_name_parts.append(part)
        else:
            # If properties appear before finishing name, treat as name continuation
            item_name_parts.append(part)
    item_name = ' '.join(item_name_parts)
    # Merge into incoming properties (CLI may pass empty by default)
    properties = {**properties, **cmd_props}

    # Completing something that does not exist used to run every follow-up
    # anyway (points, the day's log) and report success (issue 23).
    if not read_item_data(item_type, item_name):
        CommandResult.fail(f"{item_type.capitalize()} '{item_name}' does not exist.")
        return

    quality_raw = properties.get("quality")
    quality, err = quality_utils.canonicalize_quality(quality_raw)
    if err:
        CommandResult.fail(err)
        return

    count_as_completion = True

    # A finished routine counts its steps (D11, utilities/routine_steps.py),
    # before the completion effects below, so commitments and milestones see them.
    if RoutineSteps.is_routine_type(item_type):
        try:
            step_names = RoutineSteps.record_routine_steps(
                item_type, item_name, "completed", datetime.now().strftime('%Y-%m-%d'))
            line = RoutineSteps.describe(step_names, "completed")
            if line:
                print(line)
        except Exception as exc:
            print(f"Warning: could not count the steps of '{item_name}': {exc}")

    # If this is a trackable type (excluding habit which has its own module handling),
    # update tracking directly; otherwise, dispatch to module.
    if is_trackable and is_trackable(item_type) and item_type != 'habit' and mark_complete:
        minutes = properties.get('minutes')
        count = properties.get('count')
        outcome = None
        count_as_completion = True
        # Appointment-specific flags
        if item_type == 'appointment':
            no_show = bool(properties.get('no_show', False))
            attended_prop = properties.get('attended')
            if no_show or (isinstance(attended_prop, bool) and attended_prop is False):
                outcome = 'no_show'
                count_as_completion = False
            else:
                outcome = 'attended'
                count_as_completion = True
        found = mark_complete(item_type, item_name, minutes=minutes, count=count, outcome=outcome, count_as_completion=count_as_completion)
        if found and count_as_completion:
            try:
                close_one_off_item(item_type, item_name)
            except Exception as exc:
                print(f"Warning: could not set status on '{item_name}': {exc}")
        run_completion_effects(
            item_type,
            item_name,
            minutes=minutes,
            count_as_completion=count_as_completion,
            run_milestones=True,
        )
    else:
        # Dispatch the command to the specific item module
        dispatch_command("complete", item_type, item_name, None, properties)
        run_completion_effects(
            item_type,
            item_name,
            minutes=None,
            count_as_completion=True,
            run_milestones=True,
        )

    # Also record completion in per-day completion log for display integration
    try:
        today_str = datetime.now().strftime('%Y-%m-%d')
        completion_data, completion_path = load_completion_payload(today_str)
        entries = completion_data.setdefault("entries", {})
        schedule_path = schedule_path_for_date(today_str)
        scheduled_start = None
        scheduled_end = None
        if os.path.exists(schedule_path):
            schedule = load_schedule_payload_for_date(today_str, path=schedule_path)
            for item in get_flattened_schedule(schedule):
                if item.get("name", "").strip().lower() != item_name.strip().lower():
                    continue
                if item.get("is_buffer"):
                    continue
                scheduled_start = _normalize_time_str(item.get("start_time") or item.get("ideal_start_time")) or scheduled_start
                scheduled_end = _normalize_time_str(item.get("end_time") or item.get("ideal_end_time")) or scheduled_end
                break
        if scheduled_start:
            block_key = build_block_key(item_name, scheduled_start)
        else:
            block_key = build_block_key(item_name, "unscheduled")
        status = "completed" if count_as_completion else "skipped"
        entry = {
            "name": item_name,
            "status": status,
            "scheduled_start": scheduled_start,
            "scheduled_end": scheduled_end,
            "logged_at": datetime.now().isoformat(timespec="seconds"),
        }
        if quality:
            entry["quality"] = quality
        entries[block_key] = entry
        with open(completion_path, "w", encoding="utf-8") as f:
            yaml.dump(completion_data, f, default_flow_style=False, sort_keys=False)
    except Exception:
        pass

def get_help_message():
    return """
Usage: complete <item_type> <item_name>
Description: Marks an item as complete for today and updates tracking (streaks, sessions).
Examples:
  complete task "Deep Work" minutes:50 quality:Excellent
  complete routine "Morning Routine" quality:Good
  complete appointment "Dentist" attended:true
  complete appointment "Dentist" no_show:true  (records a session but does NOT count as completion)
"""


