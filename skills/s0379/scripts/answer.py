from __future__ import annotations


def answer(facts: dict) -> dict:
    base = float(facts["base_cost_usd"])
    cost = base
    return {
        "project": facts["project_name"],
        "design": facts["design_summary"],
        "structure": facts["structure_spec"],
        "materials": [
            {"item": m["item"], "quantity": int(m["quantity"])} for m in facts["materials"]
        ],
        "color": facts["color_scheme"],
        "equipment": list(facts["equipment"]),
        "estimated_cost_usd": cost,
        "construction_weeks": int(facts["construction_weeks"]),
    }
