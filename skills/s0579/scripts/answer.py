from __future__ import annotations


def answer(facts: dict) -> dict:
    income = float(facts["monthly_gross_income"])
    limit = float(facts["income_limit"])
    return {
        "eligible": income <= limit,
        "monthly_income": income,
        "income_limit": limit,
        "margin": limit - income,
    }
