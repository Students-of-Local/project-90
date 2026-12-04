from __future__ import annotations


def answer(facts: dict) -> dict:
    income = float(facts["annual_income"])
    limit = float(facts["income_limit"])
    pct = round(income / limit * 100.0, 1)
    eligibility = "eligible" if income <= limit else "ineligible"
    return {
        "participant_name": facts["participant_name"],
        "household_size": int(facts["household_size"]),
        "annual_income": facts["annual_income"],
        "income_limit": facts["income_limit"],
        "percent_of_limit": pct,
        "eligibility": eligibility,
    }
