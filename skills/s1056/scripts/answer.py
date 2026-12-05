from __future__ import annotations

ACCOUNTS = {"office_supplies": "6100", "travel": "6200", "software": "6300", "utilities": "6400"}


def answer(facts):
    lines = []
    total = 0.0
    for ln in facts["lines"]:
        amt = float(ln["amount"])
        total += amt
        lines.append({"description": ln["description"], "account_code": ACCOUNTS[ln["category"]], "amount": amt})
    return {
        "document_no": facts["document_no"],
        "period": facts["period"],
        "lines": lines,
        "total": round(total, 2),
    }
