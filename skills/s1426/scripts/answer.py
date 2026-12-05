from __future__ import annotations

import math


def answer(facts):
    item = facts["item"]
    book_balance = item["book_qty"] + item["receipts_qty"] - item["issues_qty"]
    variance = item["counted_qty"] - book_balance
    if variance == 0:
        variance_status = "match"
    elif variance < 0:
        variance_status = "shortage"
    else:
        variance_status = "overage"
    stock_position = item["counted_qty"] + item["open_orders_qty"]
    needed = item["reorder_point"] - stock_position
    if needed > 0:
        multiple = item["order_multiple"]
        reorder_quantity = int(math.ceil(needed / multiple) * multiple)
        reorder_needed = "yes"
    else:
        reorder_quantity = 0
        reorder_needed = "no"
    reorder_value = round(reorder_quantity * item["unit_cost"] + 0.0, 2)
    usable = "yes" if item["condition"] == "serviceable" else "no"
    return {
        "depot": facts["depot"],
        "part_no": item["part_no"],
        "book_balance": book_balance,
        "variance": variance,
        "variance_status": variance_status,
        "stock_position": stock_position,
        "reorder_needed": reorder_needed,
        "reorder_quantity": reorder_quantity,
        "reorder_value": reorder_value,
        "usable_for_issue": usable,
    }
