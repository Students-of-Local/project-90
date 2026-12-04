from __future__ import annotations


def answer(facts):
    cash = 0.0
    card = 0.0
    gift = 0.0
    refund = 0.0
    for line in facts["sales_lines"]:
        t = line["tender"]
        a = float(line["amount"])
        if t == "cash":
            cash += a
        elif t == "card":
            card += a
        elif t == "gift_card":
            gift += a
        elif t == "refund":
            refund += a
    total = round(cash + card + gift - refund, 2)
    expected_cash = round(float(facts["opening_float"]) + cash - refund, 2)
    counted = round(float(facts["counted_cash"]), 2)
    variance = round(counted - expected_cash, 2)
    if abs(variance) < 0.005:
        status = "balanced"
    elif variance > 0:
        status = "over"
    else:
        status = "short"
    return {
        "store": facts["store"],
        "business_date": facts["business_date"],
        "cash_sales_total": round(cash, 2),
        "card_sales_total": round(card, 2),
        "total_receipts": total,
        "expected_cash": expected_cash,
        "counted_cash": counted,
        "variance": variance,
        "balance_status": status,
    }
