from __future__ import annotations


def answer(facts):
    device = facts["device_type"]
    slope = facts["surface_slope_deg"]
    wedge = facts["wedge_available_deg"]
    length = facts["field_length_cm"]
    shield = facts["shield_thickness_cm"]
    if device == "shield":
        setting = shield
        sized = shield
    else:
        setting = wedge
        sized = length
    efficacy = "adequate" if wedge >= slope else "inadequate"
    organ_expected = facts["target_dose_gy"] * 0.67
    safety = "within_limit" if facts["max_organ_dose_gy"] >= organ_expected else "exceeds_limit"
    return {
        "plan_id": facts["plan_id"],
        "device_type": device,
        "selected_device_setting": setting,
        "sized_dimension_cm": sized,
        "safety_status": safety,
        "efficacy_status": efficacy,
    }
