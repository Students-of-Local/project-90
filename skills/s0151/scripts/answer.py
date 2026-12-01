from __future__ import annotations


def answer(facts):
    gross = 0.0
    for line in facts["sales"]:
        gross += line["quantity"] * line["unit_price"]
    gross = round(gross, 2)
    refunds = round(float(facts["refunds"]), 2)
    net = round(gross - refunds, 2)
    expenses = round(sum(float(x) for x in facts["expenses"]), 2)
    return {
        "merchant": facts["merchant"],
        "gross_sales": gross,
        "refunds": refunds,
        "net_revenue": net,
        "total_expenses": expenses,
    }
