from __future__ import annotations


def answer(facts):
    kind = facts["request_kind"]
    cur = facts["current_coverage_limit_usd"]
    req = facts["requested_coverage_limit_usd"]
    prem = facts["policy_annual_premium_usd"]
    rate = facts["premium_rate_per_1000_usd"]
    diff = req - cur
    if kind == "no_request" or facts["letter_mentions_change"] == "no":
        change_needed = "no"
        change_type = "none"
        coverage_effect = "unchanged"
    else:
        change_needed = "yes"
        if kind == "raise_limit":
            change_type = "coverage_increase"
        elif kind == "lower_limit":
            change_type = "coverage_decrease"
        elif kind == "correct_address":
            change_type = "address_correction"
        else:
            change_type = "vehicle_or_property_update"
        if diff > 0:
            coverage_effect = "broadened"
        elif diff < 0:
            coverage_effect = "narrowed"
        else:
            coverage_effect = "unchanged"
    premium_change = round(diff / 1000.0 * rate, 2)
    new_prem = round(prem + premium_change, 2)
    return {
        "change_needed": change_needed,
        "change_type": change_type,
        "premium_change_usd": float(premium_change),
        "new_annual_premium_usd": float(new_prem),
        "effective_date": facts["request_effective_date"],
        "coverage_effect": coverage_effect,
    }
