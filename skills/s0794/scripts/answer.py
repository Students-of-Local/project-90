from __future__ import annotations

MODALITY_ORDER = ["CT", "MRI", "X-ray", "Ultrasound", "Mammography", "Fluoroscopy", "Nuclear Medicine"]


def answer(facts: dict) -> dict:
    return {
        "procedure_name": facts["procedure_name"],
        "modality": facts["modality"],
        "performed_date": facts["performed_date"],
        "indication": facts["indication"],
        "technique_note": facts["technique_note"],
        "contrast_given": facts["contrast_given"],
        "interpretation_category": facts["interpretation_category"],
        "key_finding": facts["key_finding"],
        "outcome_status": facts["outcome_status"],
        "followup_recommended": facts["followup_recommended"],
    }
