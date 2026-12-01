from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "summary": facts["narrative"],
        "patient_id": facts["patient_id"],
        "visit_type": facts["visit_type"],
        "key_findings": list(facts["findings"]),
    }
