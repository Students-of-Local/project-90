---
name: s0882
description: Decide and document issuance of a fish or game license or permit from an application record.
---

# Issue Licenses, Permits, or Other Documentation (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object with these keys in this order:
{"applicant_name": ..., "license_type": ..., "decision": ..., "document_number": ..., "fee_balance_dollars": ...}
No markdown fences. No extra prose.

## Steps

1. Copy applicant_name exactly as written, keeping the original capitalization (example: Maren Ostby).
2. Set license_type to fishing, hunting, or combined, using the cues in the record.
3. Set decision to issue or deny. Use the reviewing officer's recorded decision.
4. Copy document_number exactly. If the record has no document number, use an empty string.
5. Compute fee_balance_dollars = fee_required_dollars minus fee_paid_dollars. Write it as a plain number with no comma, keeping every digit.
6. Check: all five keys present, decision is one of issue or deny, fee_balance_dollars is a number.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names. Keep "Maren Ostby" as written.
- Do not drop digits when reading amounts. 1,250 becomes 1250.
- Do not invent a document number. Copy it or use an empty string.
- Do not treat a denied application as issued.

## Examples

### Example 1
Input: Applicant Maren Ostby, fishing license, resident. Fee paid 25.0, fee required 25.0. Document number FL-7741. Officer decision: approved.
Output:
{"applicant_name": "Maren Ostby", "license_type": "fishing", "decision": "issue", "document_number": "FL-7741", "fee_balance_dollars": 0.0}

### Example 2
Input: Applicant Tobias Greer, hunting license, nonresident. Fee paid 120.0, fee required 150.0. No document number. Officer decision: denied.
Output:
{"applicant_name": "Tobias Greer", "license_type": "hunting", "decision": "deny", "document_number": "", "fee_balance_dollars": 30.0}
