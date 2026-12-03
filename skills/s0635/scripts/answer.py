"""Answer key for s0635: outside-reading bibliography."""
from __future__ import annotations

SPECIALIZED = ("journal_article", "monograph", "technical_report")


def _norm(text):
    return " ".join(str(text).lower().split())


def answer(facts):
    focus = facts["course_focus"]
    min_year = facts["min_year"]
    limit = facts["weekly_page_limit"]
    semester = facts["semester_weeks"]
    items = facts["items"]

    decisions = []
    kept_keys = set()
    for it in items:
        key = (_norm(it["author"]), _norm(it["title"]))
        if it["material_type"] not in SPECIALIZED:
            d = "skip_not_specialized"
        elif it["subject"] != focus:
            d = "skip_off_topic"
        elif it["year"] < min_year:
            d = "skip_too_old"
        elif key in kept_keys:
            d = "skip_duplicate"
        else:
            d = "include"
            kept_keys.add(key)
        decisions.append(d)

    kept = [i for i, d in enumerate(decisions) if d == "include"]
    kept.sort(key=lambda i: (items[i]["author"].lower(), items[i]["year"], items[i]["title"].lower(), i))

    rank = [0] * len(items)
    week = [0] * len(items)
    cur_week = 1
    total = 0
    for pos, i in enumerate(kept, start=1):
        pages = items[i]["pages"]
        if total > 0 and total + pages > limit:
            cur_week += 1
            total = 0
        total += pages
        rank[i] = pos
        week[i] = cur_week

    weeks_needed = max(week) if kept else 0
    out_items = []
    for i, it in enumerate(items):
        out_items.append({
            "author": it["author"],
            "title": it["title"],
            "decision": decisions[i],
            "rank": rank[i],
            "week": week[i],
        })
    return {
        "items": out_items,
        "included_count": len(kept),
        "weeks_needed": weeks_needed,
        "semester_fit": "fits" if weeks_needed <= semester else "too_long",
    }
