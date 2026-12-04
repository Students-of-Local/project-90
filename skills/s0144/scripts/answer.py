"""Build the expected shipment confirmation from the order facts."""


def answer(facts):
    items = [{"name": it["name"], "quantity": int(it["quantity"])} for it in facts["items"]]
    return {
        "subject": "Your order has shipped",
        "greeting": facts["customer_name"],
        "order_number": facts["order_number"],
        "payment_status": facts["payment_status"],
        "order_total": float(facts["order_total"]),
        "carrier": facts["carrier"],
        "tracking_number": facts["tracking_number"],
        "ship_date": facts["ship_date"],
        "items": items,
    }
