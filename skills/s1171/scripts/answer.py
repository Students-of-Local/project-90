from __future__ import annotations


def answer(facts):
    balance = float(facts["opening_balance"])
    for t in facts["transactions"]:
        amt = float(t["amount"])
        if t["kind"] == "credit":
            balance += amt
        else:
            balance -= amt
    commission = float(facts["sales_total"]) * float(facts["commission_rate_percent"]) / 100.0
    return {
        "account_name": facts["account_name"],
        "balance": round(balance, 2),
        "commission": round(commission, 2),
    }
