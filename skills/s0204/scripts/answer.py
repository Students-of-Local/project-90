from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    a = facts["account"]
    charge = round(a["metered_gallons"] / 1000 * a["base_rate_per_1000"], 2)
    cap = round(a["capacity_units"] * a["capacity_fee_per_unit"], 2)
    total = round(charge + cap + a["prior_balance"], 2)
    return {
        "account_id": a["account_id"],
        "customer_name": a["customer_name"],
        "class": a["class"],
        "sewer_service_charge": charge,
        "capacity_fee_total": cap,
        "total_due": total,
    }
