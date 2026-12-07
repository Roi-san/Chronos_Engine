"""Lived week: print what is on disk for one date (scratch tool)."""
import glob, os, sys
import yaml

EXP, DAY = sys.argv[1], sys.argv[2]
U = os.path.join(EXP, "user")


def load(p):
    try:
        with open(p, encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    except FileNotFoundError:
        return None


sched = load(os.path.join(U, "schedules", f"schedule_{DAY}.yml"))
print(f"== disk {DAY}")
if not sched:
    print("  plan: (none)")
else:
    s = sched.get("schedule", sched)
    rows = []

    def walk(blocks, depth=0):
        for b in blocks or []:
            kids = b.get("children")
            if kids and not b.get("routine_unit"):
                walk(kids, depth + 1)
            else:
                rows.append(f"{b.get('start_time')}-{b.get('end_time')} {b.get('name')} [{b.get('type')}]")

    walk((s.get("conceptual_schedule") or {}).get("conceptual_blocks"))
    print("  plan:", " | ".join(rows))
    br = s.get("breathing_room") or {}
    print("  layout:", br.get("layout"), "shared:", br.get("spare_shared_minutes"))
    miss = (s.get("missed") or {}).get("items") or []
    if miss:
        print("  missed:", ", ".join(f"{m.get('name')} {m.get('slot')}" for m in miss))
    np = s.get("not_placed") or []
    if np:
        print("  not_placed:", ", ".join(f"{n.get('name')} ({n.get('reason')})" for n in np if isinstance(n, dict)))
comp = load(os.path.join(U, "schedules", "completions", f"{DAY}.yml")) or {}
ent = comp.get("entries") if isinstance(comp, dict) else None
ent = ent if ent is not None else comp
if isinstance(ent, dict):
    print("  log:", "; ".join(f"{k.split('@')[0]}={v.get('status') if isinstance(v, dict) else v}" for k, v in ent.items()))
else:
    print("  log:", ent)
for kind in ("habits", "tasks", "goals", "milestones", "commitments", "appointments"):
    for p in sorted(glob.glob(os.path.join(U, kind, "*.yml"))):
        d = load(p) or {}
        keys = ("status", "due_date", "date", "time", "current_streak", "longest_streak", "last_completed", "completion_dates", "frequency", "when")
        bits = [f"{k}={d.get(k)}" for k in keys if d.get(k) not in (None, "", [])]
        print(f"  {kind[:-1]} {d.get('name')}: {' '.join(bits)}")
pts = load(os.path.join(U, "data", "points.yml")) or load(os.path.join(U, "points.yml"))
if pts is None:
    for p in glob.glob(os.path.join(U, "**", "points.yml"), recursive=True):
        pts = load(p)
        break
if isinstance(pts, dict):
    print("  points balance:", pts.get("balance"), "entries:", len(pts.get("history") or pts.get("ledger") or []))
