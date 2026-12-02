from __future__ import annotations


def answer(facts):
    abnormalities = []
    for m in facts["measurements"]:
        v = m["value"]
        if v > m["ref_high"]:
            abnormalities.append({"name": m["name"], "direction": "high"})
        elif v < m["ref_low"]:
            abnormalities.append({"name": m["name"], "direction": "low"})
    return {"patient_label": facts["patient_label"], "abnormalities": abnormalities}
