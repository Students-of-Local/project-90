"""Answer key for s0124: accounting method review."""
from __future__ import annotations


def answer(facts):
    total = int(facts["receipts_oldest"]) + int(facts["receipts_middle"]) + int(facts["receipts_latest"])
    over = total > 3 * int(facts["receipts_limit"])
    entity = facts["entity_type"]
    inventory = facts["has_inventory"] == "inventory"
    method = facts["method_used"]

    if entity == "c_corporation" and over:
        provision = "IRC 448"
        permitted = ["accrual"]
    elif inventory and over:
        provision = "IRC 471"
        permitted = ["accrual", "hybrid"]
    else:
        provision = "IRC 446"
        permitted = ["cash", "accrual", "hybrid"]

    appropriate = method in permitted
    if not appropriate:
        finding = "wrong_method"
    elif facts["return_method"] == "changed":
        finding = "unapproved_change"
    else:
        finding = "compliant"

    return {
        "taxpayer": facts["taxpayer"],
        "three_year_receipts_total": total,
        "limit_test": "over_limit" if over else "at_or_under_limit",
        "governing_provision": provision,
        "method_appropriate": "appropriate" if appropriate else "not_appropriate",
        "finding": finding,
    }
