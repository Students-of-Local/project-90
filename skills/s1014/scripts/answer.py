from __future__ import annotations


def answer(facts):
    positions = []
    for p in facts["positions"]:
        q = p["quantity"]
        market_value = p["market_price"] * abs(q) * (1 if q >= 0 else -1)
        unrealized = round(market_value - p["cost_basis"], 2)
        realized = round(p["realized_gain"], 2)
        positions.append({
            "symbol": p["symbol"],
            "quantity": q,
            "unrealized_gain": unrealized,
            "realized_gain": realized,
            "total_result": round(unrealized + realized, 2),
        })
    return {"account_id": facts["account_id"], "positions": positions}
