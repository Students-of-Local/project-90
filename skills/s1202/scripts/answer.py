from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts: dict) -> dict:
    qty = facts["quantity_units"]
    unit_value = Decimal(str(facts["unit_value"]))
    total = (Decimal(qty) * unit_value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "record_id": facts["record_id"],
        "material": facts["material"],
        "quantity_units": qty,
        "net_weight_kg": float(facts["net_weight_kg"]),
        "quality_grade": facts["quality_grade"],
        "test_result": facts["test_result"],
        "total_value": float(total),
        "value_currency": facts["value_currency"],
    }
