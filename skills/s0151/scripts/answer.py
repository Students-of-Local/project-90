"""Reference answer for s0151: online store revenue, sales and expenses."""
from __future__ import annotations

from decimal import Decimal

Q = Decimal("0.01")
CATS = ("product_cost", "shipping", "platform_fees", "advertising", "other")


def _d(x):
    return Decimal(str(x))


def _f(d):
    v = float(d.quantize(Q))
    return 0.0 if v == 0 else v


def answer(facts):
    orders_out = []
    sales = Decimal("0")
    refunds = Decimal("0")
    for o in facts["orders"]:
        lt = (_d(o["quantity"]) * _d(o["unit_price"]) - _d(o["discount"])).quantize(Q)
        st = o["status"]
        if st in ("completed", "refunded"):
            sales += lt
        if st == "refunded":
            refunds += lt
        orders_out.append({"order_id": o["order_id"], "status": st, "line_total": _f(lt)})
    revenue = sales - refunds
    cat = {c: Decimal("0") for c in CATS}
    for e in facts["expenses"]:
        c = e["category"] if e["category"] in cat else "other"
        cat[c] += _d(e["amount"])
    total = sum(cat.values(), Decimal("0"))
    return {
        "store": facts["store_name"],
        "orders": orders_out,
        "sales": _f(sales),
        "refunds": _f(refunds),
        "revenue": _f(revenue),
        "expenses": {c: _f(cat[c]) for c in CATS},
        "total_expenses": _f(total),
        "net_profit": _f(revenue - total),
    }
