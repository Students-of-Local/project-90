from __future__ import annotations


def answer(facts: dict) -> dict:
    reading = float(facts["contaminant_reading"])
    limit = float(facts["regulatory_limit"])
    margin = round(limit - reading, 6)
    status = "met" if reading <= limit else "not_met"
    return {
        "property_name": facts["property_name"],
        "parcel_id": facts["parcel_id"],
        "compliance_status": status,
        "margin": margin,
    }
