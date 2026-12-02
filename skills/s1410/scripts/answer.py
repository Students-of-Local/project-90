from __future__ import annotations


def answer(facts):
    wo = facts["work_order"]
    ops = []
    for op in facts["operations"]:
        ops.append({
            "step_no": op["step_no"],
            "operation": op["operation"],
            "tool": op["tool"],
            "setpoint": op["setpoint"],
            "unit": op["unit"],
            "duration_min": op["duration_min"],
            "precedes_check": op["precedes_check"],
        })
    return {
        "wo_number": wo["wo_number"],
        "lot_id": wo["lot_id"],
        "product": wo["product"],
        "target_thickness_nm": wo["target_thickness_nm"],
        "target_resistivity_ohm_cm": wo["target_resistivity_ohm_cm"],
        "operations": ops,
    }
