"""Answer key for s0656: outside-reading bibliography compilation."""
from __future__ import annotations


def answer(facts):
    topic = facts["topic"]
    min_year = facts["min_year"]
    max_pages = facts["max_pages"]
    seen = set()
    decisions = []
    for e in facts["entries"]:
        if e["subject"] != topic:
            d = "off_topic"
        elif e["year"] < min_year:
            d = "too_old"
        elif e["format"] in ("textbook", "website"):
            d = "not_specialized"
        elif e["pages"] > max_pages:
            d = "too_long"
        else:
            key = e["title"].strip().casefold()
            if key in seen:
                d = "duplicate"
            else:
                d = "include"
                seen.add(key)
        decisions.append(d)
    kept = [i for i, d in enumerate(decisions) if d == "include"]
    kept.sort(key=lambda i: (facts["entries"][i]["author_surname"].casefold(),
                             facts["entries"][i]["year"],
                             facts["entries"][i]["id"]))
    pos = {i: n + 1 for n, i in enumerate(kept)}
    entries = []
    for i, e in enumerate(facts["entries"]):
        entries.append({"id": e["id"], "decision": decisions[i], "position": pos.get(i, 0)})
    return {
        "course": facts["course"],
        "entries": entries,
        "included_count": len(kept),
        "total_pages": sum(facts["entries"][i]["pages"] for i in kept),
    }
