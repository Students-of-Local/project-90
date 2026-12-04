from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "form_type": facts["request_type"],
        "customer_name": facts["customer_name"],
        "service_name": facts["service_name"],
        "reference_number": facts["reference_number"],
        "event_date": facts["event_date"],
        "service_level": facts["service_level"],
        "item_count": facts["item_count"],
    }
