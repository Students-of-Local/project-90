from __future__ import annotations


def answer(facts):
    claim = facts["claim"]
    rule = facts["rule"]
    evidence = facts["evidence"]
    settlement = facts["settlement"]

    eligible = rule["eligibility"] == "eligible"
    amount_ok = evidence["documented_amount"] >= rule["min_documented_amount"]
    complete = evidence["evidence_status"] == "complete"

    if eligible and amount_ok and complete:
        recommendation = "ACCEPT"
    else:
        recommendation = "REJECT"

    if not eligible:
        deciding = "eligibility"
    elif not amount_ok:
        deciding = "documented_amount"
    elif not complete:
        deciding = "evidence_status"
    else:
        deciding = "eligibility"

    offer = round(settlement["offered_base"] * settlement["offer_percent"] / 100)

    return {
        "recommendation": recommendation,
        "claim_id": claim["claim_id"],
        "controlling_rule": rule["rule_id"],
        "deciding_fact": deciding,
        "settlement_offer": offer,
    }
