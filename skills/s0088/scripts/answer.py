from __future__ import annotations


def answer(facts: dict) -> dict:
    items = []
    all_ok = True
    for req in facts["requirements"]:
        if req["kind"] == "minimum":
            ok = req["observed"] >= req["limit"]
        else:
            ok = req["observed"] <= req["limit"]
        all_ok = all_ok and ok
        items.append({"name": req["name"], "status": "compliant" if ok else "non_compliant"})
    reserves = facts["reserves"]
    if reserves["balance"] < reserves["required_minimum"]:
        items.append({"name": "Reserve minimum", "status": "non_compliant"})
        all_ok = False
    return {
        "entity": facts["entity"],
        "period": facts["period"],
        "overall_compliant": all_ok,
        "items": items,
    }
