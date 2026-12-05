from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    mats = Decimal("0")
    for m in facts["materials"]:
        mats += Decimal(str(m["quantity"])) * Decimal(str(m["unit_price"]))
    labor = Decimal(str(facts["labor_hours"])) * Decimal(str(facts["labor_rate"]))
    markup = (mats + labor) * Decimal(str(facts["markup_percent"])) / Decimal("100")
    tax = mats * Decimal(str(facts["tax_percent"])) / Decimal("100")
    total = mats + labor + markup + tax
    return {
        "client": facts["client"],
        "materials_subtotal": _r2(mats),
        "labor_subtotal": _r2(labor),
        "markup_amount": _r2(markup),
        "tax_amount": _r2(tax),
        "total": _r2(total),
    }
