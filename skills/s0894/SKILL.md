---
name: s0894
description: Validate a known intelligence report against corroborating source records and classify each claim.
---

# Validate Known Intelligence With Other Sources (Project 90)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"report_id": "<report id>", "overall_status": "validated|partially_validated|not_validated", "claims": [{"claim_id": "<claim id>", "status": "confirmed|contradicted|unverified", "corroborating_sources": <integer>}]}

## Steps

1. Copy the report id exactly as written in the report header, with original capitalization.
2. For each claim, copy its claim id exactly as written.
3. Read the corroborating count and the contradicting count for that claim.
4. Set status by these exact rules:
   - "confirmed": corroborating count is 1 or more AND contradicting count is 0.
   - "contradicted": contradicting count is 1 or more AND corroborating count is 0.
   - "unverified": every other case, including when both counts are 1 or more.
5. Set corroborating_sources to the corroborating count as an integer.
6. Set overall_status:
   - "validated": every claim is confirmed.
   - "not_validated": no claim is confirmed.
   - "partially_validated": otherwise.
7. Keep claims in the same order as the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not call a claim "confirmed" when it has any contradicting source.
- Do not change the case of the report id or claim ids.
- Do not output the contradicting count; output only the fields in the schema.

## Examples

### Example 1
Input: Report RPT-1032. Claim C1: 2 corroborating, 0 contradicting. Claim C2: 0 corroborating, 1 contradicting.
Output:
{"report_id": "RPT-1032", "overall_status": "partially_validated", "claims": [{"claim_id": "C1", "status": "confirmed", "corroborating_sources": 2}, {"claim_id": "C2", "status": "contradicted", "corroborating_sources": 0}]}

### Example 2
Input: Report RPT-88. Claim A1: 1 corroborating, 1 contradicting.
Output:
{"report_id": "RPT-88", "overall_status": "not_validated", "claims": [{"claim_id": "A1", "status": "unverified", "corroborating_sources": 1}]}
