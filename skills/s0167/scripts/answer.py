from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts: dict) -> dict:
    value = Decimal(str(facts["customs_value"]))
    rate = Decimal(str(facts["duty_rate"]))
    fee = Decimal(str(facts["flat_fee"]))
    duty = value * rate / Decimal("100") + fee
    duty = duty.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "shipment_id": facts["shipment_id"],
        "duty_owed": float(duty),
        "currency": "USD",
    }
