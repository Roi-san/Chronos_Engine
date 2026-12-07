def run_completion_effects(
    item_type: str,
    item_name: str,
    *,
    minutes: int | None = None,
    count_as_completion: bool = True,
    run_milestones: bool = True,
    date_str: str | None = None,
) -> None:
    """
    Shared side effects for completion-style flows.

    - Evaluates commitments (can trigger scripts/rewards/achievements)
    - Optionally evaluates milestones
    - Awards points only when this event counts as a completion, once per item
      per day (`date_str`: the day it was done for; default today; issue 4)

    Used by every path that records a Done since 2026-12-07 (step 3): Home's Done
    (`mark`), `complete`, `did` (also the Yesterday check-in), Start day (the
    timer) and the Habit Tracker widget (`record_done` below).
    """
    try:
        from modules.commitment import main as CommitmentModule  # type: ignore
        CommitmentModule.evaluate_and_trigger()
    except Exception as e:
        print(f"Warning: Could not evaluate commitments: {e}")

    if run_milestones:
        try:
            from modules.milestone import main as MilestoneModule  # type: ignore
            MilestoneModule.evaluate_and_update_milestones()
        except Exception:
            pass

    if not count_as_completion:
        return

    try:
        from utilities import points as Points
        pts = Points.award_on_complete(
            item_type,
            item_name,
            minutes=minutes if isinstance(minutes, int) else None,
            date_str=date_str,
        )
        if isinstance(pts, int) and pts > 0:
            print(f"+{pts} points awarded.")
    except Exception:
        pass


def record_done(item_type: str, item_name: str, date_str: str, *, minutes: int | None = None) -> bool:
    """
    Record a Done that has no block on the plan (the Habit Tracker widget): the
    item's own history (`routine_steps.record_history`: completion dates, streaks
    counted in its turns, a one-off closed), then the follow-ups above. A block
    on the plan goes through `mark` instead, which also writes the day's log.
    Returns True when the history changed.
    """
    from utilities import routine_steps as RoutineSteps
    changed = RoutineSteps.record_history(item_type, item_name, date_str)
    run_completion_effects(
        item_type,
        item_name,
        minutes=minutes,
        count_as_completion=True,
        run_milestones=True,
        date_str=date_str,
    )
    return changed
