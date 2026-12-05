"""Answer key for s0593: recommend acceptance or rejection of a claim or compromise settlement."""
from __future__ import annotations


def answer(facts):
    filed = str(facts["date_filed"]).strip()[:10]
    deadline = str(facts["filing_deadline"]).strip()[:10]
    on_time = filed <= deadline
    covered = facts["coverage"] == "covered"
    documented = facts["documentation"] == "complete"
    is_settlement = facts["item_type"] == "compromise_settlement"
    settlement = int(facts["settlement_amount"])
    if is_settlement:
        lo = min(int(facts["precedent_low"]), int(facts["precedent_high"]))
        hi = max(int(facts["precedent_low"]), int(facts["precedent_high"]))
        in_range = lo <= settlement <= hi
        range_flag = "yes" if in_range else "no"
    else:
        in_range = True
        range_flag = "not_applicable"
    if not on_time:
        basis = "untimely"
    elif not covered:
        basis = "not_covered"
    elif not documented:
        basis = "unsupported"
    elif not in_range:
        basis = "outside_precedent_range"
    else:
        basis = "meets_requirements"
    accept = basis == "meets_requirements"
    if not accept:
        amount = 0
    elif is_settlement:
        amount = settlement
    else:
        amount = min(int(facts["amount_claimed"]), int(facts["benefit_cap"]))
    return {
        "claim_number": facts["claim_number"],
        "item_type": facts["item_type"],
        "filed_on_time": "yes" if on_time else "no",
        "coverage": facts["coverage"],
        "documentation": facts["documentation"],
        "settlement_in_precedent_range": range_flag,
        "recommendation": "accept" if accept else "reject",
        "basis": basis,
        "recommended_amount": amount,
    }
