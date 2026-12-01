"""Answer key for s0124: accounting method compliance finding."""
from __future__ import annotations


def answer(facts):
    receipts = int(facts["receipts_thousands"])
    threshold = int(facts["threshold_thousands"])
    excess = 0
    if facts["method_books"] != facts["method_return"]:
        finding = "books_return_mismatch"
    elif facts["change"] == "changed" and facts["consent"] == "no_consent":
        finding = "unapproved_change"
    elif facts["method_return"] == "accrual":
        finding = "accrual_permitted"
    elif receipts > threshold:
        finding = "over_threshold"
        excess = receipts - threshold
    else:
        finding = "within_threshold"
    table = {
        "books_return_mismatch": ("noncompliant", "reconcile_records"),
        "unapproved_change": ("noncompliant", "require_form_3115"),
        "accrual_permitted": ("compliant", "accept_method"),
        "over_threshold": ("noncompliant", "require_accrual"),
        "within_threshold": ("compliant", "accept_method"),
    }
    det, act = table[finding]
    return {
        "taxpayer": facts["taxpayer"],
        "determination": det,
        "finding": finding,
        "action": act,
        "excess_thousands": excess,
    }
