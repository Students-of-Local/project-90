from __future__ import annotations


def answer(facts: dict) -> dict:
    income = facts["monthly_gross_income"]
    limit = facts["income_limit"]
    eligible = income <= limit
    return {
        "eligible": eligible,
        "monthly_income": income,
        "income_limit": limit,
        "reason": "income_at_or_below_limit" if eligible else "income_above_limit",
    }
