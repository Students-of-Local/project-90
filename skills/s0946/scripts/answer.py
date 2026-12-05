from __future__ import annotations


def answer(facts):
    records = []
    for obs in facts["observations"]:
        records.append({
            "date": obs["date"],
            "category": obs["category"],
            "note": obs["note"],
            "value": float(obs["value"]),
        })
    return {"animal": facts["animal"], "records": records}
