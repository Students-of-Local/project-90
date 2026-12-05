---
name: s0593
description: Recommend ACCEPT or REJECT for a claim or compromise settlement from a claim packet, citing the controlling rule and deciding fact.
---

# Claim Acceptance Recommendation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"recommendation": "ACCEPT or REJECT", "claim_id": "...", "controlling_rule": "...", "deciding_fact": "eligibility or documented_amount or evidence_status", "settlement_offer": number}

## Steps

1. Read the CLAIM block: copy claim_id exactly as printed, with its original capitalization.
2. Read the RULE block: copy the rule citation exactly (e.g. Rule 7.2(b)).
3. Decide eligibility from the rule text. "eligible" is only when the rule says eligible or qualifies. "ineligible" when it says ineligible or excluded.
4. Read the EVIDENCE block: sum the documented receipts. Remove thousands separators but keep every digit: 2,450 becomes 2450, 233,000 becomes 233000.
5. Recommendation rule: ACCEPT only if eligibility is eligible AND documented amount is at least the minimum AND evidence is complete. Otherwise REJECT.
6. deciding_fact: name the first failing test in this order: eligibility, documented_amount, evidence_status. If all pass, use eligibility.
7. settlement_offer: offered_base multiplied by offer_percent divided by 100. Round to the nearest whole dollar.
8. Check every constraint before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change claim_id or rule text capitalization. Copy exactly.
- Do not drop digits when removing commas.
- "eligible" does not mean "within" a limit; use the exact rule above.

## Examples

### Example 1
Input:
CLAIM: claim_id CLM-4471, type Medical Reimbursement, claimed 3100.
RULE: Rule 7.2(b), Medical Reimbursement Eligibility, eligible, minimum documented 1000.
EVIDENCE: documented receipts 2,450; all documents received.
OFFER: 80% of offered base 2,450.
Output:
{"recommendation": "ACCEPT", "claim_id": "CLM-4471", "controlling_rule": "Rule 7.2(b)", "deciding_fact": "eligibility", "settlement_offer": 1960}

### Example 2
Input:
CLAIM: claim_id CLM-0932, type Vehicle Damage, claimed 800.
RULE: Rule 4.1(a), Vehicle Damage Exclusion, ineligible, minimum documented 500.
EVIDENCE: documented receipts 600; file incomplete.
OFFER: 50% of offered base 600.
Output:
{"recommendation": "REJECT", "claim_id": "CLM-0932", "controlling_rule": "Rule 4.1(a)", "deciding_fact": "eligibility", "settlement_offer": 300}
