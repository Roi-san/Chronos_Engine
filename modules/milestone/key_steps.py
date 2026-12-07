"""
A milestone's key steps become tasks (decision D10, the pilot 2026-12-07).

Goal Planning lets you write a milestone's key steps, one per line. Each step
whose "Make it a task" box is ticked (all are, by default) becomes a task:

- linked to the milestone and its goal (`milestone`, `goal`), so the goal's push
  brings it into the plan (direction.py: "linked directly" and through the
  milestone's checklist, with the milestone's date);
- with no made-up date (the date stays the milestone's and the goal's);
- `status: pending`, `created` today.

The milestone then measures itself from its steps: `criteria` becomes a
checklist of those tasks (`modules/milestone/main.py` counts a task as done when
its status is completed), so finishing them moves the milestone and the goal.
The free-text measure Goal Planning used to write into `criteria` (nothing could
count it, issue 41b) moves to `metric` and stays a note.

Names: a task that already has the step's name is linked (not duplicated) when it
has no goal or this goal, and keeps its own fields (a date, a length); when it
belongs to another goal, the new task is called "<step> (<milestone>)". A
milestone that already counts something (`criteria.count`) keeps counting it; the
step tasks go into its `links` instead (direction still pushes them). An unticked
step is not a task; unticking one later takes it out of the checklist and leaves
the task as it is (delete it by hand if it is not wanted).

Called by Goal Planning through `/api/milestone/key_steps` after it saves the
milestone. `docs/scheduling/planning_and_tracking_model.md`, proposal E.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from modules.item_manager import read_item_data, write_item_data


def _token(value: Any) -> str:
    return str(value or "").strip().lower()


def _clean_steps(steps: List[Any]) -> List[str]:
    out: List[str] = []
    for step in steps or []:
        text = " ".join(str(step or "").split())
        if text and _token(text) not in {_token(s) for s in out}:
            out.append(text)
    return out


def _is_step_task_of(link: Dict[str, Any], milestone_name: str) -> bool:
    if _token(link.get("type")) != "task":
        return False
    data = read_item_data("task", str(link.get("name") or "")) or {}
    return _token(data.get("milestone")) == _token(milestone_name)


def _task_for_step(step: str, milestone: str, goal: str, created: List[str], linked: List[str]) -> Optional[str]:
    """The task that stands for `step`: an existing one linked, or a new one. Returns its name."""
    for name in (step, f"{step} ({milestone})"):
        existing = read_item_data("task", name)
        if existing is None:
            write_item_data("task", name, {
                "name": name,
                "type": "task",
                "status": "pending",
                "goal": goal,
                "milestone": milestone,
                "created": datetime.now().strftime("%Y-%m-%d"),
            })
            created.append(name)
            return name
        own_goal = _token(existing.get("goal"))
        if own_goal and own_goal != _token(goal):
            continue        # another goal's task: try the milestone's own name
        changed = False
        if not own_goal:
            existing["goal"] = goal
            changed = True
        if not _token(existing.get("milestone")):
            existing["milestone"] = milestone
            changed = True
        if changed:
            write_item_data("task", name, existing)
            linked.append(name)
        return name
    return None


def sync_key_step_tasks(milestone_name: str, goal_name: str, steps: List[Any], *, skip: Optional[List[Any]] = None) -> Dict[str, Any]:
    """
    Make the ticked key steps of a milestone into tasks and the milestone's checklist.
    `skip` lists the steps whose "Make it a task" box is not ticked.
    Returns {"tasks": [...], "created": [...], "linked": [...], "error": str?}.
    """
    milestone_name = str(milestone_name or "").strip()
    goal_name = str(goal_name or "").strip()
    milestone = read_item_data("milestone", milestone_name) if milestone_name else None
    if not isinstance(milestone, dict):
        return {"tasks": [], "created": [], "linked": [], "error": f"Milestone '{milestone_name}' not found."}
    goal_name = goal_name or str(milestone.get("goal") or "").strip()
    skipped = {_token(s) for s in (skip or [])}
    wanted = [step for step in _clean_steps(steps) if _token(step) not in skipped]

    created: List[str] = []
    linked: List[str] = []
    tasks: List[str] = []
    for step in wanted:
        name = _task_for_step(step, milestone_name, goal_name, created, linked)
        if name and _token(name) not in {_token(t) for t in tasks}:
            tasks.append(name)

    refs = [{"type": "task", "name": name} for name in tasks]
    criteria = milestone.get("criteria")
    if isinstance(criteria, str):
        # Goal Planning's text measure: a note, not something Chronos can count.
        if criteria.strip() and not str(milestone.get("metric") or "").strip():
            milestone["metric"] = criteria.strip()
        criteria = None
        milestone.pop("criteria", None)
    # Whatever is not one of this milestone's step tasks (a checklist item or link
    # made by hand) stays; the step tasks are replaced by the ones ticked now.
    if isinstance(criteria, dict) and "count" in criteria:
        kept = [link for link in (milestone.get("links") or [])
                if isinstance(link, dict) and not _is_step_task_of(link, milestone_name)]
        milestone["links"] = kept + refs
    else:
        old = ((criteria or {}).get("checklist") or {}) if isinstance(criteria, dict) else {}
        kept = [item for item in (old.get("items") or [])
                if isinstance(item, dict) and not _is_step_task_of(item, milestone_name)
                and _token(item.get("name")) not in {_token(t) for t in tasks}]
        items = kept + refs
        if items:
            milestone["criteria"] = {"checklist": {"items": items, "require": old.get("require") or "all"}}
        else:
            milestone.pop("criteria", None)     # nothing to count: completed by hand

    write_item_data("milestone", milestone_name, milestone)
    try:
        from modules.milestone import main as MilestoneModule
        MilestoneModule.evaluate_and_update_milestones()
    except Exception:
        pass
    return {"tasks": tasks, "created": created, "linked": linked}
