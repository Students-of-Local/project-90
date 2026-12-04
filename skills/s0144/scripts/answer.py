"""Reference answer for s0144: order/shipment confirmation e-mail delivery queue."""
from decimal import Decimal, ROUND_HALF_UP

SITES = {
    "ups": "ups.com",
    "fedex": "fedex.com",
    "usps": "usps.com",
    "dhl": "dhl.com",
    "none": "none",
}


def _total(order):
    t = Decimal(0)
    for ln in order["lines"]:
        t += Decimal(str(ln["quantity"])) * Decimal(str(ln["unit_price"]))
    t += Decimal(str(order["shipping_fee"]))
    return float(t.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _order_conf(o):
    if o["payment_status"] != "paid":
        return "hold"
    return "already_sent" if o["order_email_log"] == "done" else "send"


def _ship_conf(o):
    if o["payment_status"] != "paid":
        return "hold"
    st = o["shipment_status"]
    if st == "shipped":
        return "already_sent" if o["ship_email_log"] == "done" else "send"
    if st in ("packing", "backorder"):
        return "wait"
    return "hold"


def answer(facts):
    orders = []
    for o in facts["orders"]:
        orders.append({
            "order_id": o["order_id"],
            "greeting_name": o["customer_name"],
            "to_address": o["customer_email"],
            "order_total": _total(o),
            "order_confirmation": _order_conf(o),
            "shipment_confirmation": _ship_conf(o),
            "tracking_number": o["tracking_number"],
            "tracking_site": SITES[o["carrier"]],
        })
    return {
        "store_name": facts["store_name"],
        "from_address": facts["from_address"],
        "orders": orders,
    }
