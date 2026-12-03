"""Answer key for s0656: screen candidate sources and build bibliography order."""
from __future__ import annotations


def answer(facts):
    topic = facts["unit_topic_area"]
    earliest = facts["earliest_year"]
    sources = facts["sources"]
    seen = set()
    decisions = []
    for s in sources:
        key = (s["author_surname"], s["title"], s["year"])
        if s["source_type"] == "magazine_or_blog":
            d = "exclude_type"
        elif s["topic_area"] != topic:
            d = "exclude_topic"
        elif s["year"] < earliest:
            d = "exclude_year"
        elif key in seen:
            d = "exclude_duplicate"
        else:
            d = "include"
            seen.add(key)
        decisions.append(d)
    included = [i for i, d in enumerate(decisions) if d == "include"]
    included.sort(key=lambda i: (sources[i]["author_surname"].lower(), sources[i]["year"], sources[i]["title"].lower(), i))
    pos = {i: n + 1 for n, i in enumerate(included)}
    entries = []
    for i, s in enumerate(sources):
        d = decisions[i]
        if d != "include":
            a = "none"
        elif s["source_type"] in ("journal_article", "book_chapter"):
            a = "required"
        else:
            a = "recommended"
        entries.append({
            "title": s["title"],
            "decision": d,
            "assignment": a,
            "position": pos.get(i, 0),
        })
    return {"course": facts["course_code"], "entries": entries}
