from __future__ import annotations


def answer(facts):
    topic = facts["course_topic"]
    n = facts["sources_needed"]
    entries = [
        {"author": e["author"], "title": e["title"], "year": e["year"]}
        for e in facts["entries"][:n]
    ]
    return {"course_topic": topic, "entries": entries}
