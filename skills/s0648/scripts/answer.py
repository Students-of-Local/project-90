"""Answer key for s0648: compile an outside-reading bibliography."""
from __future__ import annotations

WRONG_TYPES = ("textbook", "news_article", "blog_post")
SECTION_BY_TYPE = {
    "book": "books",
    "journal_article": "articles",
    "working_paper": "reports",
    "government_report": "reports",
}


def answer(facts):
    topic = facts["unit_topic"]
    recs = facts["records"]
    seen = set()
    decisions = []
    for r in recs:
        key = (str(r["title"]).strip().lower(), str(r["author_surname"]).strip().lower())
        if r["subject"] != topic:
            d = "off_topic"
        elif r["year"] < facts["min_year"]:
            d = "too_old"
        elif r["source_type"] in WRONG_TYPES:
            d = "wrong_type"
        elif r["source_type"] == "journal_article" and r["peer_reviewed"] == "no":
            d = "not_refereed"
        elif r["pages"] > facts["max_pages"]:
            d = "too_long"
        elif key in seen:
            d = "duplicate"
        else:
            d = "include"
            seen.add(key)
        decisions.append(d)

    kept = [i for i, d in enumerate(decisions) if d == "include"]
    kept.sort(key=lambda i: (
        str(recs[i]["author_surname"]).strip().lower(),
        recs[i]["year"],
        str(recs[i]["title"]).strip().lower(),
        i,
    ))
    pos = {i: n + 1 for n, i in enumerate(kept)}

    items = []
    for i, r in enumerate(recs):
        inc = decisions[i] == "include"
        items.append({
            "title": r["title"],
            "decision": decisions[i],
            "section": SECTION_BY_TYPE[r["source_type"]] if inc else "none",
            "position": pos.get(i, 0),
        })
    return {
        "course_code": facts["course_code"],
        "unit_topic": topic,
        "items": items,
        "included_count": len(kept),
        "total_pages": sum(recs[i]["pages"] for i in kept),
    }
