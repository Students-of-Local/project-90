from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _money(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    shipment = facts["shipment"]
    items = []
    for it in facts["items"]:
        items.append({
            "name": it["name"],
            "quantity": it["quantity"],
            "line_total": _money(it["quantity"] * it["unit_price"]),
        })
    return {
        "order_number": facts["order_number"],
        "customer_email": facts["customer_email"],
        "confirmation_date": shipment["ship_date"],
        "payment_status": facts["payment_status"],
        "shipment": {
            "carrier": shipment["carrier"],
            "tracking_number": shipment["tracking_number"],
            "ship_date": shipment["ship_date"],
            "estimated_delivery": shipment["estimated_delivery"],
        },
        "items": items,
        "order_total": _money(facts["order_total"]),
        "currency": facts["currency"],
    }
