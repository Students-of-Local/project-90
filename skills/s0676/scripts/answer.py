"""Answer key for s0676: compile an outside-reading bibliography."""
from __future__ import annotations

KIND_RANK = {"primary_source": 0, "secondary_source": 1, "reference_work": 2}


def _reason(facts, s):
    # Rules are applied in this fixed order; the first failing rule is the reason.
    if s["topic"] != facts["unit_topic"]:
        return "wrong_topic"
    if s["level"] != "all_levels" and s["level"] != facts["course_level"]:
        return "wrong_level"
    if s["pages"] > facts["max_pages"]:
        return "too_long"
    if s["kind"] == "secondary_source" and s["year"] < facts["earliest_year"]:
        return "too_old"
    if s["availability"] != "available":
        return "unavailable"
    return "ok"


def answer(facts):
    sources = facts["sources"]
    reasons = [_reason(facts, s) for s in sources]
    included = [i for i, r in enumerate(reasons) if r == "ok"]
    included.sort(key=lambda i: (KIND_RANK[sources[i]["kind"]], sources[i]["author"].lower(),
                                 sources[i]["year"], sources[i]["title"].lower()))
    order = {i: n + 1 for n, i in enumerate(included)}
    entries = []
    for i, s in enumerate(sources):
        entries.append({
            "author": s["author"],
            "title": s["title"],
            "kind": s["kind"],
            "decision": "include" if reasons[i] == "ok" else "exclude",
            "reason": reasons[i],
            "order": order.get(i, 0),
        })
    return {"included_count": len(included), "entries": entries}
