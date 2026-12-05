from __future__ import annotations


def answer(facts):
    route = facts["route"]
    return {
        "patient_name": facts["patient_name"],
        "drug_name": facts["drug_name"],
        "strength_mg": facts["strength_mg"],
        "quantity": facts["quantity"],
        "refills": facts["refills"],
        "prescriber_name": facts["prescriber_name"],
        "written_date": facts["written_date"],
        "route": route,
    }
