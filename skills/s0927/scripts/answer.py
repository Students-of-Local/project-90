"""Answer key for s0927: janitorial requisition from a stock count sheet."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def _money(d: Decimal) -> Decimal:
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def answer(facts):
    lines = []
    total = Decimal("0")
    for it in facts["items"]:
        usable = max(0, it["on_hand"] - it["damaged"])
        net = usable + it["on_order"]
        if it["kind"] == "equipment":
            trigger = net < it["par_level"]
        else:
            trigger = net <= it["reorder_point"]
        packs = 0
        if trigger and it["par_level"] > net and it["pack_size"] > 0:
            need = it["par_level"] - net
            packs = -(-need // it["pack_size"])
        if packs > 0:
            decision = "order"
            priority = "urgent" if usable == 0 else "routine"
        else:
            decision = "hold"
            priority = "none"
        cost = _money(Decimal(str(it["case_price"])) * packs)
        total += cost
        lines.append({
            "item": it["item"],
            "decision": decision,
            "priority": priority,
            "packs": packs,
            "units": packs * it["pack_size"],
            "line_cost": float(cost),
        })
    total = _money(total)
    limit = Decimal(str(facts["approval_limit"]))
    approval = "needs_approval" if total > limit else "no_approval"
    return {
        "site": facts["site"],
        "items": lines,
        "total_cost": float(total),
        "approval": approval,
    }
