"""Answer key for s0140: review farm orders, total firm demand, quantity to buy."""
from __future__ import annotations


def answer(facts):
    demand = {}
    out_orders = []
    for o in facts["orders"]:
        counted = o["status"] == "confirmed"
        if counted:
            demand[o["product"]] = demand.get(o["product"], 0) + int(o["quantity"])
        out_orders.append(
            {
                "order_no": o["order_no"],
                "product": o["product"],
                "quantity": int(o["quantity"]),
                "counted": "yes" if counted else "no",
            }
        )
    out_products = []
    for row in facts["inventory"]:
        d = demand.get(row["product"], 0)
        on_hand = int(row["on_hand"])
        inbound = int(row["inbound"])
        to_buy = max(0, d - on_hand - inbound)
        out_products.append(
            {
                "product": row["product"],
                "demand": d,
                "on_hand": on_hand,
                "inbound": inbound,
                "to_buy": to_buy,
                "action": "buy" if to_buy > 0 else "no_purchase",
            }
        )
    return {"orders": out_orders, "products": out_products}
