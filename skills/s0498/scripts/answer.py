from __future__ import annotations

import math

R = 6371000.0


def answer(facts: dict) -> dict:
    ctype = facts["correction_type"]
    d = float(facts["distance_m"])
    if ctype == "earth_curvature":
        value = (d * d) / (2.0 * R)
        unit = "m"
    elif ctype == "atmospheric":
        value = 0.0000000123 * d * d
        unit = "m"
    else:
        value = d
        unit = "m"
    return {"correction_type": ctype, "value": round(value, 6), "unit": unit}
