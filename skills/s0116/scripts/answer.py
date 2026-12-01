from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts):
    base = Decimal(str(facts["base_premium"]))
    if facts["risk_class"] == "substandard":
        pct = Decimal(str(facts["surcharge_percent"]))
        value = base * (Decimal(1) - pct / Decimal(100))
    else:
        value = base
    value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"adjusted_value": float(value), "endorsements": list(facts["endorsements"])}
