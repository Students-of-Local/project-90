"""Reference answer for s0678: screen candidate readings and rank the kept ones."""
from __future__ import annotations


def _decision(item, facts):
    if item["topic"] != facts["course_topic"]:
        return "skip_wrong_topic"
    if item["type"] == "textbook":
        return "skip_course_textbook"
    if item["year"] < facts["min_year"]:
        return "skip_too_old"
    if item["pages"] > facts["max_pages"]:
        return "skip_too_long"
    return "include"


def answer(facts):
    items = facts["items"]
    decisions = [_decision(it, facts) for it in items]
    kept = [i for i, d in enumerate(decisions) if d == "include"]
    kept.sort(key=lambda i: (items[i]["author"].casefold(), items[i]["year"],
                             items[i]["title"].casefold(), i))
    ranks = [0] * len(items)
    for pos, i in enumerate(kept, start=1):
        ranks[i] = pos
    entries = []
    for i, it in enumerate(items):
        entries.append({
            "author": it["author"],
            "title": it["title"],
            "decision": decisions[i],
            "rank": ranks[i],
        })
    return {"entries": entries, "included_count": len(kept)}
