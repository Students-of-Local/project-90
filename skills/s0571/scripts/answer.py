from __future__ import annotations


def answer(facts: dict) -> dict:
    p = facts["paperwork"]
    consent = p["consent_form"]
    intake = p["intake_status"]
    return {
        "client_id": facts["client_id"],
        "attendance_rate": round(float(facts["attendance_rate"]), 1),
        "consent_form": consent,
        "intake_status": intake,
        "paperwork_complete": consent == "signed" and intake == "complete",
    }
