---
name: s0068
description: Summarize loss prevention exception reports and cash discrepancies into a JSON adherence review.
---

# Loss Prevention Exception and Cash Discrepancy Review (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, no fences, no prose:

{"store": "<store>", "period": "<period>", "exception_count": <integer>, "discrepancy_total": <number>, "adherence": "adherent" or "non_adherent"}

## Steps

1. Copy the store name exactly as written into "store".
2. Copy the review period exactly as written into "period".
3. Count every exception entry in "exception_count" (integer, all entries regardless of status).
4. Add the dollar amounts of all exceptions into "discrepancy_total" (number, two decimals at most).
5. Read the guideline threshold. If "discrepancy_total" is less than or equal to the threshold, set "adherence" to "adherent". Otherwise set it to "non_adherent".
6. Check the JSON: five keys, correct types, no extra keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys such as notes, status or recommendations.
- Do not count only open exceptions; count all entries.
- Do not write adherence as a boolean or a phrase like "yes".

## Examples

### Example 1
Input: Store 14 Riverside, period March 2024. Exceptions: 120.50 resolved, 45.00 open. Guideline threshold: 200.00.
Output:
{"store": "Store 14 Riverside", "period": "March 2024", "exception_count": 2, "discrepancy_total": 165.5, "adherence": "adherent"}

### Example 2
Input: Store 3 Eastgate, period Q1 2024. Exceptions: 90.00 open, 150.00 open, 80.00 resolved. Guideline threshold: 250.00.
Output:
{"store": "Store 3 Eastgate", "period": "Q1 2024", "exception_count": 3, "discrepancy_total": 320.0, "adherence": "non_adherent"}
