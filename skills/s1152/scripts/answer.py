from __future__ import annotations

import re

_TYPE_MAP = {
    "checking": "checking",
    "savings": "savings",
    "certificate": "certificate",
    "money_market": "money_market",
}


def answer(facts: dict) -> dict:
    holder = facts["holder_name"]
    account_type = _TYPE_MAP[facts["account_type"]]
    deposit = int(facts["opening_deposit_dollars"])
    complete = facts["identity_verified"] == "yes" and facts["signature_present"] == "yes"
    status = "complete" if complete else "incomplete"
    if complete:
        location = "new_accounts_drawer"
    else:
        location = "hold_for_review"
    forms = [
        {"form_name": f["form_name"], "form_number": f["form_number"]}
        for f in facts["forms"]
    ]
    return {
        "account_holder": holder,
        "account_type": account_type,
        "opening_deposit_dollars": deposit,
        "entry_status": status,
        "filing_location": location,
        "related_forms": forms,
    }
