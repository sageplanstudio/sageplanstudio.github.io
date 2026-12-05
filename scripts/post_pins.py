#!/usr/bin/env python3
"""Sage & Plan Studio - posts the day's scheduled Pinterest pins.

Runs every hour from GitHub Actions. Each day in pins/plan_2027.json has up to two pins:
slot 0 (motivation quote) is due from 14:00 and slot 1 (carousel) from 20:00, Tirana time.
Any slot that is due today and not yet in state/posted.json gets posted, so a late or
skipped run catches up the same day and a repeated run never posts twice.

Environment:
  PINTEREST_APP_ID, PINTEREST_APP_SECRET, PINTEREST_REFRESH_TOKEN  (GitHub secrets)
  GH_TOKEN            token allowed to write this repo's secrets (Pinterest rotates the
                      refresh token on every refresh, so the new one must be saved)
  GITHUB_REPOSITORY   set by GitHub Actions
  DRY_RUN=true        only print what would be posted
  AT=2027-01-04T21:00 pretend it's this Tirana time (dry runs only)
Standard library only.
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from topics import is_skipped, read_skip

ROOT = Path(__file__).resolve().parent.parent
PLAN_FILE = ROOT / "pins" / "plan_2027.json"
SKIP_FILE = ROOT / "pins" / "skip.txt"
STATE_FILE = ROOT / "state" / "posted.json"
TZ = ZoneInfo("Europe/Tirane")
SLOTS = [(14, 0), (20, 0)]  # slot 0 = quote, slot 1 = carousel
API = os.environ.get("PINTEREST_API_BASE", "https://api.pinterest.com").rstrip("/")


def log(msg):
    print(msg, flush=True)


def mask(value):
    if value and os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::add-mask::{value}", flush=True)


def image_url(i):
    return i if i.startswith("http") else f"https://lh3.googleusercontent.com/d/{i}"


def pin_body(e):
    if isinstance(e["i"], list):
        media = {"source_type": "multiple_image_urls",
                 "items": [{"url": image_url(i), "title": e["t"], "link": e["l"]} for i in e["i"]]}
    else:
        media = {"source_type": "image_url", "url": image_url(e["i"])}
    return {"board_id": e["b"], "title": e["t"], "description": e["d"], "link": e["l"],
            "alt_text": e["t"], "media_source": media}


def http(method, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode(errors="replace")


def save_secret(name, value):
    repo = os.environ.get("GITHUB_REPOSITORY")
    if os.environ.get("SKIP_SECRET_SAVE") == "true":  # local tests only
        log(f"(test) would save secret {name}")
        return
    if not repo or not os.environ.get("GH_TOKEN"):
        sys.exit(f"Cannot save the new {name}: GH_TOKEN or GITHUB_REPOSITORY is missing. "
                 "Add the GH_PAT secret (see SETUP.md).")
    res = subprocess.run(["gh", "secret", "set", name, "--repo", repo],
                         input=value, text=True, capture_output=True)
    if res.returncode != 0:
        sys.exit(f"Saving the new {name} failed: {res.stderr.strip()[:300]}\n"
                 "The old refresh token is already used up. Run scripts/get_token.py again.")


def access_token():
    app_id = os.environ.get("PINTEREST_APP_ID")
    secret = os.environ.get("PINTEREST_APP_SECRET")
    refresh = os.environ.get("PINTEREST_REFRESH_TOKEN")
    if not (app_id and secret and refresh):
        sys.exit("Missing Pinterest secrets. Run scripts/get_token.py first (see SETUP.md).")
    basic = base64.b64encode(f"{app_id}:{secret}".encode()).decode()
    status, text = http("POST", f"{API}/v5/oauth/token",
                        urllib.parse.urlencode({"grant_type": "refresh_token",
                                                "refresh_token": refresh}).encode(),
                        {"Authorization": f"Basic {basic}",
                         "Content-Type": "application/x-www-form-urlencoded"})
    if status != 200:
        sys.exit(f"Pinterest token refresh failed ({status}): {text[:300]}\n"
                 "If the refresh token expired or was used up, run scripts/get_token.py again.")
    data = json.loads(text)
    mask(data.get("access_token"))
    new_refresh = data.get("refresh_token")
    if new_refresh and new_refresh != refresh:
        mask(new_refresh)
        save_secret("PINTEREST_REFRESH_TOKEN", new_refresh)
        log("Saved the new Pinterest refresh token.")
    days = data.get("refresh_token_expires_in")
    if days:
        log(f"Refresh token valid for {int(days) // 86400} more days.")
    return data["access_token"]


def main():
    dry = os.environ.get("DRY_RUN", "").lower() == "true"
    if os.environ.get("TEST_POST", "").lower() == "true":
        # Post one quote pin now, to test the login (and for Pinterest's demo video). Not logged.
        e = json.loads(PLAN_FILE.read_text())["2027-01-04"][0]
        if dry:
            log(f"[dry run] test post {e['c']}: {e['t']}")
            return 0
        token = access_token()
        status, text = http("POST", f"{API}/v5/pins", json.dumps(pin_body(e)).encode(),
                            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        if status in (200, 201):
            log(f"Test pin posted: https://www.pinterest.com/pin/{json.loads(text).get('id')}/ "
                "(delete it on Pinterest afterwards)")
            return 0
        log(f"Test pin FAILED ({status}): {text[:400]}")
        return 1
    at = os.environ.get("AT", "").strip()
    if at and not dry:
        sys.exit("AT can only be used with a dry run.")
    now = datetime.fromisoformat(at).replace(tzinfo=TZ) if at else datetime.now(TZ)
    date = now.date().isoformat()

    manual = ROOT / "pins" / "manual_until.txt"  # dates you scheduled by hand with the backup files
    if manual.exists():
        until = manual.read_text().split("#", 1)[0].strip()
        if until and date <= until:
            log(f"{date} is covered by the manual backup (pins/manual_until.txt says {until}). Nothing to do.")
            return 0

    plan = json.loads(PLAN_FILE.read_text())
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    entries = plan.get(date) or []

    due = []
    for slot, (h, m) in enumerate(SLOTS):
        if slot < len(entries) and entries[slot] and now >= now.replace(hour=h, minute=m, second=0, microsecond=0):
            key = f"{date}#{slot}"
            if key not in state:
                due.append((slot, key, entries[slot]))

    log(f"Tirana time {now:%Y-%m-%d %H:%M}. Scheduled today: {len(entries)}. Due now: {len(due)}.")
    if not due:
        return 0

    skip = read_skip(SKIP_FILE)
    to_post = []
    for slot, key, e in due:
        if is_skipped(e, skip):
            log(f"Skipped {key} {e['c']} (in skip.txt): {e['t']}")
            if not dry:
                state[key] = {"pin": e["c"], "skipped": True,
                              "posted_at": datetime.now(TZ).isoformat(timespec="seconds")}
                STATE_FILE.parent.mkdir(exist_ok=True)
                STATE_FILE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
        else:
            to_post.append((slot, key, e))
    if not to_post:
        return 0

    if dry:
        for slot, key, e in to_post:
            log(f"[dry run] {key} {e['c']}: {e['t']}")
            log(json.dumps(pin_body(e), ensure_ascii=False, indent=1)[:1500])
        return 0

    token = access_token()
    failed = 0
    for slot, key, e in to_post:
        status, text = http("POST", f"{API}/v5/pins",
                            json.dumps(pin_body(e)).encode(),
                            {"Authorization": f"Bearer {token}",
                             "Content-Type": "application/json"})
        if status in (200, 201):
            pin_id = str(json.loads(text).get("id", ""))
            state[key] = {"pin": e["c"], "pin_id": pin_id,
                          "posted_at": datetime.now(TZ).isoformat(timespec="seconds")}
            STATE_FILE.parent.mkdir(exist_ok=True)
            STATE_FILE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
            log(f"Posted {key} {e['c']}: https://www.pinterest.com/pin/{pin_id}/")
        else:
            failed += 1
            log(f"FAILED {key} {e['c']} ({status}): {text[:400]}")
        time.sleep(3)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
