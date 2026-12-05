#!/usr/bin/env python3
"""Sage & Plan Studio - monthly Pinterest report.

Runs on the 1st of each month from GitHub Actions. For every pin in state/posted.json it
asks Pinterest for last month's impressions, saves and clicks, groups them by topic (see
topics.py), and opens a GitHub issue with the results, which GitHub emails to you.

Environment: the same Pinterest secrets as post_pins.py, plus
  ISSUE_TOKEN    token allowed to open issues (the workflow's GITHUB_TOKEN)
  REPORT_MONTH   e.g. 2027-01 to report on a given month (default: last month)
  DRY_RUN=true   print the report instead of opening an issue
"""
import json
import os
import subprocess
import sys
import time
import urllib.parse
from collections import defaultdict
from datetime import date, datetime, timedelta

import post_pins as pp
from topics import CAROUSELS, QUOTES, is_skipped, read_skip, topic_of

HISTORY_FILE = pp.ROOT / "state" / "report_history.json"
METRICS = ["IMPRESSION", "SAVE", "OUTBOUND_CLICK", "PIN_CLICK"]
MIN_IMPRESSIONS_TO_JUDGE = 300  # a topic needs at least this many views before it's called a flop


def month_range(ym):
    first = date.fromisoformat(ym + "-01")
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, nxt - timedelta(days=1)


def find_summary(obj):
    """Pinterest wraps the numbers in {"all": {"summary_metrics": {...}, "daily_metrics": [...]}}."""
    if isinstance(obj, dict):
        if isinstance(obj.get("summary_metrics"), dict):
            return obj["summary_metrics"]
        if isinstance(obj.get("daily_metrics"), list):
            total = defaultdict(float)
            for day in obj["daily_metrics"]:
                for k, v in (day.get("metrics") or {}).items():
                    if isinstance(v, (int, float)):
                        total[k] += v
            return dict(total)
        for v in obj.values():
            found = find_summary(v)
            if found is not None:
                return found
    return None


def pin_metrics(token, pin_id, start, end):
    q = urllib.parse.urlencode({"start_date": start.isoformat(), "end_date": end.isoformat(),
                                "metric_types": ",".join(METRICS), "app_types": "ALL",
                                "split_field": "NO_SPLIT"})
    status, text = pp.http("GET", f"{pp.API}/v5/pins/{pin_id}/analytics?{q}",
                           headers={"Authorization": f"Bearer {token}"})
    if status != 200:
        return None, f"{status}: {text[:120]}"
    s = find_summary(json.loads(text)) or {}
    return {m: int(s.get(m, 0) or 0) for m in METRICS}, None


def fmt(n):
    return f"{n:,}"


def change(now, before):
    if before is None:
        return ""
    if before == 0:
        return " (new)" if now else ""
    pct = round((now - before) * 100 / before)
    return f" ({'+' if pct >= 0 else ''}{pct}% vs last month)"


def build_report(ym, start, end, rows, skipped_count, errors, upcoming, prev, skip):
    tot = {m: sum(r["m"][m] for r in rows) for m in METRICS}
    by_topic = defaultdict(lambda: {"pins": 0, **{m: 0 for m in METRICS}})
    for r in rows:
        t = by_topic[r["topic"]]
        t["pins"] += 1
        t["label"] = r["label"]
        for m in METRICS:
            t[m] += r["m"][m]
    rank = sorted(by_topic.items(), key=lambda kv: (-kv[1]["OUTBOUND_CLICK"], -kv[1]["SAVE"], -kv[1]["IMPRESSION"]))

    L = [f"# Pinterest report: {datetime.strptime(ym, '%Y-%m'):%B %Y}", ""]
    L.append(f"Numbers for **{start:%d %b} – {end:%d %b %Y}**, for every pin the robot has posted so far "
             f"({len(rows)} pins measured).")
    L.append("")
    L.append("| | This month |")
    L.append("| --- | --- |")
    L.append(f"| Impressions (times people saw your pins) | {fmt(tot['IMPRESSION'])}{change(tot['IMPRESSION'], prev and prev.get('IMPRESSION'))} |")
    L.append(f"| Saves | {fmt(tot['SAVE'])}{change(tot['SAVE'], prev and prev.get('SAVE'))} |")
    L.append(f"| Outbound clicks (people sent to Gumroad) | {fmt(tot['OUTBOUND_CLICK'])}{change(tot['OUTBOUND_CLICK'], prev and prev.get('OUTBOUND_CLICK'))} |")
    L.append(f"| Pin clicks (opened the pin) | {fmt(tot['PIN_CLICK'])}{change(tot['PIN_CLICK'], prev and prev.get('PIN_CLICK'))} |")
    L.append("")
    if not rows:
        L.append("No posted pins to measure yet.")
        return "\n".join(L), tot

    L.append("## Topics, best first")
    L.append("Ranked by outbound clicks, then saves. *Clicks per 1,000 views* compares topics fairly "
             "when some were shown more than others.")
    L.append("")
    L.append("| # | Topic | Pins | Views | Saves | Clicks | Clicks per 1,000 views |")
    L.append("| --- | --- | --- | --- | --- | --- | --- |")
    for i, (name, t) in enumerate(rank, 1):
        rate = f"{t['OUTBOUND_CLICK'] * 1000 / t['IMPRESSION']:.1f}" if t["IMPRESSION"] else "–"
        L.append(f"| {i} | {t['label']} (`{name}`) | {t['pins']} | {fmt(t['IMPRESSION'])} | {fmt(t['SAVE'])} | "
                 f"{fmt(t['OUTBOUND_CLICK'])} | {rate} |")
    L.append("")

    best = sorted(rows, key=lambda r: (-r["m"]["OUTBOUND_CLICK"], -r["m"]["SAVE"], -r["m"]["IMPRESSION"]))[:5]
    L.append("## 5 best pins")
    for r in best:
        L.append(f"- [{r['title']}](https://www.pinterest.com/pin/{r['pin_id']}/) · `{r['code']}` · "
                 f"{fmt(r['m']['OUTBOUND_CLICK'])} clicks, {fmt(r['m']['SAVE'])} saves, {fmt(r['m']['IMPRESSION'])} views")
    L.append("")

    avg_save_rate = tot["SAVE"] / tot["IMPRESSION"] if tot["IMPRESSION"] else 0

    def flop(name, t):
        if t["pins"] < 3 or t["IMPRESSION"] < MIN_IMPRESSIONS_TO_JUDGE or t["OUTBOUND_CLICK"] > 0 or name in skip:
            return False
        if name.startswith("quotes-"):  # quotes are for saves: only a flop if saves are below average too
            return t["SAVE"] / t["IMPRESSION"] < avg_save_rate
        return True

    flops = [(n, t) for n, t in rank if flop(n, t)]
    L.append("## Suggested for your skip list")
    if flops:
        L.append(f"These topics were seen at least {MIN_IMPRESSIONS_TO_JUDGE} times but sent nobody to your shop "
                 "(quote topics are only listed if their saves were below average too). "
                 "If you agree, copy these lines into `pins/skip.txt`:")
        L.append("")
        L.append("```")
        L.extend(n for n, _ in flops)
        L.append("```")
    else:
        L.append(f"Nothing yet. A topic is only suggested once it has 3+ pins measured, at least "
                 f"{MIN_IMPRESSIONS_TO_JUDGE} views and still zero clicks. Early months are too small to judge.")
    L.append("")

    L.append("## Coming up next month")
    if upcoming:
        items = sorted(upcoming.items(), key=lambda kv: -kv[1])
        L.append(f"{sum(upcoming.values())} pins scheduled. Most frequent: "
                 + ", ".join(f"{lab} ×{n}" for lab, n in items[:8])
                 + (f", and {len(items) - 8} more topics." if len(items) > 8 else "."))
    else:
        L.append("Nothing scheduled (the 2027 schedule ends on 31 December).")
    L.append("")
    notes = []
    if skipped_count:
        notes.append(f"{skipped_count} {'pins were' if skipped_count != 1 else 'pin was'} skipped last month because of `skip.txt`.")
    if errors:
        notes.append(f"{len(errors)} pin{'s' if len(errors) != 1 else ''} had no stats (often a pin deleted on Pinterest): "
                     + ", ".join(f"`{c}`" for c in errors[:10]) + ("…" if len(errors) > 10 else ""))
    notes.append("Pinterest's numbers for the last 2 days of the month may still grow. Small numbers in the first "
                 "months are normal: Pinterest pins often take weeks to get going.")
    L.append("## Notes")
    L.extend(f"- {n}" for n in notes)
    L.append("")
    L.append("_To act on this: open `pins/skip.txt` on GitHub, click the pencil, paste the topic names on new "
             "lines at the bottom, then Commit changes._")
    return "\n".join(L), tot


def main():
    dry = os.environ.get("DRY_RUN", "").lower() == "true"
    today = datetime.now(pp.TZ).date()
    ym = os.environ.get("REPORT_MONTH", "").strip() or (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    start, end = month_range(ym)
    end = min(end, today - timedelta(days=1))
    if start < today - timedelta(days=89):
        sys.exit(f"Pinterest only keeps stats for the last 90 days; {ym} is too old.")

    plan = json.loads(pp.PLAN_FILE.read_text())
    state = json.loads(pp.STATE_FILE.read_text()) if pp.STATE_FILE.exists() else {}
    skip = read_skip(pp.SKIP_FILE)
    history = json.loads(HISTORY_FILE.read_text()) if HISTORY_FILE.exists() else {}
    prev_ym = (start - timedelta(days=1)).strftime("%Y-%m")

    posted, skipped_count = [], 0
    for key, rec in sorted(state.items()):
        d, slot = key.split("#")
        if rec.get("skipped"):
            if d.startswith(ym):
                skipped_count += 1
            continue
        if d > end.isoformat() or not rec.get("pin_id"):
            continue
        e = plan[d][int(slot)]
        topic, label = topic_of(e)
        posted.append({"key": key, "pin_id": rec["pin_id"], "code": e["c"], "title": e["t"],
                       "topic": topic, "label": label})

    nstart, nend = month_range((end.replace(day=28) + timedelta(days=4)).strftime("%Y-%m"))
    upcoming = defaultdict(int)
    for d, es in plan.items():
        if nstart.isoformat() <= d <= nend.isoformat():
            for e in es:
                if not is_skipped(e, skip):
                    upcoming[topic_of(e)[1]] += 1

    rows, errors = [], []
    if posted:
        token = pp.access_token()
        for p in posted:
            m, err = pin_metrics(token, p["pin_id"], start, end)
            if m is None:
                errors.append(p["code"])
                pp.log(f"No stats for {p['code']} ({err})")
            else:
                rows.append({**p, "m": m})
            time.sleep(0.2)

    body, tot = build_report(ym, start, end, rows, skipped_count, errors, upcoming, history.get(prev_ym), skip)
    title = f"Pinterest report: {datetime.strptime(ym, '%Y-%m'):%B %Y}"
    if dry:
        pp.log(body)
        return 0

    history[ym] = tot
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(history, indent=1, sort_keys=True) + "\n")
    env = {**os.environ, "GH_TOKEN": os.environ.get("ISSUE_TOKEN", "")}
    res = subprocess.run(["gh", "issue", "create", "--repo", os.environ.get("GITHUB_REPOSITORY", ""),
                          "--title", title, "--body-file", "-"],
                         input=body, text=True, capture_output=True, env=env)
    if res.returncode != 0:
        pp.log(body)
        sys.exit(f"Couldn't open the report issue: {res.stderr.strip()[:300]}")
    pp.log(f"Report opened: {res.stdout.strip()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
