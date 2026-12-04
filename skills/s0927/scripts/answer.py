from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def answer(facts):
    limit = Decimal(str(facts["approval_limit"]))
    lines = []
    total = Decimal("0")
    n_order = 0
    for it in facts["items"]:
        on_hand = int(it["on_hand"])
        reorder = int(it["reorder_point"])
        par = int(it["par_level"])
        pack = max(1, int(it["pack_size"]))
        price = Decimal(str(it["case_price"]))
        need = par - on_hand
        if on_hand <= reorder and need > 0:
            cases = -(-need // pack)
            cost = (price * cases).quantize(CENT, rounding=ROUND_HALF_UP)
            action = "order"
            n_order += 1
        else:
            cases = 0
            cost = Decimal("0.00")
            action = "skip"
        approval = "manager" if (action == "order" and cost >= limit) else "none"
        total += cost
        lines.append({
            "item": it["name"],
            "kind": it["category"],
            "action": action,
            "cases": cases,
            "line_cost": float(cost),
            "approval": approval,
        })
    return {
        "building": facts["building"],
        "lines": lines,
        "order_lines": n_order,
        "total_cost": float(total.quantize(CENT, rounding=ROUND_HALF_UP)),
    }
