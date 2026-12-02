from __future__ import annotations


def answer(facts):
    entries = []
    for s in facts["sources"]:
        entries.append({
            "author": s["author"],
            "title": s["title"],
            "year": int(s["year"]),
            "kind": s["kind"],
        })
    return {
        "course_title": facts["course"]["title"],
        "count": len(entries),
        "entries": entries,
    }
