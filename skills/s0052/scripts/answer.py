from __future__ import annotations


def answer(facts: dict) -> dict:
    planned = float(facts["planned"])
    actual = float(facts["actual"])
    variance = round(actual - planned, 2)
    variance_percent = round((variance / planned) * 100, 2) if planned != 0 else 0.0
    if actual > planned:
        status = "over_budget"
    elif actual < planned:
        status = "under_budget"
    else:
        status = "on_budget"
    return {
        "line_item": facts["line_item"],
        "category": facts["category"],
        "currency": facts["currency"],
        "planned": planned,
        "actual": actual,
        "variance": variance,
        "variance_percent": variance_percent,
        "status": status,
    }
