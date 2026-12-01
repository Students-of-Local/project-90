from __future__ import annotations


def answer(facts: dict) -> dict:
    cm = float(facts["control_mean"])
    tm = float(facts["treatment_mean"])
    if tm > cm:
        finding = "treatment_higher"
    elif cm > tm:
        finding = "control_higher"
    else:
        finding = "no_difference"
    return {
        "title": facts["study_title"],
        "table": [
            {"group": "control", "measure": "mean", "value": cm},
            {"group": "treatment", "measure": "mean", "value": tm},
            {"group": "control", "measure": "count", "value": int(facts["control_count"])},
            {"group": "treatment", "measure": "count", "value": int(facts["treatment_count"])},
        ],
        "finding": finding,
        "fact_sheet": facts["fact_line"],
    }
