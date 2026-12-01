#!/usr/bin/env python3
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    qty = int(facts["quantity"])
    price = Decimal(str(facts["unit_price"]))
    rate = Decimal(str(facts["tax_rate"]))
    subtotal = Decimal(qty) * price
    tax = subtotal * rate / Decimal(100)
    total = subtotal + Decimal(str(_r2(tax)))
    return {
        "reference": facts["reference"],
        "counterparty": facts["counterparty"],
        "item": facts["item"],
        "quantity": qty,
        "unit_price": float(price),
        "subtotal": _r2(subtotal),
        "tax_rate_percent": float(rate),
        "tax": _r2(tax),
        "total": _r2(total),
    }
