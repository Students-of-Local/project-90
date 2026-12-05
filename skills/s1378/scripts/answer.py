from __future__ import annotations


def answer(facts):
    target = float(facts["target_units"])
    reqs = []
    for ing in facts["ingredients"]:
        q = round(float(ing["quantity_per_unit"]) * target, 2)
        reqs.append({"name": ing["name"], "quantity": q})
    measured = float(facts.get("measured_output", 0) or 0)
    yield_pct = 0.0 if target == 0 or measured == 0 else round(measured / target * 100, 2)
    return {"batch_id": facts["batch_id"], "requirements": reqs, "yield_percent": yield_pct}
