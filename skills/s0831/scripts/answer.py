from __future__ import annotations


def answer(facts):
    out = []
    for m in facts["measurements"]:
        v = m["value_mm"]
        lo = m["low_mm"]
        hi = m["high_mm"]
        if v < lo:
            status = "low"
        elif v > hi:
            status = "high"
        else:
            status = "normal"
        out.append({
            "name": m["name"],
            "value_mm": v,
            "low_mm": lo,
            "high_mm": hi,
            "status": status,
        })
    return {"measurements": out}
