from __future__ import annotations


def answer(facts):
    reqs = []
    for r in facts["requirements"]:
        if r["element_present"] == "no":
            gap = "missing_element"
        elif r["carrier_value"] < r["minimum_required"]:
            gap = "below_minimum"
        elif r["frequency_carrier"] == 0:
            gap = "no_documented_testing"
        elif r["frequency_carrier"] != r["frequency_required"]:
            gap = "wrong_frequency"
        else:
            gap = "none"
        reqs.append({
            "requirement_id": r["id"],
            "status": "met" if gap == "none" else "not_met",
            "gap": gap,
        })
    overall = "compliant" if all(q["status"] == "met" for q in reqs) else "non_compliant"
    return {
        "item_name": facts["carrier_item"]["name"],
        "item_kind": facts["carrier_item"]["kind"],
        "overall_status": overall,
        "requirements": reqs,
    }
