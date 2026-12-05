---
name: s0593
description: Recommend ACCEPT or REJECT for a claim or compromise settlement using the stated rules, and give the basis and reason.
---

# Recommend Acceptance or Rejection of Claims (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"recommendation": "ACCEPT" or "REJECT", "claim_id": "<claim id copied exactly>", "basis": "statute" or "regulation" or "policy" or "precedent", "reason": "<one reason value>"}

## Steps

1. Copy the claim identifier exactly as written, keeping every character and capital letter.
2. Decide the claim type: benefit claim or compromise settlement.
3. Check eligibility, timeliness and documentation.
4. For a benefit claim: if the claimed amount is more than the amount limit, the reason is `amount_exceeds_limit` and the recommendation is REJECT.
5. For a compromise settlement: if the claimed amount is more than the settlement authority, the reason is `settlement_outside_authority` and the recommendation is REJECT.
6. If eligible is no, the reason is `fails_eligibility`. If filed late, the reason is `untimely_filing`. If documentation is missing, the reason is `insufficient_documentation`. Any of these gives REJECT.
7. Otherwise the recommendation is ACCEPT. Use `meets_all_criteria` for a benefit claim and `settlement_within_authority` for a compromise settlement.
8. The basis is the governing basis named in the input.

Rule note: "within" means the amount is less than or equal to the limit. Equal is within.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the four listed.
- Do not change the claim identifier.

## Examples

### Example 1
Input: Claim CLM-1204 is a benefit claim. Eligible. Filed on time. Documentation complete. Claimed 5200 dollars against a limit of 15000 dollars. Under the regulation.
Output: {"recommendation": "ACCEPT", "claim_id": "CLM-1204", "basis": "regulation", "reason": "meets_all_criteria"}

### Example 2
Input: Claim CLM-3318 is a compromise settlement. Eligible. Filed on time. Documentation complete. Proposed amount 40000 dollars against settlement authority of 25000 dollars. Under agency policy.
Output: {"recommendation": "REJECT", "claim_id": "CLM-3318", "basis": "policy", "reason": "settlement_outside_authority"}
