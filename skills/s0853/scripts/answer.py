from __future__ import annotations


def answer(facts):
    return {
        "patient_name": facts["patient_name"],
        "drug_name": facts["drug_name"],
        "strength_mg": facts["strength_mg"],
        "dose_units": facts["dose_units"],
        "frequency_per_day": facts["frequency_per_day"],
        "quantity": facts["quantity"],
        "refills": facts["refills"],
        "prescriber_name": facts["prescriber_name"],
    }
