from __future__ import annotations


def answer(facts):
    base = float(facts["base_fee"])
    surcharge = float(facts["surcharge"])
    waiver = float(facts["waiver_percent"]) / 100.0
    paid = float(facts["amount_paid"])
    fee_due = round((base + surcharge) * (1.0 - waiver), 2)
    balance = round(max(fee_due - paid, 0.0), 2)
    if paid <= 0:
        status = "unpaid"
    elif balance <= 0:
        status = "paid_in_full"
    else:
        status = "partially_paid"
    return {
        "applicant": facts["applicant"],
        "license_type": facts["license_type"],
        "fee_due": fee_due,
        "amount_paid": round(paid, 2),
        "balance_due": balance,
        "collection_status": status,
    }
