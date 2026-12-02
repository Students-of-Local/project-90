from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _line_cost(line: dict) -> Decimal:
    return Decimal(str(line["hours"])) * Decimal(str(line["hourly_rate"])) + Decimal(str(line["parts_cost"]))


def _money(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    pm = sum((_line_cost(l) for l in facts["pm_tasks"]), Decimal("0"))
    rep = sum((_line_cost(l) for l in facts["repairs"]), Decimal("0"))
    return {
        "period": facts["period"],
        "preventive_maintenance_cost": _money(pm),
        "repair_cost": _money(rep),
        "total_cost": _money(pm + rep),
        "currency": "USD",
    }
