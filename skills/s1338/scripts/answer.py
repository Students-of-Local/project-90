from __future__ import annotations


def answer(facts):
    repairs = [{"repair": e["repair"]} for e in facts["log"]]
    total = 0.0
    for e in facts["log"]:
        total += float(e["hours"])
    parts = [{"name": p["name"], "quantity": int(p["quantity"])} for p in facts["parts"]]
    return {
        "customer": facts["customer"],
        "equipment": facts["equipment"],
        "repairs": repairs,
        "total_hours": round(total, 6),
        "parts_used": parts,
    }
