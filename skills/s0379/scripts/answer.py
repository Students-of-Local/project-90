from __future__ import annotations

import math


def answer(facts: dict) -> dict:
    cost = facts["quantity"] * facts["unit_cost_usd"] + facts["overhead_usd"]
    weeks = math.ceil(facts["crew_weeks_per_unit"] * facts["quantity"] / facts["parallel_crews"])
    return {
        "project": facts["project_name"],
        "structure_type": facts["structure_type"],
        "primary_material": facts["primary_material"],
        "color_finish": facts["color_finish"],
        "equipment_count": facts["equipment_count"],
        "estimated_cost_usd": int(cost),
        "construction_weeks": int(weeks),
    }
