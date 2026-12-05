#!/usr/bin/env python3
"""Backup for manual posting if the GitHub robot can't post (e.g. Pinterest hasn't approved the app).

    python scripts/make_backup.py 2027-01            # a whole month
    python scripts/make_backup.py 2027-01-04 2027-01-31   # a date range

Creates a folder backup/<name>/ with:
  quotes.csv         Pinterest bulk upload file for the quote pins (scheduled 14:00 Tirana time)
  tips-covers.csv    bulk upload file posting each carousel's first slide as a single pin (20:00),
                     using a version without the "swipe" line where one exists (pins/s/)
  carousels.html     checklist to build the real carousels by hand, if your account can
Pins in pins/skip.txt are left out. Pinterest bulk upload: Settings > Bulk create Pins.
Standard library only.
"""
import csv
import html
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from topics import is_skipped, read_skip  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Europe/Tirane")
BOARDS = {
    "225391225040602448": "Digital Planner 2027",
    "225391225040605206": "Goal Setting & New Year Reset",
    "225391225040605205": "Money Saving & Budget Tips",
    "225391225040605208": "Planning & Productivity Tips",
    "225391225040602851": "Study Tips & Student Planner",
}
SLOT_HOUR = {0: 14, 1: 20}
COLS = ["Title", "Media URL", "Pinterest board", "Thumbnail", "Description", "Link", "Publish date", "Keywords"]


def img(i):
    return i if i.startswith("http") else f"https://lh3.googleusercontent.com/d/{i}"


def utc_stamp(d, hour):
    local = datetime.combine(d, datetime.min.time()).replace(hour=hour, tzinfo=TZ)
    return local.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S")


def keywords(desc):
    return ", ".join(t.lstrip("#") for t in re.findall(r"#\w+", desc))


def row(e, d, hour, media):
    return {"Title": e["t"][:100], "Media URL": media, "Pinterest board": BOARDS[e["b"]], "Thumbnail": "",
            "Description": e["d"][:500], "Link": e["l"], "Publish date": utc_stamp(d, hour),
            "Keywords": keywords(e["d"])}


def main():
    a = sys.argv[1:]
    if len(a) == 1 and re.fullmatch(r"\d{4}-\d{2}", a[0]):
        start = date.fromisoformat(a[0] + "-01")
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        name = a[0]
    elif len(a) == 2:
        start, end = date.fromisoformat(a[0]), date.fromisoformat(a[1])
        name = f"{start}_to_{end}"
    else:
        sys.exit(__doc__)

    plan = json.loads((ROOT / "pins" / "plan_2027.json").read_text())
    skip = read_skip(ROOT / "pins" / "skip.txt")
    quotes, covers, cards, skipped, no_clean = [], [], [], 0, []
    d = start
    while d <= end:
        for slot, e in enumerate(plan.get(d.isoformat(), [])):
            if is_skipped(e, skip):
                skipped += 1
                continue
            if isinstance(e["i"], list):
                single = {**e, "d": e["d"].replace("Swipe through all the tips and save this for later.",
                                                   "Save this for later.")}
                first = e["i"][0]
                clean = ROOT / "pins" / "s" / first.rsplit("/", 1)[-1]
                if clean.exists():  # cover without the "swipe" line, made for single-image use
                    first = f"https://sageplanstudio.github.io/pins/s/{clean.name}"
                else:
                    no_clean.append(d)
                covers.append(row(single, d, SLOT_HOUR[slot], img(first)))
                cards.append((d, e))
            else:
                quotes.append(row(e, d, SLOT_HOUR[slot], img(e["i"])))
        d += timedelta(days=1)

    out = ROOT / "backup" / name
    out.mkdir(parents=True, exist_ok=True)
    for fname, rows in (("quotes.csv", quotes), ("tips-covers.csv", covers)):
        with open(out / fname, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            w.writerows(rows)

    blocks = []
    for d, e in cards:
        imgs = "".join(f'<a href="{img(i)}" download target="_blank"><img src="{img(i)}" loading="lazy" alt="slide {n}"></a>'
                       for n, i in enumerate(e["i"], 1))
        blocks.append(f"""<section><label><input type="checkbox"> <b>{d:%a %d %b}</b> · 20:00 · {html.escape(BOARDS[e['b']])}</label>
<div class="imgs">{imgs}</div>
<p class="f"><span>Title</span><input readonly value="{html.escape(e['t'])}"><button>Copy</button></p>
<p class="f"><span>Description</span><textarea readonly>{html.escape(e['d'])}</textarea><button>Copy</button></p>
<p class="f"><span>Link</span><input readonly value="{html.escape(e['l'])}"><button>Copy</button></p></section>""")
    (out / "carousels.html").write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Carousels {name}</title>
<style>body{{font-family:Helvetica,Arial,sans-serif;background:#f4f1ea;color:#2f3a2f;max-width:900px;margin:0 auto;padding:24px}}
h1{{font-family:Georgia,serif;font-weight:normal}}section{{background:#fff;border:1px solid #d6ddd2;border-radius:10px;padding:14px 16px;margin:14px 0}}
.imgs{{display:flex;gap:8px;margin:10px 0;overflow-x:auto}}.imgs img{{height:150px;border-radius:6px;border:1px solid #ddd}}
.f{{display:flex;gap:8px;align-items:flex-start;margin:6px 0}}.f span{{width:90px;font-size:.85rem;color:#666;padding-top:6px}}
.f input,.f textarea{{flex:1;font:inherit;padding:6px;border:1px solid #ccc;border-radius:6px}}.f textarea{{height:70px}}
button{{background:#7d9478;color:#fff;border:0;border-radius:6px;padding:6px 12px;cursor:pointer}}</style></head><body>
<h1>Carousels to post by hand: {name}</h1>
<p>{len(cards)} carousels. For each one: download the 5 slides (click each image), create a Pin with all 5 images as a carousel,
copy the title, description and link, choose the board and schedule it for the date shown. Tick the box when done.</p>
{''.join(blocks)}
<script>document.querySelectorAll('.f button').forEach(b=>b.onclick=()=>{{navigator.clipboard.writeText(b.previousElementSibling.value);b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1200)}});</script>
</body></html>""", encoding="utf-8")

    print(f"Wrote backup/{name}/: {len(quotes)} quote pins, {len(covers)} tip pins, {skipped} skipped (skip.txt).")
    print(f"After you upload these to Pinterest, write {end} into pins/manual_until.txt and commit it,")
    print("so the GitHub robot doesn't post the same pins again if Pinterest approves it meanwhile.")
    if no_clean:
        print(f"Note: {len(no_clean)} tip pins use the original first slide, which says 'swipe' "
              "(clean single-image covers exist for January-March only).")
    drive = sum(1 for r in quotes + covers if "googleusercontent" in r["Media URL"])
    if drive:
        print(f"Note: {drive} images are Google Drive links; Pinterest's bulk upload may reject them.")


if __name__ == "__main__":
    main()
