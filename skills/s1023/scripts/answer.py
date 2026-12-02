"""Deterministic answer for family s1023."""
from __future__ import annotations


def answer(facts):
    dept = "merchandise_fulfillment" if facts["category"] == "merchandise" else "materials_fulfillment"
    lines = facts["lines"]
    total = 0.0
    for line in lines:
        total += line["quantity"] * line["unit_price"]
    return {
        "customer": facts["customer"],
        "order_ref": facts["order_ref"],
        "department": dept,
        "line_count": len(lines),
        "total": round(total, 2),
    }
