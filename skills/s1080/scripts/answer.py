from __future__ import annotations


def answer(facts):
    loan = facts["loan"]
    balance = round(loan["principal"] - loan["payments_posted"], 2)
    return {
        "account_number": loan["account_number"],
        "balance": balance,
        "next_due_date": loan["next_due_date"],
        "status": loan["status"],
    }
