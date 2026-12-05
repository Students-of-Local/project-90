from __future__ import annotations


def answer(facts):
    disc_total = round(sum(d["amount"] for d in facts["discrepancies"]), 2)
    unpaid_total = round(sum(u["amount"] for u in facts["unpaid_items"]), 2)
    owed = round(facts["account"]["ending_balance"] + disc_total + unpaid_total, 2)
    return {
        "customer_name": facts["customer"]["name"],
        "account_number": facts["account"]["number"],
        "statement_date": facts["account"]["statement_date"],
        "discrepancy_total": disc_total,
        "unpaid_total": unpaid_total,
        "amount_owed": owed,
        "mailing_method": facts["mailing"]["method"],
        "mail_date": facts["mailing"]["mail_date"],
    }
