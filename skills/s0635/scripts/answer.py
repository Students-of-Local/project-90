from __future__ import annotations

SPECIALIZED = ("journal_article", "monograph", "technical_report", "dataset")
REQUIRED_TYPES = ("journal_article", "technical_report")


def _norm(text):
    return "".join(ch for ch in text.lower() if ch.isalnum())


def answer(facts):
    a = facts["assignment"]
    u1 = a["unit_1_subject"]
    u2 = a["unit_2_subject"]
    earliest = a["earliest_year"]
    max_pages = a["max_pages"]
    seen = set()
    rows = []
    for idx, it in enumerate(facts["items"]):
        key = _norm(it["title"])
        dup = key in seen
        seen.add(key)
        if dup:
            decision = "exclude_duplicate"
        elif it["source_type"] not in SPECIALIZED:
            decision = "exclude_not_specialized"
        elif it["subject"] not in (u1, u2):
            decision = "exclude_off_topic"
        elif it["year"] < earliest:
            decision = "exclude_too_old"
        elif it["access"] == "not_available":
            decision = "exclude_unavailable"
        elif it["source_type"] in REQUIRED_TYPES and it["pages"] <= max_pages:
            decision = "include_required"
        else:
            decision = "include_supplementary"
        unit = "none"
        if decision.startswith("include"):
            unit = "unit_1" if it["subject"] == u1 else "unit_2"
        rows.append({"idx": idx, "decision": decision, "unit": unit})
    included = [r for r in rows if r["decision"].startswith("include")]
    included.sort(key=lambda r: (0 if r["unit"] == "unit_1" else 1,
                                 facts["items"][r["idx"]]["author"].casefold(),
                                 facts["items"][r["idx"]]["year"],
                                 r["idx"]))
    pos = {r["idx"]: n + 1 for n, r in enumerate(included)}
    entries = []
    req_pages = 0
    for r in rows:
        it = facts["items"][r["idx"]]
        if r["decision"] == "include_required":
            req_pages += it["pages"]
        entries.append({
            "author": it["author"],
            "title": it["title"],
            "year": it["year"],
            "decision": r["decision"],
            "unit": r["unit"],
            "position": pos.get(r["idx"], 0),
        })
    return {"entries": entries, "included_count": len(included), "required_pages": req_pages}
