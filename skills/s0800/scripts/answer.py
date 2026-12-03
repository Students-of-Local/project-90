from __future__ import annotations


def answer(facts):
    results = []
    for m in facts["measurements"]:
        results.append({
            "name": m["name"],
            "value": m["value"],
            "unit": m["unit"],
            "status": m["status"],
        })
    return {
        "addressee": facts["referring_physician"],
        "patient_ref": facts["patient_ref"],
        "study_type": facts["study"]["study_type"],
        "study_date": facts["study"]["study_date"],
        "results": results,
        "overall_impression": facts["overall_impression"],
    }
