from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    metric_id = str(facts["metric_id"])
    metric_type = facts["metric_type"]
    num = Decimal(str(facts["numerator"]))
    den = Decimal(str(facts["denominator"]))

    if den == 0:
        raise ValueError("Denominator cannot be zero")

    if metric_type in ("on_time_delivery_rate", "order_fulfillment_rate", "defect_percentage"):
        val = (num / den) * Decimal("100")
        unit = "percent"
    elif metric_type == "inventory_turns":
        val = num / den
        unit = "turns"
    elif metric_type == "average_defects_per_unit":
        val = num / den
        unit = "defects_per_unit"
    else:
        raise ValueError(f"Unknown metric_type: {metric_type}")

    rounded_val = float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    return {
        "metric_id": metric_id,
        "metric_type": metric_type,
        "metric_value": rounded_val,
        "unit": unit,
    }
