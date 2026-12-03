from __future__ import annotations


def answer(facts: dict) -> dict:
    lines = []
    total_qty = 0
    total_value = 0.0
    for ln in facts["lines"]:
        qty = int(ln["quantity"])
        value = round(qty * float(ln["unit_value"]), 2)
        lines.append({
            "item_name": ln["item_name"],
            "item_code": ln["item_code"],
            "quantity": qty,
            "line_value": value,
        })
        total_qty += qty
        total_value += value
    return {
        "transfer_reference": facts["transfer_reference"],
        "transfer_date": facts["transfer_date"],
        "source_location": facts["source_location"],
        "destination_location": facts["destination_location"],
        "movement_status": facts["movement_status"],
        "lines": lines,
        "total_quantity": total_qty,
        "total_value": round(total_value, 2),
    }
