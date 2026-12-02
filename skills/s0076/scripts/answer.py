from __future__ import annotations


def answer(facts):
    permits = []
    total = 0
    for p in facts["permit_requirements"]:
        fee = p["fee_dollars"]
        total += fee
        permits.append({"permit_type": p["permit_type"], "fee_dollars": fee})
    return {
        "site_name": facts["site"]["name"],
        "project_type": facts["project"]["type"],
        "permits": permits,
        "total_fee_dollars": total,
        "submission_deadline": facts["deadline"]["submission_date"],
    }
