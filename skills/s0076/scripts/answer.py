from __future__ import annotations


def answer(facts):
    total = round(sum(float(f["amount_usd"]) for f in facts["fee_items"]), 2)
    status = "ready_to_submit" if facts["fee_items"] else "incomplete"
    return {
        "site_name": facts["project"]["site_name"],
        "applicant": facts["project"]["applicant"],
        "permit_type": facts["permit_type"],
        "total_fee_usd": total,
        "area_sqft": int(facts["area_sqft"]),
        "submission_status": status,
    }
