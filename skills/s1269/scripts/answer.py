from __future__ import annotations


def answer(facts):
    requested = facts["requested_change"]
    current = facts["current_premium"]
    quoted = facts["quoted_premium"]
    change_needed = "no" if requested == "none" else "yes"
    if requested == "coverage_increase":
        coverage_effect = "broader"
    elif requested == "coverage_decrease":
        coverage_effect = "narrower"
    else:
        coverage_effect = "unchanged"
    amount = round(quoted - current, 2)
    if amount > 0:
        premium_effect = "increase"
    elif amount < 0:
        premium_effect = "decrease"
    else:
        premium_effect = "no_change"
    return {
        "change_needed": change_needed,
        "change_type": requested,
        "premium_effect": premium_effect,
        "premium_change_amount": amount,
        "coverage_effect": coverage_effect,
        "effective_date": facts["effective_date"],
    }
