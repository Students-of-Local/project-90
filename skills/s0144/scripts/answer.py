from __future__ import annotations


def answer(facts):
    return {
        "subject": facts["subject_text"],
        "order_id": facts["order"]["id"],
        "customer_name": facts["order"]["customer_name"],
        "ship_date": facts["shipment"]["ship_date"],
        "carrier": facts["shipment"]["carrier"],
        "tracking_number": facts["shipment"]["tracking_number"],
        "total": float(facts["order"]["total"]),
    }
