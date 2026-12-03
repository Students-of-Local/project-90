from __future__ import annotations

CATEGORY_ORDER = ["billing", "delivery", "account_access", "product_defect"]


def answer(facts: dict) -> dict:
    applied = sum(1 for c in facts["changes"] if c["applied"] == "yes")
    return {
        "case_id": facts["case_id"],
        "problem_category": facts["problem_category"],
        "changes_applied": applied,
        "resolution_status": facts["verification"]["result"],
    }
