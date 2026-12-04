"""Answer key for s0927: custodial requisition from a stockroom count sheet."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def _d(x):
    return Decimal(str(x))


def answer(facts):
    limit = _d(facts["approval_limit"])
    lines = []
    total = Decimal("0.00")
    for it in facts["items"]:
        need = int(it["par_level"]) - int(it["on_hand"]) - int(it["on_order"])
        size = max(int(it["pack_size"]), 1)
        if need <= 0:
            packs = 0
            cost = Decimal("0.00")
            decision = "no_order"
        else:
            packs = -(-need // size)
            cost = (_d(it["pack_price"]) * packs).quantize(CENT, rounding=ROUND_HALF_UP)
            decision = "hold_for_approval" if cost > limit else "order"
        total += cost
        lines.append({
            "item": it["item"],
            "kind": it["kind"],
            "decision": decision,
            "packs_to_order": packs,
            "line_cost": float(cost),
        })
    return {
        "site": facts["site"],
        "lines": lines,
        "total_cost": float(total.quantize(CENT, rounding=ROUND_HALF_UP)),
    }
