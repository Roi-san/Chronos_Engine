import os
import math
from datetime import datetime, timedelta

from modules.console import invoke_command
from modules import command_result as CommandResult
from modules.scheduler import USER_DIR, extract_schedule_items, load_schedule_payload_for_date, load_schedule_plan_for_date, schedule_path_for_date
from modules.scheduler.sleep_gate import (
    SLEEP_POLICY_OPTIONS,
    build_sleep_interrupt,
    normalize_sleep_policy,
)
from utilities.duration_parser import parse_duration_string
from modules.timer import main as Timer


def run(args, properties):
    """
    start day|today
    """
    if not args:
        print(get_help_message())
        return

    target = (args[0] or "").strip().lower()
    if target in {"day", "today"}:
        _start_day(properties)
        return

    # allow "start my day"
    if target == "my" and len(args) >= 2 and args[1].strip().lower() in {"day", "today"}:
        _start_day(properties)
        return

    print(get_help_message())


def _start_day(properties):
    props = dict(properties or {})
    interrupt = build_sleep_interrupt("start", ["day"], props)
    if interrupt:
        policy = _prompt_sleep_policy(interrupt)
        if not policy:
            return
        props["sleep_policy"] = policy

    print("▶ Building today's schedule...")
    failures_before = len(CommandResult.failures())
    try:
        invoke_command("today", ["reschedule"], props)
    except Exception as exc:
        CommandResult.fail(f"Error running 'today reschedule': {exc}")
        return
    # Planning recorded a failure (issue 23): do not start the timer on an
    # old or missing plan as if today's had been made.
    if len(CommandResult.failures()) > failures_before:
        return

    settings = _load_timer_settings()
    min_minutes = int(settings.get("start_day_min_minutes") or settings.get("start_day_min_block_minutes") or 5)
    profile_name = settings.get("start_day_profile") or settings.get("default_profile") or "classic_pomodoro"
    confirm_completion = settings.get("confirm_completion")
    if confirm_completion is None:
        confirm_completion = True
    queue = load_schedule_plan_for_date(datetime.now(), min_minutes=min_minutes, now_dt=datetime.now())
    if not queue.get("blocks"):
        CommandResult.fail(f"No runnable blocks found (min duration {min_minutes} minutes).")
        return

    try:
        state = Timer.start_schedule_plan(
            queue,
            profile_name=profile_name,
            confirm_completion=bool(confirm_completion),
        )
    except Exception as exc:
        CommandResult.fail(f"Timer error: {exc}")
        return

    focus_count = sum(1 for b in queue["blocks"] if not b.get("is_buffer"))
    buffer_count = len(queue["blocks"]) - focus_count
    total_focus = sum(b.get("minutes", 0) for b in queue["blocks"] if not b.get("is_buffer"))
    total_break = sum(b.get("minutes", 0) for b in queue["blocks"] if b.get("is_buffer"))
    first_block = queue["blocks"][0]
    print(f"Started schedule timer using profile '{profile_name}'.")
    print(f"Blocks: {focus_count} focus / {buffer_count} buffers | Focus minutes: {total_focus} | Break minutes: {total_break}")
    print(f"Next up: {first_block.get('name')} ({first_block.get('minutes')}m)")
    if not bool(confirm_completion):
        print("Auto-advance enabled (completion confirmations disabled).")
    else:
        print("You'll be asked to confirm each block completion inside the Timer widget.")


def _load_today_schedule():
    schedule_path = schedule_path_for_date(datetime.now())
    if not os.path.exists(schedule_path):
        return []
    try:
        import yaml  # type: ignore
    except Exception:
        yaml = None  # type: ignore
    if yaml is None:
        return []
    data = load_schedule_payload_for_date(datetime.now(), path=schedule_path)
    return extract_schedule_items(data)


def _load_timer_settings():
    settings_path = os.path.join(USER_DIR, "settings", "timer_settings.yml")
    try:
        import yaml  # type: ignore
    except Exception:
        yaml = None  # type: ignore
    if yaml is None or not os.path.exists(settings_path):
        return {}
    try:
        with open(settings_path, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _build_plan(schedule, *, min_minutes=5, now_dt=None):
    day_key = (now_dt or datetime.now()).strftime("%Y-%m-%d")
    blocks = []
    for block in sorted(schedule, key=_sort_key):
        plan_entry = _block_to_plan(block, now_dt=now_dt)
        if not plan_entry:
            continue
        if (not plan_entry.get("is_buffer")) and plan_entry["minutes"] < max(1, int(min_minutes)):
            continue
        blocks.append(plan_entry)

    return {
        "generated_at": datetime.now().isoformat(),
        "source": "schedule",
        "date": day_key,
        "blocks": blocks,
    }


def _block_to_plan(block, now_dt=None):
    if not isinstance(block, dict):
        return None
    if block.get("is_parallel_item"):
        return None
    if not _should_include_block(block):
        return None
    minutes = _extract_duration_minutes(block)
    if minutes <= 0:
        return None
    start_dt, end_dt = _extract_block_window(block)
    if now_dt and end_dt and end_dt <= now_dt:
        return None
    if now_dt and start_dt and end_dt and start_dt <= now_dt < end_dt:
        remaining_minutes = max(1, math.ceil((end_dt - now_dt).total_seconds() / 60))
    else:
        remaining_minutes = minutes
    start_label = _format_time(block.get("start_time")) or block.get("ideal_start_time")
    end_label = _format_time(block.get("end_time")) or block.get("ideal_end_time")
    name = block.get("name") or block.get("original_item_data", {}).get("name") or "Unnamed block"
    return {
        "name": name,
        "minutes": remaining_minutes,
        "is_buffer": _is_break_or_buffer_block(block),
        "schedule_type": block.get("type"),
        "window_name": block.get("window_name"),
        "reschedule": block.get("reschedule"),
        "anchored": bool(block.get("anchored")),
        "subtype": block.get("subtype") or block.get("timeblock_subtype"),
        "start": start_label,
        "end": end_label,
        "buffer_type": block.get("buffer_type"),
        "block_id": block.get("block_id"),
    }


def _is_break_or_buffer_block(block):
    if not isinstance(block, dict):
        return False
    if bool(block.get("is_buffer")) or bool(block.get("is_break")):
        return True
    block_id = str(block.get("block_id") or "").strip().lower()
    if "::buffer::" in block_id or "::break::" in block_id:
        return True
    # Dynamic/template buffer rows often carry buffer_type without explicit flags.
    if str(block.get("buffer_type") or "").strip():
        return True
    subtype = str(block.get("subtype") or block.get("timeblock_subtype") or "").strip().lower()
    if subtype in {"buffer", "break"}:
        return True
    schedule_type = str(block.get("type") or block.get("schedule_type") or "").strip().lower()
    if schedule_type in {"buffer", "break"}:
        return True
    if "buffer" in schedule_type:
        return True
    # Backstop for rows where markers only survive in original payload.
    src = block.get("original_item_data") if isinstance(block.get("original_item_data"), dict) else {}
    if src:
        if bool(src.get("is_buffer")) or bool(src.get("is_break")):
            return True
        if str(src.get("buffer_type") or "").strip():
            return True
        src_subtype = str(src.get("subtype") or src.get("timeblock_subtype") or "").strip().lower()
        if src_subtype in {"buffer", "break"}:
            return True
        src_type = str(src.get("type") or src.get("schedule_type") or "").strip().lower()
        if src_type in {"buffer", "break"} or "buffer" in src_type:
            return True
    return False


def _should_include_block(block):
    if _is_break_or_buffer_block(block):
        return True
    children = block.get("children") or []
    if not children:
        return True
    for child in children:
        if not isinstance(child, dict):
            continue
        if _is_break_or_buffer_block(child):
            continue
        if child.get("is_parallel_item"):
            continue
        if _extract_duration_minutes(child) > 0:
            return False
    return True


def _extract_block_window(block):
    start_raw = block.get("start_time") or block.get("ideal_start_time")
    end_raw = block.get("end_time") or block.get("ideal_end_time")
    start_dt = _parse_schedule_dt(start_raw)
    end_dt = _parse_schedule_dt(end_raw)
    if not end_dt and start_dt:
        duration_min = _extract_duration_minutes(block)
        if duration_min > 0:
            end_dt = start_dt + timedelta(minutes=duration_min)
    return start_dt, end_dt


def _extract_duration_minutes(block):
    raw_duration = block.get("duration")
    minutes = _coerce_minutes(raw_duration)
    if minutes > 0:
        return minutes

    orig_duration = (block.get("original_item_data") or {}).get("duration")
    minutes = _coerce_minutes(orig_duration)
    if minutes > 0:
        return minutes

    start = _parse_time_like(block.get("start_time") or block.get("ideal_start_time"))
    end = _parse_time_like(block.get("end_time") or block.get("ideal_end_time"))
    if start and end:
        delta = int((end - start).total_seconds() / 60)
        if delta > 0:
            return delta
    return 0


def _coerce_minutes(value):
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(round(value)))
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return 0
        if value.isdigit():
            return int(value)
        try:
            parsed = parse_duration_string(value)
            if isinstance(parsed, (int, float)):
                return max(0, int(parsed))
        except Exception:
            pass
    return 0


def _parse_time_like(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        txt = value.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%H:%M:%S", "%H:%M"):
            try:
                parsed = datetime.strptime(txt, fmt)
                return _normalize_to_today(parsed)
            except ValueError:
                continue
    return None


def _parse_schedule_dt(value):
    if isinstance(value, datetime):
        return value
    result = _parse_time_like(value)
    if result:
        return result
    return None


def _normalize_to_today(dt_obj):
    if not isinstance(dt_obj, datetime):
        return None
    if dt_obj.year == 1900:
        now = datetime.now()
        return dt_obj.replace(year=now.year, month=now.month, day=now.day)
    return dt_obj


def _format_time(value):
    dt_obj = _parse_time_like(value)
    if not dt_obj:
        return None
    return dt_obj.strftime("%H:%M")


def _sort_key(block):
    start = _parse_time_like(block.get("start_time") or block.get("ideal_start_time"))
    return start or datetime.now()


def get_help_message():
    return """Usage:
  start day
  start today

Rebuilds today's schedule, extracts sequential blocks (buffers included),
and launches the timer to run them with completion confirmations."""


def _prompt_sleep_policy(interrupt):
    print("You're inside a scheduled sleep block. What is happening?")
    sleep_block = interrupt.get("sleep_block") if isinstance(interrupt, dict) else {}
    if isinstance(sleep_block, dict):
        print(
            f"Current sleep block: {sleep_block.get('name') or 'Sleep'} "
            f"({sleep_block.get('start_time') or '??:??'}-{sleep_block.get('end_time') or '??:??'})"
        )
    for index, (_, label) in enumerate(SLEEP_POLICY_OPTIONS, start=1):
        print(f"{index}. {label}")
    try:
        raw = input("> ").strip()
    except EOFError:
        raw = ""
    if not raw:
        CommandResult.fail("Start day canceled.")
        return None
    policy = None
    if raw.isdigit():
        idx = int(raw) - 1
        if 0 <= idx < len(SLEEP_POLICY_OPTIONS):
            policy = SLEEP_POLICY_OPTIONS[idx][0]
    if not policy:
        policy = normalize_sleep_policy(raw)
    if not policy:
        CommandResult.fail("Unrecognized choice. Start day canceled.")
        return None
    if policy == "go_back_to_sleep":
        CommandResult.fail("Start day canceled. Go back to sleep.")
        return None
    if policy == "edit_sleep":
        CommandResult.fail("Open the Sleep Settings widget or edit your day template, then try again.")
        return None
    return policy

