from __future__ import annotations


def answer(facts):
    items = []
    compliant = 0
    non_compliant = 0
    for req in facts["requirements"]:
        if req["program_status"] == "addressed":
            status = "compliant"
            compliant += 1
        else:
            status = "non_compliant"
            non_compliant += 1
        items.append({"requirement_id": req["requirement_id"], "compliance": status})
    return {
        "carrier_name": facts["carrier_name"],
        "program_name": facts["program_name"],
        "standard_name": facts["standard_name"],
        "items": items,
        "compliant_count": compliant,
        "non_compliant_count": non_compliant,
    }
