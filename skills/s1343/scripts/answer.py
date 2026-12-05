from __future__ import annotations


def answer(facts):
    repairs = []
    for r in facts["repairs"]:
        repairs.append({
            "item_type": r["item_type"],
            "serial_number": r["serial_number"],
            "model_number": r["model_number"],
            "work_performed": r["work_performed"],
            "charge_dollars": float(r["charge_dollars"]),
        })
    return {"total_repairs": len(repairs), "repairs": repairs}
