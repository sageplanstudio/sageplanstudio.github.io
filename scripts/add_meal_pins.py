"""Adds the 40 budget-meal carousels to the 2027 plan.

Every 3rd day from 2027-01-05, the evening carousel (slot 2) is replaced by a
budget-meal carousel. Quote pins are not touched. Safe to run twice.
Also adds the topics m1-m8 to scripts/topics.py so the skip list and the
monthly report know them.

Run from the repo root:  python scripts/add_meal_pins.py
"""
import json, datetime as dt, re, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
plan_path = ROOT / "pins" / "plan_2027.json"
plan = json.loads(plan_path.read_text(encoding="utf-8"))
meal = json.loads((ROOT / "pins" / "meal_pins.json").read_text(encoding="utf-8"))
by_name = {m["c"]: m for m in meal}
order = [f"m{t}-v{v}" for v in range(1, 6) for t in range(1, 9)]  # spreads topics and colours

start, end = dt.date(2027, 1, 5), dt.date(2027, 12, 31)
d, k, changed = start, 0, 0
while d <= end:
    key = d.isoformat()
    if key in plan and len(plan[key]) >= 2:
        new = by_name[order[k % len(order)]]
        if plan[key][1].get("c") != new["c"]:
            plan[key][1] = new; changed += 1
        k += 1
    d += dt.timedelta(days=3)
plan_path.write_text(json.dumps(plan, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"meal carousels scheduled: {k} slots ({changed} changed)")

tp = ROOT / "scripts" / "topics.py"
src = tp.read_text(encoding="utf-8")
if '"m1"' not in src:
    add = '''    "m1": ("meals-week-of-dinners", "Budget meals: a week of cheap dinners"),
    "m2": ("meals-grocery-bill", "Budget meals: cut your grocery bill"),
    "m3": ("meals-pantry-staples", "Budget meals: pantry staples"),
    "m4": ("meals-meal-prep", "Budget meals: meal prep on a budget"),
    "m5": ("meals-protein-swaps", "Budget meals: cheap protein swaps"),
    "m6": ("meals-meal-plan-15", "Budget meals: meal plan in 15 minutes"),
    "m7": ("meals-freezer", "Budget meals: freezer-friendly meals"),
    "m8": ("meals-leftovers", "Budget meals: make food go further"),
'''
    src = re.sub(r'(CAROUSELS = \{\n(?:.*\n)*?)(\})', lambda m: m.group(1) + add + m.group(2), src, count=1)
    tp.write_text(src, encoding="utf-8")
    print("topics.py: added m1-m8")
