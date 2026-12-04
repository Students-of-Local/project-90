"""Reference answer for family s0151: online store revenue, sales and expenses."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CATS = ["cost_of_goods", "shipping", "advertising", "software", "other"]
CENT = Decimal("0.01")


def _d(x) -> Decimal:
    return Decimal(str(x))


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def answer(facts):
    gross = Decimal(0)
    refunds = Decimal(0)
    for o in facts["orders"]:
        total = _d(o["quantity"]) * _d(o["unit_price"])
        if o["status"] in ("shipped", "refunded"):
            gross += total
        if o["status"] == "refunded":
            refunds += total
    gross = _q(gross)
    refunds = _q(refunds)
    net_revenue = gross - refunds

    sums = {c: Decimal(0) for c in CATS}
    for e in facts["expenses"]:
        sums[e["category"]] += _d(e["amount"])
    sums = {c: _q(v) for c, v in sums.items()}
    fees = _q(gross * _d(facts["processing_fee_rate_percent"]) / Decimal(100))
    total = sum(sums.values(), Decimal(0)) + fees
    net_profit = net_revenue - total

    exp = {c: float(sums[c]) for c in CATS}
    exp["processing_fees"] = float(fees)
    exp["total"] = float(total)
    return {
        "store_name": facts["store_name"],
        "period": facts["period"],
        "gross_sales": float(gross),
        "refunds": float(refunds),
        "net_revenue": float(net_revenue),
        "expenses": exp,
        "net_profit": float(net_profit),
    }
