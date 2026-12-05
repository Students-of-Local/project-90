from __future__ import annotations


def answer(facts: dict) -> dict:
    capacity_ok = facts["cargo_weight_kg"] <= facts["max_capacity_kg"]
    securing_ok = facts["securing_points"] >= facts["required_securing_points"]
    stability_ok = facts["stability_factor"] >= facts["min_stability_factor"]
    return {
        "vehicle_id": facts["vehicle_id"],
        "cargo_name": facts["cargo_name"],
        "capacity_ok": bool(capacity_ok),
        "securing_ok": bool(securing_ok),
        "stability_ok": bool(stability_ok),
        "transportable": bool(capacity_ok and securing_ok and stability_ok),
    }
