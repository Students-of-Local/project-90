"""Answer key for rate-metrics."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

INFO = {
    "on_time_rate": ("on-time deliveries / total deliveries x 100", "percent", 100),
    "fill_rate": ("units shipped / units ordered x 100", "percent", 100),
    "inventory_turns": ("cost of goods sold / average inventory", "turns", 1),
    "defect_percent": ("defective units / units inspected x 100", "percent", 100),
    "average_defects_per_lot": ("defective units / lots inspected", "defects_per_lot", 1),
}


def _d(x):
    return Decimal(str(x))


def _r2(d):
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _date(s):
    s = str(s).strip()
    try:
        return date.fromisoformat(s)
    except ValueError:
        return s


def answer(facts):
    m = facts["metric"]
    formula, unit, mult = INFO[m]
    if m == "on_time_rate":
        rows = facts["deliveries"]
        num = Decimal(sum(1 for r in rows if _date(r["delivered"]) <= _date(r["promised"])))
        den = Decimal(len(rows))
    elif m == "fill_rate":
        rows = facts["order_lines"]
        num = sum((min(_d(r["shipped"]), _d(r["ordered"])) for r in rows), Decimal(0))
        den = sum((_d(r["ordered"]) for r in rows), Decimal(0))
    elif m == "inventory_turns":
        num = sum((_d(r["amount"]) for r in facts["cogs_entries"]), Decimal(0))
        cnt = facts["inventory_counts"]
        tot = sum((_d(r["amount"]) for r in cnt), Decimal(0))
        den = tot / Decimal(len(cnt)) if cnt else Decimal(0)
    elif m == "defect_percent":
        rows = facts["inspections"]
        num = sum((_d(r["defective"]) for r in rows), Decimal(0))
        den = sum((_d(r["inspected"]) for r in rows), Decimal(0))
    else:
        rows = facts["inspections"]
        num = sum((_d(r["defective"]) for r in rows), Decimal(0))
        den = Decimal(len(rows))
    res = (Decimal(mult) * num / den) if den > 0 else Decimal(0)
    return {
        "company": facts["company"],
        "metric": m,
        "formula": formula,
        "unit": unit,
        "numerator": _r2(num),
        "denominator": _r2(den),
        "result": _r2(res),
    }
