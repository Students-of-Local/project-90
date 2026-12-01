"""Answer key for s0116. All conventions live here."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

ENDORSEMENT = {
    "fire": "protective_safeguards",
    "flood": "flood_exclusion",
    "theft": "theft_deductible",
}


def answer(facts):
    rating = facts["risk_rating"]
    limit = Decimal(str(facts["coverage_limit"]))
    premium = Decimal(str(facts["base_premium"]))
    endorsement = "none"
    applied = "none"
    if rating == "marginal":
        limit = limit * Decimal("0.90")
        endorsement = ENDORSEMENT[facts["hazard"]]
    elif rating == "poor":
        limit = limit * Decimal("0.75")
        premium = premium * Decimal("1.30")
        applied = "surcharge_30"
    new_limit = int(limit.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    new_premium = float(premium.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return {
        "policy_number": facts["policy_number"],
        "risk_rating": rating,
        "new_coverage_limit": new_limit,
        "endorsement": endorsement,
        "rating_applied": applied,
        "new_premium": new_premium,
    }
