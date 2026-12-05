"""Reference answer for s0635: compile a bibliography of outside readings."""
from __future__ import annotations

LEVEL_RANK = {"introductory": 1, "intermediate": 2, "advanced": 3}
ACCESS_OK = {"open_access", "library_licensed"}
SECTION_OF = {
    "journal_article": "primary_literature",
    "review_article": "reviews_and_texts",
    "textbook_chapter": "reviews_and_texts",
    "agency_report": "agency_reports",
}
SECTION_RANK = {"primary_literature": 1, "reviews_and_texts": 2, "agency_reports": 3}


def _reason(item, rules, seen):
    ident = item["identifier"].strip().casefold()
    if ident in seen:
        return "duplicate"
    if item["subfield"] != rules["subfield"]:
        return "off_topic"
    if item["year"] < rules["earliest_year"]:
        return "too_old"
    if LEVEL_RANK[item["level"]] > LEVEL_RANK[rules["max_level"]]:
        return "too_advanced"
    if item["pages"] > rules["max_pages"]:
        return "too_long"
    if item["access"] not in ACCESS_OK:
        return "not_accessible"
    return "none"


def _surname(authors):
    return authors.split(",")[0].strip().casefold()


def answer(facts):
    rules = facts["assignment"]
    items = facts["items"]
    seen = set()
    rows = []
    for it in items:
        reason = _reason(it, rules, seen)
        seen.add(it["identifier"].strip().casefold())
        keep = reason == "none"
        rows.append({
            "authors": it["authors"],
            "year": it["year"],
            "title": it["title"],
            "venue": it["venue"],
            "decision": "include" if keep else "exclude",
            "reason": reason,
            "section": SECTION_OF[it["source_type"]] if keep else "none",
            "order": 0,
        })
    kept = [i for i, r in enumerate(rows) if r["decision"] == "include"]
    kept.sort(key=lambda i: (
        SECTION_RANK[rows[i]["section"]],
        _surname(items[i]["authors"]),
        items[i]["year"],
        items[i]["title"].casefold(),
        i,
    ))
    for pos, i in enumerate(kept, start=1):
        rows[i]["order"] = pos
    return {
        "entries": rows,
        "included_count": len(kept),
        "total_pages": sum(items[i]["pages"] for i in kept),
    }
