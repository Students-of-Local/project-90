#!/usr/bin/env python3
"""Compute the check record from the payables facts."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts: dict) -> dict:
    base = Decimal(str(facts["base_amount"]))
    rate = Decimal(str(facts["tax_rate_percent"])) / Decimal("100")
    late = Decimal(str(facts["late_fee"]))
    total = base * (Decimal("1") + rate) + late
    total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "payee": facts["payee"],
        "payment_kind": facts["payment_kind"],
        "check_amount": float(total),
        "due_date": facts["due_date"],
        "memo": facts["memo_ref"],
    }
