from __future__ import annotations


def answer(facts):
    claim_id = facts["claim_id"]
    basis = facts["governing_basis"]
    if facts["claim_type"] == "benefit_claim":
        if facts["claimed_amount"] > facts["amount_limit"]:
            return {"recommendation": "REJECT", "claim_id": claim_id, "basis": basis, "reason": "amount_exceeds_limit"}
        ok_reason = "meets_all_criteria"
    else:
        if facts["claimed_amount"] > facts["settlement_authority"]:
            return {"recommendation": "REJECT", "claim_id": claim_id, "basis": basis, "reason": "settlement_outside_authority"}
        ok_reason = "settlement_within_authority"
    if facts["eligible"] == "no":
        reason = "fails_eligibility"
    elif facts["filed_on_time"] == "no":
        reason = "untimely_filing"
    elif facts["documentation_complete"] == "no":
        reason = "insufficient_documentation"
    else:
        return {"recommendation": "ACCEPT", "claim_id": claim_id, "basis": basis, "reason": ok_reason}
    return {"recommendation": "REJECT", "claim_id": claim_id, "basis": basis, "reason": reason}
