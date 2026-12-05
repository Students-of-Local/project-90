from __future__ import annotations


def answer(facts):
    entries = []
    for e in facts["entries"]:
        entries.append({
            "author": e["author"],
            "title": e["title"],
            "year": int(e["year"]),
            "publisher": e["publisher"],
            "assigned": e["assigned"],
        })
    return {"course": facts["course"], "entries": entries}
