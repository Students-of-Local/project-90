"""Compute the inventory transfer form from facts."""
from __future__ import annotations


def answer(facts):
    t = facts["transfer"]
    qty = int(t["quantity"])
    unit_value = float(t["unit_value"])
    total = round(qty * unit_value, 2)
    return {
        "transfer_no": t["transfer_no"],
        "date": t["date"],
        "from_location": t["from_location"],
        "to_location": t["to_location"],
        "item_code": t["item_code"],
        "item_name": t["item_name"],
        "quantity": qty,
        "unit_value": unit_value,
        "unit": t["unit"],
        "transfer_total": total,
    }
