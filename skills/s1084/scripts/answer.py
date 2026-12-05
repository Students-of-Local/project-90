from __future__ import annotations

import datetime


def _direction(diff: float) -> str:
    if abs(diff) < 1e-9:
        return "none"
    return "customer_owes_bank" if diff > 0 else "bank_owes_customer"


def answer(facts: dict) -> dict:
    cust = facts["customer"]
    acct = facts["account"]
    diff = round(acct["statement_balance"] - acct["ledger_balance"], 2)
    items = []
    for it in facts["unpaid_items"]:
        items.append({
            "item_date": it["item_date"],
            "description": it["description"],
            "amount": round(float(it["amount"]), 2),
            "status": it["status"],
        })
    action = "deposit_funds" if diff > 0 else ("call_branch" if diff < 0 else "no_action")
    return {
        "addressee": {
            "name": cust["name"],
            "street": cust["street"],
            "city_state_zip": cust["city_state_zip"],
        },
        "subject": facts["letter"]["subject"],
        "body_paragraphs": list(facts["letter"]["body_paragraphs"]),
        "discrepancy_summary": {
            "account_last4": acct["last4"],
            "statement_balance": round(acct["statement_balance"], 2),
            "ledger_balance": round(acct["ledger_balance"], 2),
            "difference": diff,
            "direction": _direction(diff),
        },
        "unpaid_items": items,
        "requested_action": action,
        "enclosures": list(facts["enclosures"]),
        "mailing": {
            "mail_class": "first_class",
            "send_by": datetime.date.fromisoformat(facts["mailing_deadline"]).isoformat(),
        },
    }
