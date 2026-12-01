from __future__ import annotations


def answer(facts):
    entries = []
    for r in facts["readings"]:
        if r["assigned"] == "yes":
            entries.append({
                "title": r["title"],
                "author": r["author"],
                "year": r["year"],
                "source": r["source"],
                "type": r["type"],
            })
    return {"course_topic": facts["course_topic"], "entries": entries}
