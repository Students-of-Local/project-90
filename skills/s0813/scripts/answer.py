from __future__ import annotations


def answer(facts: dict) -> dict:
    value = facts["measured_value"]
    low = facts["range_low"]
    high = facts["range_high"]
    if value < low:
        category = "below"
        interpretation = "abnormal-low"
    elif value > high:
        category = "above"
        interpretation = "abnormal-high"
    else:
        category = "within"
        interpretation = "normal"
    return {
        "test_name": facts["test_name"],
        "measured_value": value,
        "unit": facts["unit"],
        "category": category,
        "interpretation": interpretation,
    }
