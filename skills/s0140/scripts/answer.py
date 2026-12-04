"""Answer key for s0140: review orders, total demand per product, quantity to buy."""
from __future__ import annotations


def answer(facts):
    demand = {}
    orders_out = []
    for o in facts["orders"]:
        counted = o["status"] == "confirmed"
        orders_out.append({
            "order_no": o["order_no"],
            "product": o["product"],
            "quantity": int(o["quantity"]),
            "decision": "count" if counted else "skip",
        })
        if counted:
            demand[o["product"]] = demand.get(o["product"], 0) + int(o["quantity"])
    products_out = []
    for p in facts["products"]:
        d = demand.get(p["name"], 0)
        have = int(p["on_hand"])
        to_buy = d - have if d > have else 0
        if d == 0:
            action = "no_demand"
        elif d > have:
            action = "buy"
        else:
            action = "covered"
        products_out.append({
            "product": p["name"],
            "on_hand": have,
            "demand": d,
            "to_buy": to_buy,
            "action": action,
        })
    return {"orders": orders_out, "products": products_out}
