"""Answer key for s0071: wind farm operations / repair / preventive maintenance cost estimate."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def answer(facts):
    rate = _d(facts["labor_rate_per_hour"])
    pct = _d(facts["repair_contingency_percent"])
    totals = {"preventive_maintenance": Decimal(0), "repair": Decimal(0), "operations": Decimal(0)}
    out_items = []
    for it in facts["items"]:
        base = _d(it["units"]) * (_d(it["hours_per_unit"]) * rate + _d(it["parts_per_unit"]))
        if it["category"] == "repair":
            base = base * (Decimal(100) + pct) / Decimal(100)
        cost = base.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        totals[it["category"]] += cost
        out_items.append({
            "work_order": it["work_order"],
            "category": it["category"],
            "estimated_cost": float(cost),
        })
    grand = totals["preventive_maintenance"] + totals["repair"] + totals["operations"]
    return {
        "site": facts["site"],
        "items": out_items,
        "preventive_maintenance_total": float(totals["preventive_maintenance"]),
        "repair_total": float(totals["repair"]),
        "operations_total": float(totals["operations"]),
        "grand_total": float(grand),
    }
