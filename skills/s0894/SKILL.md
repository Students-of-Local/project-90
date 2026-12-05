---
name: s0894
description: Validate a known intelligence report against corroborating source records and classify its claims as validated, contradicted, or unverified.
---

# Validate Known Intelligence With Data From Other Sources (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"report_id": "<string>", "overall_status": "<status>", "validated_claims": <int>, "contradicted_claims": <int>, "unverified_claims": <int>}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy report_id exactly as written in the input (keep original capitalization and punctuation).
2. Count the claims in the report. Each claim is classified as:
   - validated: at least one independent source corroborates it.
   - contradicted: another source directly disagrees with it.
   - unverified: no source corroborates or contradicts it.
3. Write validated_claims, contradicted_claims, unverified_claims as integers. They must sum to the total number of claims.
4. Choose overall_status using these exact rules:
   - "validated" when every claim is validated (no contradicted, no unverified).
   - "contradicted" when there are contradicted claims and zero validated claims.
   - "partially_validated" when some claims are validated and at least one is contradicted or unverified, or when there are contradicted claims alongside some validated claims.
   - "unverified" when there are no validated and no contradicted claims.
5. Do not convert counts to percentages. Do not add any field not listed above.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write a count as a string; counts are integers.
- Do not mark a claim validated because it is merely plausible; it needs a corroborating source.
- Do not drop the word "unverified" when a claim lacks both corroboration and contradiction.

## Examples

### Example 1
Input: Report RPT-1032 has 5 claims. 3 are corroborated by other sources, 1 is contradicted, 1 has no corroboration.
Output:
{"report_id": "RPT-1032", "overall_status": "partially_validated", "validated_claims": 3, "contradicted_claims": 1, "unverified_claims": 1}

### Example 2
Input: Report Aster-07 has 2 claims. Both are contradicted by other sources, none corroborated.
Output:
{"report_id": "Aster-07", "overall_status": "contradicted", "validated_claims": 0, "contradicted_claims": 2, "unverified_claims": 0}
