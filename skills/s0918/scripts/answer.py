#!/usr/bin/env python3
"""Reference answer for s0918: bar order / requisition list."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    out = []
    total = Decimal("0")
    for ln in facts["lines"]:
        par = int(round(ln["par"]))
        on_hand = int(round(ln["on_hand"]))
        on_order = int(round(ln["on_order"]))
        pack = max(1, int(round(ln["pack_size"])))
        need = max(0, par - on_hand - on_order)
        src = ln["source"]
        if src == "discontinued":
            decision = "discontinued"
            cases = 0
        elif need == 0:
            decision = "no_order"
            cases = 0
        else:
            decision = "order" if src == "vendor" else "requisition"
            cases = -(-need // pack)
        cost = _money(Decimal(str(ln["case_price"])) * cases)
        total += cost
        out.append({
            "item": ln["item"],
            "need_units": need,
            "decision": decision,
            "cases": cases,
            "line_cost": float(cost),
        })
    return {"lines": out, "total_cost": float(_money(total))}
