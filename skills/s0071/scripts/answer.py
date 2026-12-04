"""Reference answer for s0071: wind farm operations cost estimate."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def answer(facts):
    rates = {
        "preventive": _d(facts["rate_preventive"]),
        "repair": _d(facts["rate_repair"]),
        "operations": _d(facts["rate_operations"]),
    }
    totals = {"preventive": Decimal(0), "repair": Decimal(0), "operations": Decimal(0)}
    orders = []
    for o in facts["orders"]:
        cat = o["category"]
        cost = _d(o["labor_hours"]) * rates[cat] + _d(o["parts_cost"]) + _d(o["equipment_cost"])
        cost = cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        totals[cat] += cost
        orders.append({"order_id": o["order_id"], "category": cat, "cost": float(cost)})
    grand = totals["preventive"] + totals["repair"] + totals["operations"]
    return {
        "site_name": facts["site_name"],
        "orders": orders,
        "preventive_total": float(totals["preventive"]),
        "repair_total": float(totals["repair"]),
        "operations_total": float(totals["operations"]),
        "grand_total": float(grand),
    }
