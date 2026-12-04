from __future__ import annotations


def answer(facts: dict) -> dict:
    complete = facts["required_fields_missing"] == 0
    accurate = facts["fields_inconsistent"] == 0
    qualified = (
        facts["age"] >= 18
        and facts["residency_years"] >= facts["residency_required"]
        and facts["fee_paid"] >= facts["fee_required"]
    )
    return {
        "applicant_name": facts["applicant_name"],
        "complete": complete,
        "accurate": accurate,
        "qualified": qualified,
        "status": facts["status"],
    }
