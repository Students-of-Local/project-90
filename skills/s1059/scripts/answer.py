from __future__ import annotations


def _r2(x: float) -> float:
    return round(x + 0.0, 2)


def answer(facts: dict) -> dict:
    base = float(facts["base_amount"])
    late = int(facts["days_late"]) > 0
    discount = 0.0 if late else _r2(base * float(facts["discount_rate_percent"]) / 100.0)
    late_fee = _r2(base * float(facts["late_fee_percent"]) / 100.0) if late else 0.0
    amount_due = _r2(base - discount + late_fee)
    return {
        "payee": facts["payee"],
        "payment_category": facts["payment_category"],
        "invoice_number": facts["invoice_number"],
        "base_amount": _r2(base),
        "discount_amount": discount,
        "late_fee": late_fee,
        "amount_due": amount_due,
        "check_date": facts["check_date"],
    }
