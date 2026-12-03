from __future__ import annotations


def answer(facts):
    repairs = []
    for r in facts["repairs"]:
        repairs.append({
            "timepiece_type": r["timepiece_type"],
            "model_number": r["model_number"],
            "serial_number": r["serial_number"],
            "work_performed": r["work_performed"],
            "charge_dollars": r["charge_dollars"],
        })
    return {"shop_name": facts["shop_name"], "repairs": repairs}
