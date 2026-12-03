from __future__ import annotations

def _r2(x: float) -> float:
    return round(x + 0.0, 2)

def answer(facts: dict) -> dict:
    tg = facts["meter_gallons"] / 1000.0
    base = _r2(facts["base_charge_rate"])
    usage = _r2(tg * facts["usage_rate_per_1000"])
    return {
        "customer_class": facts["customer_class"],
        "billable_thousand_gallons": _r2(tg),
        "base_charge": base,
        "usage_charge": usage,
        "sewer_service_charge": _r2(base + usage),
        "capacity_fee": _r2(facts["capacity_fee_per_eru"] * facts["eru_count"]),
    }
