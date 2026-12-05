from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "sample_id": facts["sample_id"],
        "collection_date": facts["collection_date"],
        "analyte": facts["analyte"],
        "result_value": facts["result_value"],
        "unit": facts["unit"],
        "status": facts["status"],
    }
