from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    sbp = int(facts["systolic_bp_mmhg"])
    dbp = int(facts["diastolic_bp_mmhg"])
    fhr = int(facts["fetal_heart_rate_bpm"])
    ga = int(facts["gestational_age_weeks"])
    dilation = float(facts["cervical_dilation_cm"])

    if sbp >= 160 or dbp >= 110 or fhr < 110 or fhr > 160:
        acuity = "emergent"
    elif ga < 37 or dilation >= 6.0 or sbp >= 140 or dbp >= 90:
        acuity = "urgent"
    else:
        acuity = "routine"

    return {
        "record_id": facts["record_id"],
        "patient_full_name": facts["patient_full_name"],
        "encounter_date": facts["encounter_date"],
        "gestational_age_weeks": ga,
        "fetal_heart_rate_bpm": fhr,
        "cervical_dilation_cm": dilation,
        "systolic_bp_mmhg": sbp,
        "diastolic_bp_mmhg": dbp,
        "triage_acuity": acuity,
        "transfer_narrative_summary": facts["narrative_summary"],
    }
