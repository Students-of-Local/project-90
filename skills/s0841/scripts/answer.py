from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "patient_id": facts["patient_id"],
        "visit_date": facts["visit_date"],
        "condition": facts["condition"],
        "treatment": facts["treatment"],
        "record_count": int(facts["record_count"]),
        "record_status": facts["record_status"],
    }
