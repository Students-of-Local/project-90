from __future__ import annotations


def answer(facts):
    income = facts["gross_annual_income"]
    limit = facts["income_limit"]
    eligible = income <= limit
    return {
        "applicant_name": facts["applicant_name"],
        "household_size": facts["household_size"],
        "gross_annual_income": income,
        "income_limit": limit,
        "verified_income_eligible": eligible,
        "eligibility_status": "eligible" if eligible else "not_eligible",
    }
