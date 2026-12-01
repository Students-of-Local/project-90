from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    amount = float(facts["amount"])
    remaining = round(float(facts["budget_remaining"]) - amount, 2)
    if facts["authorized"] == "no":
        category = "unauthorized"
    elif amount <= float(facts["budget_remaining"]):
        category = "authorized_within_budget"
    else:
        category = "authorized_over_budget"
    return {
        "category": category,
        "expenditure": facts["expenditure"],
        "amount": round(amount, 2),
        "remaining_budget": remaining,
    }
