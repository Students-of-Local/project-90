from __future__ import annotations


def answer(facts):
    items = [{"reference": it["reference"], "amount": float(it["amount"])} for it in facts["items"]]
    total = round(sum(i["amount"] for i in items), 2)
    return {
        "addressee": facts["customer"]["name"],
        "account_number": facts["account"]["number"],
        "statement_date": facts["account"]["statement_date"],
        "discrepancy_kind": facts["discrepancy"]["kind"],
        "discrepancy_amount": float(facts["discrepancy"]["amount"]),
        "outstanding_total": total,
        "outstanding_items": items,
    }
