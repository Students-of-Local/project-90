from __future__ import annotations


def answer(facts):
    arrangements = []
    total = 0.0
    for c in facts["charges"]:
        amt = float(c["amount"])
        total += amt
        arrangements.append({
            "charge_type": c["charge_type"],
            "amount": c["amount"],
            "payment_method": c["payment_method"],
        })
    return {
        "shipment_ref": facts["shipment_ref"],
        "total_payable": round(total, 2),
        "payment_arrangements": arrangements,
    }
