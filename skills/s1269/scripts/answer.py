from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    ct = facts["request"]["change_type"]
    needed = "no" if ct == "no_change" else "yes"
    cur = float(facts["premium"]["current_annual_usd"])
    rate = float(facts["premium"]["rate_change_percent"])
    new_prem = _money(cur * (1 + rate / 100.0))
    diff = _money(new_prem - cur)
    return {
        "policy_number": facts["policy"]["policy_number"],
        "change_needed": needed,
        "change_type": ct,
        "new_limit_usd": int(facts["proposed"]["limit_usd"]),
        "new_deductible_usd": int(facts["proposed"]["deductible_usd"]),
        "new_annual_premium_usd": new_prem,
        "premium_difference_usd": diff,
    }
