"""Answer key for s0656: compile the outside-reading bibliography."""
from __future__ import annotations

SPECIALIZED = ("monograph", "journal_article", "technical_report")


def answer(facts):
    topic = facts["assignment_topic"].strip().casefold()
    earliest = facts["earliest_year"]
    sources = facts["sources"]
    included = []
    decisions = []
    for i, s in enumerate(sources):
        ok = (
            s["subject"].strip().casefold() == topic
            and s["year"] >= earliest
            and s["material_type"] in SPECIALIZED
        )
        decisions.append(ok)
        if ok:
            included.append((s["author"].casefold(), s["year"], s["title"].casefold(), i))
    included.sort()
    pos = {item[3]: n + 1 for n, item in enumerate(included)}
    entries = []
    for i, s in enumerate(sources):
        entries.append(
            {
                "title": s["title"],
                "author": s["author"],
                "decision": "include" if decisions[i] else "exclude",
                "position": pos.get(i, 0),
            }
        )
    return {
        "course_code": facts["course_code"],
        "included_count": len(included),
        "entries": entries,
    }
