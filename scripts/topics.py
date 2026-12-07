"""Topic names for the 2027 pins, shared by the poster and the monthly report.

Every pin belongs to one topic. Topic names are what you write in pins/skip.txt.
"""
import re

CAROUSELS = {
    "01": ("study-habits", "Study habits"),
    "02": ("exam-tips", "Exam and revision tips"),
    "03": ("study-focus", "Focus while studying"),
    "04": ("semester-setup", "New semester setup"),
    "05": ("save-money", "How to save money"),
    "06": ("no-spend-challenge", "No-spend challenge"),
    "07": ("budgeting-basics", "Budgeting for beginners"),
    "08": ("money-habits", "Small money habits"),
    "09": ("goal-setting", "Goal setting"),
    "10": ("new-year-reset", "New Year reset"),
    "11": ("habits", "Building habits"),
    "12": ("vision-board", "Vision board"),
    "13": ("sunday-reset", "Sunday reset routine"),
    "14": ("weekly-planning", "Weekly planning"),
    "15": ("morning-routine", "Morning routine"),
    "16": ("note-taking", "Note taking"),
    "17": ("study-motivation", "Study motivation tips"),
    "20": ("january-budget", "January budget"),
    "21": ("sinking-funds", "Sinking funds"),
    "22": ("money-reset", "Money reset"),
    "24": ("word-of-the-year", "Word of the year"),
    "25": ("resolutions", "New Year's resolutions"),
    "26": ("january-plan", "First week of January"),
    "27": ("procrastination", "Beating procrastination"),
    "28": ("evening-routine", "Evening routine"),
    "29": ("time-blocking", "Time blocking"),
    "30": ("planner-setup", "Digital planner setup"),
    "f1": ("freelance-pay-yourself", "Freelance: pay yourself a steady salary"),
    "f2": ("freelance-tax", "Freelance: tax set-aside"),
    "f3": ("freelance-lean-months", "Freelance: lean months and buffer"),
    "f4": ("freelance-money-habits", "Freelance: money habits"),
    "i1": ("late-payments", "Invoices: getting paid on time"),
    "i2": ("invoice-checklist", "Invoices: what to include"),
    "i3": ("invoice-template", "Invoices: free invoice template"),
    "m1": ("meals-week-of-dinners", "Budget meals: a week of cheap dinners"),
    "m2": ("meals-grocery-bill", "Budget meals: cut your grocery bill"),
    "m3": ("meals-pantry-staples", "Budget meals: pantry staples"),
    "m4": ("meals-meal-prep", "Budget meals: meal prep on a budget"),
    "m5": ("meals-protein-swaps", "Budget meals: cheap protein swaps"),
    "m6": ("meals-meal-plan-15", "Budget meals: meal plan in 15 minutes"),
    "m7": ("meals-freezer", "Budget meals: freezer-friendly meals"),
    "m8": ("meals-leftovers", "Budget meals: make food go further"),
}

QUOTES = {
    "habits & goals": ("quotes-habits-goals", "Quotes: habits and goals"),
    "study motivation": ("quotes-study", "Quotes: study motivation"),
    "productivity": ("quotes-productivity", "Quotes: productivity"),
    "money mindset": ("quotes-money", "Quotes: money mindset"),
    "freelance money": ("quotes-freelance", "Quotes: freelance money"),
}


def topic_of(entry):
    """Return (topic_name, label) for a plan entry."""
    if isinstance(entry["i"], list):
        key = re.split(r"-v", entry["c"])[0]
        return CAROUSELS.get(key, (f"carousel-{key}", f"Carousel {key}"))
    m = re.search(r"Save this (.+?) quote", entry["d"])
    kind = m.group(1).lower() if m else "other"
    return QUOTES.get(kind, ("quotes-other", "Quotes: other"))


def read_skip(path):
    """Topic names and pin codes listed in skip.txt (anything after # is a comment)."""
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text().splitlines():
        word = line.split("#", 1)[0].strip().lower()
        if word:
            out.add(word)
    return out


def is_skipped(entry, skip):
    return bool(skip) and (topic_of(entry)[0] in skip or entry["c"].lower() in skip)
