from __future__ import annotations

import json
import sys


def answer(facts):
    gross = 0.0
    for line in facts["lines"]:
        gross += line["unit_price"] * line["quantity"]
    refunds = sum(facts["refund_amounts"])
    expenses = sum(facts["expense_amounts"])
    gross = round(gross, 2)
    refunds = round(refunds, 2)
    expenses = round(expenses, 2)
    net = round(gross - refunds, 2)
    return {
        "gross_sales": gross,
        "refunds": refunds,
        "net_revenue": net,
        "total_expenses": expenses,
    }


if __name__ == "__main__":
    print(json.dumps(answer(json.loads(sys.stdin.read()))))
