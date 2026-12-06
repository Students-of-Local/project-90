from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    systolic = int(facts["systolic_bp"])
    diastolic = int(facts["diastolic_bp"])

    if systolic >= 140 or diastolic >= 90:
        bp_status = "hypertensive"
    elif (systolic >= 120 and systolic < 140) and diastolic < 90:
        bp_status = "elevated"
    else:
        bp_status = "normal"

    meal_pct = int(facts["meal_percentage_consumed"])
    if meal_pct <= 25:
        appetite_rating = "poor"
    elif meal_pct <= 74:
        appetite_rating = "fair"
    else:
        appetite_rating = "good"

    return {
        "patient_id": str(facts["patient_id"]),
        "patient_name": str(facts["patient_name"]),
        "shift_date": str(facts["shift_date"]),
        "vital_signs": {
            "systolic_bp": systolic,
            "diastolic_bp": diastolic,
            "heart_rate_bpm": int(facts["heart_rate_bpm"]),
            "respiratory_rate_bpm": int(facts["respiratory_rate_bpm"]),
            "temperature_f": float(facts["temperature_f"]),
            "bp_status": bp_status,
        },
        "eating_habits": {
            "meal_percentage_consumed": meal_pct,
            "fluid_intake_ml": int(facts["fluid_intake_ml"]),
            "appetite_rating": appetite_rating,
        },
        "behavior": {
            "agitation_level": str(facts["agitation_level"]),
            "social_interaction": str(facts["social_interaction"]),
        },
        "progress_notes": {
            "mood_affect": str(facts["mood_affect"]),
            "goal_progress": str(facts["goal_progress"]),
        },
        "treatments": {
            "medication_adherence": str(facts["medication_adherence"]),
            "therapy_session_attended": str(facts["therapy_session_attended"]),
        },
        "discharge_plans": {
            "readiness_status": str(facts["readiness_status"]),
        },
    }
