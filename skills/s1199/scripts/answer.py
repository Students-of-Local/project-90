from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "form_type": facts["request_type"],
        "customer_name": facts["customer_name"],
        "effective_date": facts["effective_date"],
        "service_level": facts["service_level"],
        "tracking_number": facts["tracking_number"],
    }
