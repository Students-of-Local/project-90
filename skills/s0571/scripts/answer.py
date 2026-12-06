from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    score = float(facts["score_percent"])
    if score < 50.0:
        impairment = "mild"
    elif score < 75.0:
        impairment = "moderate"
    else:
        impairment = "severe"

    if facts["consent_form_on_file"] == "no":
        doc_status = "flagged_missing_consent"
    elif int(facts["days_since_session"]) > 7:
        doc_status = "flagged_overdue"
    else:
        doc_status = "complete"

    return {
        "client_id": str(facts["client_id"]),
        "client_name": str(facts["client_name"]),
        "session_date": str(facts["session_date"]),
        "service_code": str(facts["service_code"]),
        "session_duration_minutes": int(facts["session_duration_minutes"]),
        "assessment_instrument": str(facts["assessment_instrument"]),
        "score_percent": round(score, 2),
        "impairment_level": impairment,
        "risk_category": str(facts["risk_category"]),
        "progress_rating": str(facts["progress_rating"]),
        "documentation_status": doc_status,
    }
