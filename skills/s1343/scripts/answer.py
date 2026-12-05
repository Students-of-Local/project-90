from __future__ import annotations


WORK_TYPES = ["wristwatch", "pocket watch", "mantel clock", "wall clock", "grandfather clock"]


def answer(facts: dict) -> dict:
    items = facts["items"]
    counts = {k: 0 for k in WORK_TYPES}
    repairs = []
    for it in items:
        counts[it["timepiece_type"]] += 1
        repairs.append({
            "ticket_no": it["ticket_no"],
            "timepiece_type": it["timepiece_type"],
            "model_no": it["model_no"],
            "serial_no": it["serial_no"],
            "work_performed": it["work_performed"],
            "charge_dollars": float(it["charge_dollars"]),
        })
    return {"shop": facts["shop"], "counts_by_type": counts, "repairs": repairs}
