from __future__ import annotations


def answer(facts: dict) -> dict:
    patron = facts["patron"]
    ttype = facts["transaction_type"]
    amount = float(facts["requested_usd"])
    if facts["id_verified"] == "no":
        disp, reason = "referred", "failed_id_check"
    elif facts["chargeback_flag"] == "yes":
        disp, reason = "referred", "chargeback_flag"
    elif amount > float(facts["single_limit_usd"]):
        disp, reason = "declined", "over_single_limit"
    elif amount > float(facts["daily_remaining_usd"]):
        disp, reason = "declined", "over_daily_limit"
    else:
        disp, reason = "approved", "within_limit"
    if ttype == "check_cash":
        fee = 0.0
    else:
        fee = round(amount * float(facts["fee_rate_pct"]) / 100.0, 2)
    net = round(amount - fee, 2) if disp == "approved" else 0.0
    return {
        "patron": patron,
        "transaction_type": ttype,
        "disposition": disp,
        "amount_usd": amount,
        "fee_usd": fee,
        "net_cash_usd": net,
        "reason": reason,
    }
