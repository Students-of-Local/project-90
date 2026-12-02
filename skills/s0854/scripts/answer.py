"""Compute the expected MRI order confirmation from facts."""
from __future__ import annotations


def answer(facts):
    contrast = facts["contrast_required"] == "yes"
    complete = facts["order_fields_present"] == facts["order_fields_required"]
    screen = facts["screen_result"]
    if screen == "clear":
        safety = "cleared"
    elif screen == "flag":
        safety = "needs_review"
    else:
        safety = "contraindicated"
    if safety == "contraindicated":
        status = "rejected"
    elif (not complete) or safety == "needs_review" or (contrast and facts["egfr_available"] == "no"):
        status = "hold"
    else:
        status = "confirmed"
    return {
        "patient_id": facts["patient_id"],
        "exam_type": facts["exam_type"],
        "body_region": facts["body_region"],
        "contrast_required": contrast,
        "order_complete": complete,
        "safety_screen_status": safety,
        "confirmation_status": status,
    }
