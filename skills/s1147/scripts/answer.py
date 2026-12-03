from __future__ import annotations


def answer(facts: dict) -> dict:
    patron = facts["patron"]
    check = facts["check"]
    adv = facts["advance"]
    cashed = check["bank_status"] == "clears" and patron["id_status"] == "verified"
    if check["bank_status"] == "returned":
        check_decision = "refused"
    elif cashed:
        check_decision = "cashed"
    else:
        check_decision = "held"
    approved = adv["card_status"] == "accepted" and adv["requested_amount"] <= adv["daily_limit"]
    advance_decision = "approved" if approved else "denied"
    cash = 0
    if check_decision == "cashed":
        cash += check["face_amount"]
    if approved:
        cash += adv["requested_amount"]
    return {
        "patron_name": patron["name"],
        "check_decision": check_decision,
        "advance_decision": advance_decision,
        "cash_paid": cash,
    }
