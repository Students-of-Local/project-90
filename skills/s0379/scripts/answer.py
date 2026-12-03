from __future__ import annotations


def answer(facts):
    return {
        "project_name": facts["project_name"],
        "design": facts["design"],
        "structure": facts["structure"],
        "materials": facts["materials"],
        "color": facts["color"],
        "equipment": facts["equipment"],
        "estimated_cost_usd": int(facts["estimated_cost_usd"]),
        "construction_weeks": int(facts["construction_weeks"]),
    }
