from __future__ import annotations


def answer(facts: dict) -> dict:
    t = facts["transaction"]
    p = facts["patron"]
    approved = min(t["requested_amount"], t["instrument_face_value"], t["max_cash_limit"])
    fee = round(approved * t["fee_percent"] / 100.0, 2)
    approved = round(approved, 2)
    net = round(approved - fee, 2)
    override = facts["policy"]["exception_status"] == "supervisor_override"
    if p["account_status"] == "self_excluded" or (p["account_status"] == "flagged" and not override):
        disposition = "declined"
    elif approved < t["requested_amount"]:
        disposition = "partial"
    else:
        disposition = "approved"
    return {
        "patron_name": p["name"],
        "transaction_type": t["type"],
        "approved_amount": approved,
        "fee_amount": fee,
        "net_cash_paid": net,
        "disposition": disposition,
    }
