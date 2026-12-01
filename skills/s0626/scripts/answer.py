from __future__ import annotations

FORMAT = {"book": "book", "article": "article", "report": "report"}


def answer(facts):
    entries = []
    for s in facts["sources"]:
        entries.append({
            "author": s["author"],
            "year": int(s["year"]),
            "title": s["title"],
            "publisher": s["publisher"],
            "format": FORMAT[s["kind"]],
        })
    return {"course_topic": facts["course_topic"], "entries": entries}
