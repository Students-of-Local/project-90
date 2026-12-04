"""Answer key for s0676: outside-reading bibliography decisions."""
from __future__ import annotations


def _reason(it, topic, earliest):
    if it["topic"] != topic:
        return "wrong_topic"
    if it["medium"] == "web_page":
        return "web_source"
    if it["work_kind"] == "scholarly_study" and it["year"] < earliest:
        return "too_old"
    if it["availability"] == "unavailable":
        return "unavailable"
    return "ok"


def answer(facts):
    items = facts["items"]
    topic = facts["assignment_topic"]
    earliest = facts["earliest_year"]
    reasons = [_reason(it, topic, earliest) for it in items]
    inc = [i for i, r in enumerate(reasons) if r == "ok"]
    inc.sort(key=lambda i: (items[i]["author_surname"].lower(), items[i]["year"],
                            items[i]["title"].lower(), i))
    pos = {i: n + 1 for n, i in enumerate(inc)}
    out = []
    for i, it in enumerate(items):
        ok = reasons[i] == "ok"
        if ok:
            section = "primary" if it["work_kind"] == "primary_text" else "secondary"
        else:
            section = "none"
        out.append({
            "title": it["title"],
            "decision": "include" if ok else "exclude",
            "reason": reasons[i],
            "section": section,
            "position": pos.get(i, 0),
        })
    return {"items": out, "included_count": len(inc)}
