from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    billed_sum = round(sum(item["billed_amount"] for item in facts["line_items"]), 2)
    approved_sum = round(sum(item["approved_amount"] for item in facts["line_items"]), 2)
    variance = round(billed_sum - approved_sum, 2)

    threshold = facts["cost_variance_threshold"]
    cost_status = "exceeds_threshold" if variance > threshold else "under_threshold"

    research_eligible = (
        "yes"
        if facts["study_inclusion_criteria_met"] == "yes" and facts["informed_consent_signed"] == "yes"
        else "no"
    )

    quality_met = (
        "yes"
        if (
            facts["vital_signs_recorded"] == "yes"
            and facts["treatment_plan_documented"] == "yes"
            and facts["follow_up_scheduled"] == "yes"
        )
        else "no"
    )

    return {
        "patient_id": facts["patient_id"],
        "encounter_id": facts["encounter_id"],
        "primary_diagnosis_code": facts["primary_diagnosis_code"],
        "secondary_diagnosis_codes": list(facts["secondary_diagnosis_codes"]),
        "procedure_codes": list(facts["procedure_codes"]),
        "total_billed_amount": billed_sum,
        "approved_cost_amount": approved_sum,
        "cost_variance_amount": variance,
        "cost_control_status": cost_status,
        "research_registry_eligible": research_eligible,
        "care_quality_measure_met": quality_met,
    }
