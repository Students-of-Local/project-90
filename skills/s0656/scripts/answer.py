"""Reference answer for s0656: screen candidate sources and rank accepted ones A-Z."""
from __future__ import annotations


def answer(facts):
    sources = facts["sources"]
    min_year = facts["min_year"]
    limit = facts["max_entries"]

    decisions = []
    eligible = []
    for idx, s in enumerate(sources):
        if s["level"] == "introductory":
            decisions.append("exclude_level")
        elif s["format"] == "website":
            decisions.append("exclude_format")
        elif s["year"] < min_year:
            decisions.append("exclude_year")
        elif s["availability"] == "not_held":
            decisions.append("exclude_unavailable")
        else:
            decisions.append("eligible")
            eligible.append(idx)

    eligible.sort(key=lambda i: (sources[i]["author"].casefold(), sources[i]["year"], i))
    positions = [0] * len(sources)
    for rank, i in enumerate(eligible):
        if rank < limit:
            decisions[i] = "include"
            positions[i] = rank + 1
        else:
            decisions[i] = "exclude_limit"

    entries = []
    for i, s in enumerate(sources):
        entries.append({
            "author": s["author"],
            "title": s["title"],
            "decision": decisions[i],
            "position": positions[i],
        })
    return {"course": facts["course_code"], "entries": entries}
