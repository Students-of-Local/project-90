from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "patient_name": facts["patient"]["name"],
        "visit_date": facts["encounter"]["date"],
        "summary": facts["findings"],
        "next_visit_days": int(facts["plan"]["next_visit_days"]),
    }
