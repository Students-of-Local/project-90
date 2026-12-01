from __future__ import annotations

import math

_METRIC_INFO = {
    "on_time_delivery_rate": "percent",
    "fill_rate": "percent",
    "defect_percentage": "percent",
    "inventory_turns": "times",
    "average": "units",
}


def answer(facts: dict) -> dict:
    metric = facts["metric"]
    num = float(facts["numerator"])
    den = float(facts["denominator"])
    raw = num / den
    if metric in ("on_time_delivery_rate", "fill_rate", "defect_percentage"):
        raw = raw * 100.0
    value = round(raw, 2)
    return {"metric": metric, "value": value, "unit": _METRIC_INFO[metric]}
