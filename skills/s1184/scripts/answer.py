from __future__ import annotations

from datetime import date, timedelta


def answer(facts: dict) -> dict:
    billed = float(facts["amount_billed"])
    paid = float(facts["amount_paid"])
    amount_due = round(billed - paid, 2)
    inv = date.fromisoformat(facts["invoice_date"])
    due = inv + timedelta(days=int(facts["response_window_days"]))
    return {
        "document_type": facts["document_type"],
        "reference_number": facts["reference_number"],
        "recipient": facts["customer_name"],
        "amount_due": amount_due,
        "invoice_date": inv.isoformat(),
        "response_due_date": due.isoformat(),
        "subject": facts["subject"],
    }
