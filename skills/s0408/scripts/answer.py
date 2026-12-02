from __future__ import annotations


def answer(facts):
    status_map = {"none": "on_schedule", "minor": "at_risk", "major": "delayed"}
    status = status_map[facts["delay_status"]]
    assignments = []
    total = 0
    for w, m in zip(facts["workers"], facts["machines"]):
        units = min(w["units_per_shift"], m["capacity_units"])
        assignments.append({"worker": w["name"], "machine": m["name"], "units": units, "status": status})
        total += units
    return {"assignments": assignments, "total_units": total}
