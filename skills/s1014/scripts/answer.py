from __future__ import annotations


def answer(facts: dict) -> dict:
    out = []
    for p in facts["positions"]:
        out.append({
            "instrument": p["instrument"],
            "side": p["side"],
            "quantity": int(p["quantity"]),
            "realized_result": float(p["realized_result"]),
        })
    return {"positions": out}
