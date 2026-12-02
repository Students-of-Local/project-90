from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "animal_name": facts["animal_name"],
        "species": facts["species"],
        "date": facts["observation_date"],
        "health_status": facts["health_status"],
        "diet_item": facts["diet_item"],
        "diet_amount_g": int(facts["diet_amount_g"]),
        "behavior_note": facts["behavior_note"],
        "behavior_category": facts["behavior_category"],
    }
