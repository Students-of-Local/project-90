from __future__ import annotations


def answer(facts):
    out = []
    for p in facts["positions"]:
        out.append({
            "instrument": p["instrument"],
            "side": p["side"],
            "quantity": int(p["quantity"]),
            "realized_pnl": float(p["realized_pnl"]),
            "unrealized_pnl": float(p["unrealized_pnl"]),
        })
    return {"positions": out}
