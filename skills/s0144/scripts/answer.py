from __future__ import annotations

import datetime


def answer(facts):
    order = facts["order"]
    shipment = facts["shipment"]
    ship = datetime.date.fromisoformat(shipment["ship_date"])
    eta = ship + datetime.timedelta(days=shipment["transit_days"])
    return {
        "to": facts["customer"]["email"],
        "order_number": order["number"],
        "subject": facts["email_subject"],
        "body": facts["email_body"],
        "total_charged": order["total"],
        "currency": order["currency"],
        "carrier": shipment["carrier"],
        "tracking_number": shipment["tracking_number"],
        "estimated_delivery": eta.isoformat(),
    }
