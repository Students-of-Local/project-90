from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

TABLE = {
    "male": {
        "IVSd": (6, 10),
        "LVPWd": (6, 10),
        "LVIDd": (42, 58),
        "LVIDs": (25, 40),
        "LA diameter": (30, 40),
        "RV basal diameter": (25, 41),
    },
    "female": {
        "IVSd": (6, 9),
        "LVPWd": (6, 9),
        "LVIDd": (38, 52),
        "LVIDs": (22, 35),
        "LA diameter": (27, 38),
        "RV basal diameter": (25, 41),
    },
}
GROUP = {
    "IVSd": "wall",
    "LVPWd": "wall",
    "LVIDd": "chamber",
    "LVIDs": "chamber",
    "LA diameter": "chamber",
    "RV basal diameter": "chamber",
}


def answer(facts):
    sex = facts["sex"]
    findings = []
    wall_bad = False
    chamber_bad = False
    count = 0
    for m in facts["measurements"]:
        name = m["structure"]
        v = Decimal(str(m["value"]))
        if m["unit"] == "cm":
            v = v * 10
        lo, hi = TABLE[sex][name]
        if v < lo:
            status = "low"
        elif v > hi:
            status = "high"
        else:
            status = "normal"
        group = GROUP[name]
        if status != "normal":
            count += 1
            if group == "wall":
                wall_bad = True
            else:
                chamber_bad = True
        findings.append(
            {
                "structure": name,
                "group": group,
                "value_mm": float(v.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
                "status": status,
            }
        )
    if wall_bad and chamber_bad:
        pattern = "wall_and_chamber"
    elif wall_bad:
        pattern = "wall_only"
    elif chamber_bad:
        pattern = "chamber_only"
    else:
        pattern = "all_normal"
    return {
        "study_id": facts["study_id"],
        "sex": sex,
        "findings": findings,
        "abnormal_count": count,
        "pattern": pattern,
    }
