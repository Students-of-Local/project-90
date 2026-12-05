from __future__ import annotations


def answer(facts):
    source = {
        "source_title": facts["reference"]["source_title"],
        "edition_year": int(facts["reference"]["edition_year"]),
    }
    summaries = []
    for p in facts["provisions"]:
        penalty = p["penalty_amount"]
        if float(penalty).is_integer():
            penalty = int(penalty)
        summaries.append({
            "citation": p["citation"],
            "kind": p["kind"],
            "jurisdiction": p["jurisdiction"],
            "effective_year": int(p["effective_year"]),
            "penalty_amount": penalty,
            "notice_days": int(p["notice_days"]),
            "applies": p["applies"],
        })
    return {"source": source, "summaries": summaries}
