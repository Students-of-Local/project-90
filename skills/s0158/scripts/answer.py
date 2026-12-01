from __future__ import annotations


def answer(facts: dict) -> dict:
    quantity = facts["quantity"]
    limit = facts["policy_limit"]
    return {
        "record_id": facts["record_id"],
        "status": facts["status"],
        "quantity": quantity,
        "policy_compliant": quantity <= limit,
    }
