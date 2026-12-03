"""Answer key for s0676: compile an outside-reading bibliography."""
from __future__ import annotations

GENERAL_FORMATS = ("textbook", "encyclopedia_entry")


def answer(facts):
    unit = facts["unit"]
    remaining = facts["page_limit"]
    earliest = facts["earliest_year"]
    cands = facts["candidates"]
    decisions = []
    for c in cands:
        if c["topic"] != unit:
            d = "wrong_topic"
        elif c["format"] in GENERAL_FORMATS:
            d = "general_source"
        elif c["year"] < earliest:
            d = "too_old"
        elif c["availability"] == "not_available":
            d = "unavailable"
        elif c["pages"] > remaining:
            d = "over_budget"
        else:
            d = "include"
            remaining -= c["pages"]
        decisions.append(d)
    inc = [i for i, d in enumerate(decisions) if d == "include"]
    inc.sort(key=lambda i: (cands[i]["author"].lower(), cands[i]["year"], cands[i]["title"].lower(), i))
    pos = {i: n + 1 for n, i in enumerate(inc)}
    items = []
    for i, c in enumerate(cands):
        items.append({"title": c["title"], "decision": decisions[i], "position": pos.get(i, 0)})
    return {
        "items": items,
        "included_count": len(inc),
        "total_pages": sum(cands[i]["pages"] for i in inc),
    }
