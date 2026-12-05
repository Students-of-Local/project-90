from __future__ import annotations


def answer(facts):
    value = facts["value"]
    status = "flagged" if value > facts["reference_max"] else "entered"
    return {
        "sample_id": facts["sample_id"],
        "collection_date": facts["collection_date"],
        "analyte": facts["analyte"],
        "value": value,
        "unit": facts["unit"],
        "status": status,
    }
