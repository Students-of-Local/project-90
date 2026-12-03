from __future__ import annotations


def answer(facts: dict) -> dict:
    status = facts["transaction_status"]
    if status == "completed":
        tx = "Payment completed"
    elif status == "pending":
        tx = "Payment pending"
    else:
        tx = "Payment failed"
    shipment = facts["shipment"]
    shipped = bool(shipment.get("carrier") and shipment.get("tracking_number") and shipment.get("ship_date"))
    sh = "Shipped" if shipped else "Not yet shipped"
    subject = "Your order has shipped" if shipped else "Order confirmation"
    return {
        "to": facts["customer_email"],
        "subject": subject,
        "transaction_summary": tx,
        "shipment_summary": sh,
    }
