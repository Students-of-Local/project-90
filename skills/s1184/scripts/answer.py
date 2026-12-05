from __future__ import annotations

import datetime


def answer(facts: dict) -> dict:
    disputed = float(facts["amounts"]["disputed_amount"])
    rate = float(facts["amounts"]["tax_rate"])
    with_tax = round(disputed * (1 + rate / 100.0), 2)
    issue = datetime.date.fromisoformat(facts["dates"]["issue_date"])
    due = issue + datetime.timedelta(days=int(facts["dates"]["terms_days"]))
    return {
        "customer_name": facts["customer"]["name"],
        "account": facts["customer"]["account"],
        "document_kind": facts["document"]["kind"],
        "reference": facts["document"]["reference"],
        "disputed_with_tax": with_tax,
        "due_date": due.isoformat(),
    }
