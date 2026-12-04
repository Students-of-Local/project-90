"""Deterministic answer for the medical records compilation family."""
from __future__ import annotations


def answer(facts):
    return {
        "record_number": facts["patient"]["record_number"],
        "patient_name": facts["patient"]["full_name"],
        "visit_date": facts["encounter"]["visit_date"],
        "visit_type": facts["encounter"]["visit_type"],
        "diagnoses": [
            {"description": d["description"], "status": d["status"]}
            for d in facts["diagnoses"]
        ],
        "treatments": [
            {"treatment": t["treatment"], "quantity": int(t["quantity"])}
            for t in facts["treatments"]
        ],
    }
