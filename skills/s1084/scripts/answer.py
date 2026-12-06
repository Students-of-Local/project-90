from __future__ import annotations

import datetime
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    c_name = str(facts["customer_name"])
    acct = str(facts["account_number"])
    st_date_str = str(facts["statement_date"])
    issue_cat = str(facts["issue_category"])
    st_bal = round(float(facts["statement_balance"]), 2)
    diff_amt = round(float(facts["unpaid_or_discrepant_amount"]), 2)
    days = int(facts["notice_period_days"])

    st_dt = datetime.date.fromisoformat(st_date_str)
    deadline_dt = st_dt + datetime.timedelta(days=days)
    action_deadline = deadline_dt.isoformat()

    if issue_cat == "discrepancy":
        issue_type = "discrepancy"
        corr_type = "reconciliation_letter"
        mail_method = "standard_first_class"
        adj_bal = round(st_bal - diff_amt, 2)
    else:
        issue_type = "outstanding_unpaid"
        if diff_amt > 500.00:
            corr_type = "formal_demand"
            mail_method = "certified_mail"
        else:
            corr_type = "statement_notice"
            mail_method = "standard_first_class"
        adj_bal = round(st_bal + diff_amt, 2)

    return {
      "customer_name": c_name,
      "account_number": acct,
      "statement_date": st_date_str,
      "issue_type": issue_type,
      "correspondence_type": corr_type,
      "mailing_method": mail_method,
      "statement_balance": st_bal,
      "unpaid_or_discrepant_amount": diff_amt,
      "adjusted_balance": adj_bal,
      "action_deadline": action_deadline,
    }
