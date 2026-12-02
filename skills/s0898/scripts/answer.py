from __future__ import annotations


def answer(facts):
    items = [
        {"evidence_id": it["evidence_id"], "description": it["description"]}
        for it in facts["items"]
    ]
    return {
        "case_number": facts["case_number"],
        "recipient_type": facts["recipient_type"],
        "submission_date": facts["submission_date"],
        "item_count": len(items),
        "items": items,
    }
