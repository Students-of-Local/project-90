from __future__ import annotations


def answer(facts: dict) -> dict:
    sales = round(float(facts["sales_total"]), 2)
    cash_counted = float(facts["cash_counted"])
    card = round(float(facts["card_settled"]), 2)
    other = round(float(facts["other_tender"]), 2)
    float_amt = float(facts["cash_float"])
    cash_receipts = round(cash_counted - float_amt, 2)
    expected_cash = round(sales - card - other, 2)
    variance = round(cash_receipts - expected_cash, 2)
    if abs(variance) < 0.005:
        status = "balanced"
    elif variance > 0:
        status = "over"
    else:
        status = "short"
    return {
        "outlet": facts["outlet"],
        "business_date": facts["business_date"],
        "cash_receipts": cash_receipts,
        "card_receipts": card,
        "other_receipts": other,
        "total_receipts": sales,
        "expected_cash": expected_cash,
        "variance": variance,
        "status": status,
    }
