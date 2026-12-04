"""Deterministic answer for s0839: which beam modifiers to use."""


def answer(facts):
    devices = []
    if facts["surface_contour_irregular"] == "yes":
        devices.append("compensator")
    if facts["wedge_angle_deg"] and facts["wedge_angle_deg"] > 0:
        devices.append("wedge_filter")
    shield = facts["organ_dose_limit_cgy"] < facts["prescribed_dose_cgy"] * 0.5
    if shield:
        devices.append("shield")
    if not devices:
        devices = ["none"]
    return {
        "treatment_site": facts["treatment_site"],
        "devices": devices,
        "shielding_required": "yes" if shield else "no",
        "organ_at_risk": facts["sensitive_organ"],
    }
