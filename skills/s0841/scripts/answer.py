from __future__ import annotations


def answer(facts):
    entries = []
    for v in facts["visits"]:
        entries.append({
            "date": v["date"],
            "condition": v["condition"],
            "treatment": v["treatment"],
            "status": v["status"],
        })
    return {
        "patient_name": facts["patient"]["name"],
        "record_id": facts["patient"]["record_id"],
        "entries": entries,
    }
