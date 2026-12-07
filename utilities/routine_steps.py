"""
A finished routine counts its steps (decision D11, the pilot 2026-12-07).

When a routine (or a subroutine or microroutine) is marked done, by any path
(Home's Done = `mark`, `complete`, `did` and the Yesterday check-in, Start day's
timer), each of its steps counts once as done today:

- a log entry in the day's completion log, with `via: <routine>`, so the
  scheduler, recurring items and commitments (which read the log) see it;
- the step's own history (`record_history`): `completion_dates`, `last_completed`
  and streaks for a habit or any repeating item; a one-off task is closed
  (`status: completed`), as Home's Done on the task itself would.

A step already done today on its own is not counted again. Skip on the routine
skips its steps for today (log entries only), except steps that already have
their own entry today (the pilot's own record of a step wins). Changing the
routine's status moves the steps with it (entries with `via` are rewritten);
any status other than completed or skipped (partial, missed, ...) records no
steps, because which steps were done is not known.

Steps earn no points of their own: the routine's points cover the routine, and
how points are given is roadmap step 3 (issue 4). Steps get times in the log
only when they are also on today's plan as their own block, so Home does not
show every step as a separate block at the routine's time.

What the steps are (`steps_of`): the routine's own file, else the routine as it
sits on today's day template (inline steps). Nested routines count too (a
microroutine inside a routine is a step, and so are its steps). Only item types
that can be done count (habit, task, and the routine types), each once.

This is one piece of roadmap step 3 ("one record of Done, Skip and missed"):
every completion path calls it, and the one recorder of step 3 will too.
`docs/scheduling/planning_and_tracking_model.md`, proposal D.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import yaml

ROUTINE_TYPES = ("routine", "subroutine", "microroutine")
STEP_TYPES = {"habit", "task", "chore", "routine", "subroutine", "microroutine"}
CARRIED_STATUSES = ("completed", "skipped")
MAX_DEPTH = 8


ONE_OFF_TYPES = {"task", "appointment"}


def _token(value: Any) -> str:
    return str(value or "").strip().lower()


def is_one_off(item_type: Any, data: Optional[Dict[str, Any]]) -> bool:
    """
    Something you finish once: a task or an appointment with no `frequency`
    key. Done closes it (`status: completed`). Anything else (a habit, a
    routine, a timeblock), with or without a frequency, gets history instead
    (issue 53, 2026-12-07: `mark` used to close any item without a `frequency`
    key, so a habit that a goal pushes vanished after its first Done).
    """
    return _token(item_type) in ONE_OFF_TYPES and "frequency" not in (data or {})


def is_routine_type(item_type: Any) -> bool:
    return _token(item_type) in ROUTINE_TYPES


def _read_item(item_type: str, name: str) -> Optional[Dict[str, Any]]:
    try:
        from modules.item_manager import read_item_data
        data = read_item_data(item_type, name)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _children(node: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    children = (node or {}).get("children")
    return [child for child in children if isinstance(child, dict)] if isinstance(children, list) else []


def _template_node(routine_type: str, routine_name: str, schedule_meta: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The routine as it sits on today's day template (inline steps), if it does."""
    record = (schedule_meta or {}).get("day_template") if isinstance(schedule_meta, dict) else None
    template = record.get("template") if isinstance(record, dict) else None
    queue = _children(template if isinstance(template, dict) else None)
    while queue:
        node = queue.pop(0)
        if _token(node.get("name")) == _token(routine_name) and _token(node.get("type")) == _token(routine_type):
            return node
        queue.extend(_children(node))
    return None


def steps_of(routine_type: str, routine_name: str, schedule_meta: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    """
    Every step of a routine, nested steps included, in order, each once:
    [{"type": "habit", "name": "Brush teeth"}, ...].
    """
    own = _children(_read_item(_token(routine_type), routine_name))
    top = own or _children(_template_node(routine_type, routine_name, schedule_meta))
    out: List[Dict[str, str]] = []
    seen = {(_token(routine_type), _token(routine_name))}

    def visit(nodes: List[Dict[str, Any]], depth: int) -> None:
        if depth > MAX_DEPTH:
            return
        for child in nodes:
            child_type = _token(child.get("type"))
            child_name = str(child.get("name") or "").strip()
            if child_type not in STEP_TYPES or not child_name:
                continue
            key = (child_type, child_name.lower())
            if key in seen:
                continue
            seen.add(key)
            out.append({"type": child_type, "name": child_name})
            if child_type in ROUTINE_TYPES:
                inner = _children(child) or _children(_read_item(child_type, child_name))
                visit(inner, depth + 1)

    visit(top, 1)
    return out


def record_history(item_type: str, name: str, date_str: str, *, include_bad: bool = False) -> bool:
    """
    Record that an item was done on `date_str` in its own file, as Home's Done
    does: a repeating item (it has a `frequency`, or it is not a task) gets the
    date in `completion_dates`, `last_completed` and its streaks; a one-off task
    is closed (`status: completed`). A bad habit inside a routine is left alone
    (doing it is an incident, not progress); `mark` on the bad habit itself
    keeps recording it as before (`include_bad`). Returns True when the file changed.

    `commands/mark.py` uses this for repeating items too, so there is one copy.
    Changes against mark's old inline code (2026-12-07): the streak continues
    when the last completion was the day before `date_str` (it compared with the
    day before the real today, wrong only for a date given explicitly, such as
    the calendar's day view), and a second Done on the same day changes nothing
    (it reset the streak to 1). Since issue 30 (2026-12-07) the streak counts the
    item's own turns (weeks for a weekly habit), `recurrence.next_streak`.
    """
    data = _read_item(_token(item_type), name)
    if data is None:
        return False
    if is_one_off(item_type, data):
        if _token(data.get("status")) == "completed":
            return False
        data["status"] = "completed"
        return _write_item(item_type, name, data)
    if _token(data.get("polarity")) == "bad" and not include_bad:
        return False
    dates = list(data.get("completion_dates") or [])
    if date_str in dates:
        return False
    dates.append(date_str)
    data["completion_dates"] = dates
    last = str(data.get("last_completed") or "")
    # The streak counts turns in the item's own rhythm (issue 30, 2026-12-07):
    # weeks for a weekly habit, the listed days for "monday, thursday"; days as
    # before for a daily one; skips stepped over (#63), one free day (#64).
    # Counted from the history at the latest completion (issue 64, 2026-12-08),
    # so a day logged later than it happened (an older date, from the check-in)
    # mends the streak. Before, an older date went into the history only.
    from modules.scheduler import recurrence as Recurrence
    data["current_streak"] = Recurrence.streak_after_done(data, date_str, name=name)
    data["last_completed"] = max(last, date_str) if last else date_str
    if int(data.get("current_streak") or 0) > int(data.get("longest_streak") or 0):
        data["longest_streak"] = data["current_streak"]
    return _write_item(item_type, name, data)


def _write_item(item_type: str, name: str, data: Dict[str, Any]) -> bool:
    try:
        from modules.item_manager import write_item_data
        write_item_data(_token(item_type), name, data)
        return True
    except Exception:
        return False


def _today_plan(date_str: str):
    """(flattened blocks of the plan, the plan's schedule record) for `date_str`."""
    try:
        from modules.scheduler import schedule_path_for_date, load_schedule_payload_for_date, get_flattened_schedule
        path = schedule_path_for_date(date_str)
        if not os.path.exists(path):
            return [], {}
        payload = load_schedule_payload_for_date(date_str, path=path)
        meta = payload.get("schedule") if isinstance(payload, dict) and isinstance(payload.get("schedule"), dict) else {}
        return [b for b in get_flattened_schedule(payload) if isinstance(b, dict) and not b.get("is_buffer")], meta
    except Exception:
        return [], {}


def _hm(value: Any) -> Optional[str]:
    text = str(value or "").strip()
    try:
        return datetime.strptime(text, "%H:%M").strftime("%H:%M")
    except ValueError:
        return None


def _entry_name(key: str, entry: Dict[str, Any]) -> str:
    return _token(entry.get("name") or (str(key).split("@", 1)[0] if "@" in str(key) else key))


def record_routine_steps(
    routine_type: str,
    routine_name: str,
    status: str,
    date_str: Optional[str] = None,
    *,
    routine_start: Optional[str] = None,
) -> List[str]:
    """
    Count a routine's steps for its outcome on `date_str` (see the module text).
    Returns the names of the steps recorded. Does nothing for other item types.
    """
    if not is_routine_type(routine_type) or not str(routine_name or "").strip():
        return []
    status = _token(status)
    date_str = str(date_str or datetime.now().strftime("%Y-%m-%d"))
    try:
        from commands.today import load_completion_payload
        from modules.scheduler import build_block_key
        completion_data, completion_path = load_completion_payload(date_str)
    except Exception:
        return []
    entries = completion_data.setdefault("entries", {})
    if not isinstance(entries, dict):
        return []

    # Entries this routine wrote before are rewritten from scratch.
    ours = [key for key, entry in entries.items()
            if isinstance(entry, dict) and _token(entry.get("via")) == _token(routine_name)]
    for key in ours:
        entries.pop(key, None)

    recorded: List[Dict[str, str]] = []
    if status in CARRIED_STATUSES:
        blocks, meta = _today_plan(date_str)
        own_blocks: Dict[str, Dict[str, Any]] = {}
        for block in blocks:
            own_blocks.setdefault(_token(block.get("name")), block)
        now = datetime.now().isoformat(timespec="seconds")
        for step in steps_of(routine_type, routine_name, meta):
            step_l = step["name"].lower()
            others = [entry for key, entry in entries.items()
                      if isinstance(entry, dict) and _entry_name(key, entry) == step_l]
            if status == "completed" and any(_token(e.get("status")) == "completed" for e in others):
                continue        # done on its own today: counts once
            if status == "skipped" and others:
                continue        # the pilot's own record of this step wins
            block = own_blocks.get(step_l) if _token((own_blocks.get(step_l) or {}).get("type")) == step["type"] else None
            start = _hm((block or {}).get("start_time") or (block or {}).get("ideal_start_time"))
            end = _hm((block or {}).get("end_time") or (block or {}).get("ideal_end_time"))
            key = build_block_key(step["name"], start or _hm(routine_start) or "unscheduled")
            if key in entries:
                # The step's own entry (for example skipped at 16:00) stays as it is.
                key = build_block_key(step["name"], f"via {str(routine_name).strip()}")
            entries[key] = {
                "name": step["name"],
                "status": status,
                "scheduled_start": start,
                "scheduled_end": end,
                "via": str(routine_name).strip(),
                "logged_at": now,
            }
            recorded.append(step)

    if not ours and not recorded:
        return []
    try:
        with open(completion_path, "w", encoding="utf-8") as handle:
            yaml.dump(completion_data, handle, default_flow_style=False, sort_keys=False, allow_unicode=True)
    except Exception:
        return []
    if status == "completed":
        for step in recorded:
            record_history(step["type"], step["name"], date_str)
    return [step["name"] for step in recorded]


def describe(names: List[str], status: str) -> str:
    """One line for the console: what the routine's outcome did to its steps."""
    if not names:
        return ""
    verb = "done" if _token(status) == "completed" else "skipped for today"
    shown = ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
    return f"Also counted {len(names)} step{'s' if len(names) != 1 else ''} as {verb}: {shown}."
