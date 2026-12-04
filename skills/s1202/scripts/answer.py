from __future__ import annotations


def answer(facts):
    lots = []
    total_qty = 0
    total_weight = 0.0
    total_value = 0.0
    for lot in facts["lots"]:
        value = round(lot["quantity"] * lot["unit_value"], 2)
        lots.append({
            "lot_id": lot["lot_id"],
            "quantity": lot["quantity"],
            "quality": lot["quality"],
            "material": lot["material"],
            "weight_kg": lot["weight_kg"],
            "test_result": lot["test_result"],
            "value": value,
        })
        total_qty += lot["quantity"]
        total_weight += lot["weight_kg"]
        total_value += value
    return {
        "site": facts["site"],
        "lots": lots,
        "total_quantity": total_qty,
        "total_weight_kg": round(total_weight, 2),
        "total_value": round(total_value, 2),
    }
