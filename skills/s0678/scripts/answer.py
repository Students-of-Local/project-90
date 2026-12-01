from __future__ import annotations


def answer(facts):
    entries = []
    for m in facts["materials"]:
        entries.append({
            "title": m["title"],
            "author": m["author"],
            "year": int(m["year"]),
            "material_type": m["material_type"],
        })
    return {"course_topic": facts["course_topic"], "entries": entries}
