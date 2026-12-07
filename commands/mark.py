
import os
import yaml
from datetime import datetime
from modules.item_manager import get_item_path, read_item_data, write_item_data
from modules.scheduler import schedule_path_for_date, build_block_key, extract_schedule_items, load_schedule_payload_for_date
from commands.today import load_completion_payload
from modules import quality_utils
from modules import command_result as CommandResult
from utilities.completion_effects import run_completion_effects
from utilities import routine_steps as RoutineSteps


def _count_routine_steps(item_type, item_name, status, date_str, scheduled_start):
    """A finished (or skipped) routine counts its steps (D11, utilities/routine_steps.py).
    Runs before the completion effects, so commitments and milestones see the steps."""
    if not RoutineSteps.is_routine_type(item_type):
        return
    try:
        names = RoutineSteps.record_routine_steps(item_type, item_name, status, date_str, routine_start=scheduled_start)
    except Exception as exc:
        print(f"Warning: could not count the steps of '{item_name}': {exc}")
        return
    line = RoutineSteps.describe(names, status)
    if line:
        print(line)


def _normalize_time_str(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    if isinstance(value, str):
        txt = value.strip()
        if not txt:
            return None
        try:
            parsed = datetime.strptime(txt, "%H:%M")
        except ValueError:
            return None
        return parsed.strftime("%H:%M")
    return None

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

def find_item_in_nested_schedule(schedule, item_name, desired_start=None):
    """
    Recursively searches for an item by name in the nested schedule structure.
    Returns the item dictionary if found, otherwise None.
    """
    if not schedule:
        return None

    candidates = []
    for item in schedule:
        if isinstance(item, dict) and item.get('name', '').strip().lower() == item_name.strip().lower():
            candidates.append(item)
        if "children" in item and item["children"]:
            found_in_children = find_item_in_nested_schedule(item["children"], item_name, desired_start)
            if found_in_children:
                candidates.append(found_in_children)
    if not candidates:
        return None
    if desired_start:
        for item in candidates:
            start_time = item.get("start_time")
            if start_time and _normalize_time_str(start_time) == desired_start:
                return item
    return candidates[0]

def run(args, properties):
    """
    Marks an item with a new status. For repeating items (with a 'frequency' property),
    it updates a daily completion file. For non-repeating items, it updates the item's own file.
    """
    has_split_token = isinstance(properties, dict) and any(
        isinstance(key, str) and not key.startswith("__") and key.lower() != "date"
        for key in properties
    )
    if (not args and not has_split_token) or "help" in args or "--help" in args:
        print(get_help_message())
        return

    full_arg_string = ' '.join(args) # Join all parts to form the full argument string

    # From the console, `mark "Morning Routine":completed` reaches this command with
    # the `name:status` token already split off into `properties` (the console
    # treats any `key:value` token as a property). Put it back together.
    if ':' not in full_arg_string and isinstance(properties, dict):
        # `skip:period` ("Skip this week", D9) is an option, not the name:status token.
        reserved = {"date", "skip"}
        candidates = [
            (key, value) for key, value in properties.items()
            if isinstance(key, str) and not key.startswith("__") and key.lower() not in reserved
            and isinstance(value, str) and value.strip()
        ]
        if len(candidates) == 1:
            key, value = candidates[0]
            full_arg_string = f"{(full_arg_string + ' ' + key).strip()}:{value.strip()}"
            properties = {k: v for k, v in properties.items() if k != key}

    try:
        # Find the last colon to separate item_name from status
        last_colon_index = full_arg_string.rfind(':')
        if last_colon_index == -1:
            raise ValueError("No colon found in argument.")

        item_name = full_arg_string[:last_colon_index].strip()
        new_status = full_arg_string[last_colon_index + 1:].strip()

        if not item_name or not new_status:
            raise ValueError("Item name or status is empty.")

    except ValueError as e:
        CommandResult.fail(f"Invalid format: {e}. Use 'mark \"item name\":status'")
        return

    # Per-day completion file under user/schedules/completions/YYYY-MM-DD.yml.
    # Supports date override from dashboard flows (e.g., calendar day view).
    from datetime import datetime, timedelta
    target_date = str(properties.get("date") or datetime.now().strftime('%Y-%m-%d')).strip()
    try:
        datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        CommandResult.fail("Invalid date. Use YYYY-MM-DD.")
        return

    schedule_path = schedule_path_for_date(target_date)
    completion_data, completion_path = load_completion_payload(target_date)
    entries = completion_data.setdefault("entries", {})

    if not os.path.exists(schedule_path):
        CommandResult.fail(f"There is no plan for {target_date} yet. Plan the day first (Plan my day, or 'today reschedule').")
        return

    schedule = load_schedule_payload_for_date(target_date, path=schedule_path)
    schedule_items = extract_schedule_items(schedule)

    desired_start = _normalize_time_str(properties.get("start_time") or properties.get("scheduled_start"))
    desired_end = _normalize_time_str(properties.get("end_time") or properties.get("scheduled_end"))
    item_in_schedule = find_item_in_nested_schedule(schedule_items, item_name, desired_start)

    has_item_file = True

    if not item_in_schedule:
        # If not found in schedule, it might be a non-scheduled item, try to get its type from its name
        # This is a fallback for items not in today's schedule but still markable
        # This part needs to be more robust, potentially searching all item types
        # For now, we'll assume if it's not in the schedule, it's a top-level item
        # and we need to infer its type or get it from a global item list
        print(f"❌ Item '{item_name}' not found in the schedule. Attempting to infer type...")
        # This is a placeholder for more sophisticated type inference
        # For now, we'll assume it's a 'note' if not found in schedule
        item_type = "note" # Fallback type
        item_data = read_item_data(item_type, item_name)
        if not item_data:
            CommandResult.fail(f"Item '{item_name}' not found as a note either. Cannot mark.")
            return
    else:
        item_type = item_in_schedule.get('type')
        if not item_type:
            CommandResult.fail(f"Item '{item_name}' has no type in the schedule.")
            return
        item_data = read_item_data(item_type, item_name)

        if not item_data:
            # Some schedule rows (e.g. anchor timeblocks) do not map to item files.
            # Allow per-day completion logging for those schedule-only blocks.
            has_item_file = False
            item_data = {}

    # Detect repeating via 'frequency' or 'Frequency'
    # Only a task or an appointment without a frequency is a one-off that Done closes
    # (`status` on the item). Everything else gets its history, also a habit with no
    # `frequency` key (issue 53, 2026-12-07: it used to be closed for good).
    is_repeating = has_item_file and not RoutineSteps.is_one_off(item_type, item_data)
    quality_raw = properties.get("quality")
    quality, err = quality_utils.canonicalize_quality(quality_raw)
    if err:
        CommandResult.fail(err)
        return

    skip_period = (
        str(new_status).strip().lower() == "skipped"
        and str((properties or {}).get("skip") or "").strip().lower() in {"period", "turn", "week", "month", "quarter", "year", "true"}
    )

    scheduled_start = desired_start
    scheduled_end = desired_end
    if item_in_schedule:
        scheduled_start = _normalize_time_str(item_in_schedule.get("start_time") or item_in_schedule.get("ideal_start_time")) or scheduled_start
        scheduled_end = _normalize_time_str(item_in_schedule.get("end_time") or item_in_schedule.get("ideal_end_time")) or scheduled_end

    def _log_completion_entry():
        if not (item_in_schedule or scheduled_start):
            return
        block_key = build_block_key(item_name, scheduled_start or "unscheduled")
        entry = {
            "name": item_name,
            "status": new_status,
            "scheduled_start": scheduled_start,
            "scheduled_end": scheduled_end,
            "logged_at": datetime.now().isoformat(timespec="seconds"),
        }
        if quality:
            entry["quality"] = quality
        # "Skip this week" (decision D9, 2026-11-19): the turn is handled for the
        # whole period. Older readers still see an ordinary `skipped`; only
        # recurrence reads `skip: period` (periods.turn_skips_by_date).
        if skip_period:
            entry["skip"] = "period"
        entries[block_key] = entry
        with open(completion_path, 'w') as f:
            yaml.dump(completion_data, f, default_flow_style=False, sort_keys=False)

    status_lower = str(new_status).lower()
    if is_repeating:
        # This is a repeating item, so update the completion file + history
        _log_completion_entry()

        # The item's own completion history (completion_dates, streaks): one shared
        # function since 2026-12-07 (D11), also used for a routine's steps.
        if new_status == 'completed':
            try:
                RoutineSteps.record_history(item_type, item_name, target_date, include_bad=True)
            except Exception:
                pass

        print(f"✅ Marked repeating item '{item_name}' as '{new_status}' for today.")
        _count_routine_steps(item_type, item_name, new_status, target_date, scheduled_start)
        minutes = _minutes_between(scheduled_start, scheduled_end)
        run_completion_effects(
            item_type,
            item_name,
            minutes=minutes,
            count_as_completion=(status_lower == 'completed'),
            run_milestones=(status_lower == 'completed'),
            date_str=target_date,
        )

    else:
        # This is a non-repeating item, so update the item's own file
        if has_item_file:
            item_data['status'] = new_status
            write_item_data(item_type, item_name, item_data)
        _log_completion_entry()
        if has_item_file:
            print(f"✅ Marked non-repeating item '{item_name}' as '{new_status}'.")
        else:
            print(f"✅ Marked schedule block '{item_name}' as '{new_status}' for {target_date}.")
        _count_routine_steps(item_type, item_name, new_status, target_date, scheduled_start)
        minutes = _minutes_between(scheduled_start, scheduled_end)
        run_completion_effects(
            item_type,
            item_name,
            minutes=minutes,
            count_as_completion=(status_lower == 'completed'),
            run_milestones=(status_lower == 'completed'),
            date_str=target_date,
        )

def get_help_message():
    """
    Returns the help message for the 'mark' command.
    """
    return """
Usage: mark <item_name>:<status>
Description: Marks an item in the daily schedule with a new status.
Example: mark "Morning Routine":completed
"""



