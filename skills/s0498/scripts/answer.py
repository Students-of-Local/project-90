from __future__ import annotations

import math


def answer(facts: dict) -> dict:
    comp = facts["computation"]
    d = float(facts["distance_m"])
    if comp == "curvature_correction":
        value = d * d / (2.0 * 6371000.0)
        unit = "m"
    elif comp == "azimuth":
        value = float(facts["angle_deg"]) % 360.0
        unit = "deg"
    else:
        value = d
        unit = "m"
    return {"computation": comp, "value": round(value, 4), "unit": unit}
