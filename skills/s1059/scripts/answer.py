from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def answer(facts):
    usage = Decimal(str(facts["usage_units"])) * Decimal(str(facts["rate_per_unit"]))
    subtotal = usage + Decimal(str(facts["fixed_charge"]))
    tax = subtotal * Decimal(str(facts["tax_rate_percent"])) / Decimal("100")
    amount = (subtotal + tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "payee": facts["payee"],
        "amount": float(amount),
        "memo": facts["memo_label"],
        "due_date": facts["due_date"],
    }
