from __future__ import annotations


def answer(facts):
    paid = facts["paid_amounts"]
    total = round(sum(paid), 2)
    return {
        "report_id": facts["report_id"],
        "claim_count": facts["claim_count"],
        "total_paid": total,
        "status": facts["status_hint"],
    }
