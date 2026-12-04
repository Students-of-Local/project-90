"""Answer key for s0635: screen candidate sources and order the reading list."""
from __future__ import annotations

BAD_FORMATS = ("website", "conference_abstract")


def decide(facts, src):
    if src["topic"] != facts["assignment_topic"]:
        return "exclude_topic"
    if src["format"] in BAD_FORMATS:
        return "exclude_format"
    if src["year"] < facts["earliest_year"]:
        return "exclude_old"
    if src["pages"] > facts["max_pages"]:
        return "exclude_length"
    return "include"


def answer(facts):
    sources = facts["sources"]
    decisions = [decide(facts, s) for s in sources]
    kept = [i for i, d in enumerate(decisions) if d == "include"]
    kept.sort(key=lambda i: (sources[i]["year"], i))
    order = {i: n + 1 for n, i in enumerate(kept)}
    entries = []
    for i, s in enumerate(sources):
        entries.append({
            "author": s["author"],
            "title": s["title"],
            "year": int(s["year"]),
            "decision": decisions[i],
            "reading_order": order.get(i, 0),
        })
    return {"included_count": len(kept), "entries": entries}
