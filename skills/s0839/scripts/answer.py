from __future__ import annotations


def answer(facts: dict) -> dict:
    devices = []
    for r in facts["requirements"]:
        devices.append({
            "device": r["device"],
            "purpose": r["purpose"],
            "placement": r["placement"],
        })
    return {"plan_id": facts["plan_id"], "devices": devices}
