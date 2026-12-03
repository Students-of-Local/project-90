"""Reference answer for s0918: bar requisition / vendor order list."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    lines = []
    total = Decimal("0")
    total_cases = 0
    for it in facts["items"]:
        on_hand = int(it["on_hand"])
        reorder = int(it["reorder_point"])
        par = int(it["par"])
        store = max(int(it["storeroom_stock"]), 0)
        pack = max(int(it["pack_size"]), 1)
        price = Decimal(str(it["unit_price"]))
        need = 0
        if on_hand <= reorder:
            need = max(par - on_hand, 0)
        req = min(need, store)
        left = need - req
        cases = -(-left // pack)
        cost = _money(price * cases * pack)
        if req > 0 and cases > 0:
            action = "requisition_and_order"
        elif req > 0:
            action = "requisition"
        elif cases > 0:
            action = "order"
        else:
            action = "none"
        total += cost
        total_cases += cases
        lines.append({
            "name": it["name"],
            "vendor": it["vendor"],
            "action": action,
            "requisition_units": req,
            "order_cases": cases,
            "order_cost": float(cost),
        })
    return {
        "bar": facts["bar_name"],
        "lines": lines,
        "total_order_cost": float(_money(total)),
        "total_cases": total_cases,
    }
