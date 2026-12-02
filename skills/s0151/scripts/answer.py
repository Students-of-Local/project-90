#!/usr/bin/env python3
"""Reference answer for s0151: store revenue, sales and expenses."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
CATS = ["cost_of_goods", "shipping_postage", "platform_fees", "advertising", "software", "other"]


def _d(x) -> Decimal:
    return Decimal(str(x))


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def answer(facts):
    gross = Decimal(0)
    refunds = Decimal(0)
    shipping = Decimal(0)
    for o in facts["orders"]:
        status = o["status"]
        if status == "cancelled":
            continue
        line = _d(o["units"]) * _d(o["unit_price"]) - _d(o["discount"])
        gross += line
        if status == "refunded":
            refunds += line
        elif status == "shipped":
            shipping += _d(o["shipping_fee"])
    gross = _q(gross)
    refunds = _q(refunds)
    shipping = _q(shipping)
    net = gross - refunds
    revenue = net + shipping
    sums = {c: Decimal(0) for c in CATS}
    for e in facts["expenses"]:
        sums[e["category"]] += _d(e["amount"])
    sums = {c: _q(v) for c, v in sums.items()}
    sums["platform_fees"] = _q(net * _d(facts["platform_fee_percent"]) / Decimal(100))
    total_exp = sum(sums.values(), Decimal(0))
    profit = revenue - total_exp
    return {
        "store": facts["store"],
        "gross_sales": float(gross),
        "refunds": float(refunds),
        "net_sales": float(net),
        "shipping_revenue": float(shipping),
        "total_revenue": float(revenue),
        "expenses": {c: float(sums[c]) for c in CATS},
        "total_expenses": float(total_exp),
        "net_profit": float(profit),
    }
