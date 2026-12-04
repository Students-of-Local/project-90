"""Answer key for s0124: accounting method appropriateness and compliance."""
from __future__ import annotations


def answer(facts):
    over = facts["avg_gross_receipts"] > facts["gross_receipts_limit"]
    receipts_test = "over_limit" if over else "at_or_under_limit"

    if facts["entity_type"] == "tax_shelter":
        required = "accrual_required"
    elif facts["entity_type"] == "c_corporation" and over:
        required = "accrual_required"
    elif facts["inventory"] == "material" and over:
        required = "accrual_required"
    else:
        required = "any_method_allowed"

    if required == "accrual_required" and facts["method_used"] != "accrual":
        appropriate = "not_appropriate"
    else:
        appropriate = "appropriate"

    if appropriate == "not_appropriate":
        issue = "method_not_permitted"
    elif facts["method_change"] == "unapproved":
        issue = "unapproved_change"
    elif facts["books_method"] == "different":
        issue = "books_differ"
    else:
        issue = "none"

    finding = "compliant" if issue == "none" else "noncompliant"
    return {
        "taxpayer": facts["taxpayer_name"],
        "receipts_test": receipts_test,
        "required_method": required,
        "method_appropriate": appropriate,
        "issue": issue,
        "finding": finding,
    }
