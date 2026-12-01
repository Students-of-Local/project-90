---
name: s0068
description: Review loss prevention exception reports and cash discrepancies and mark each record as adherent or not adherent to guidelines.
---

# Loss Prevention Exception Review (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object. No markdown fences. No prose before or after.

{"reviewed": [{"record_id": "<string>", "type": "<string>", "adherent": true, "reason": "<string>"}], "summary": {"total": <integer>, "adherent": <integer>, "non_adherent": <integer>}}

## Steps

1. List every record in the input. Each record has an id, a type (exception or cash_discrepancy), and a guideline it is checked against.
2. For each record, decide adherence:
   - adherent = true if the record states the required action was taken within the guideline limit.
   - adherent = false otherwise.
3. Write `reason` as one short sentence quoting the deciding fact (for example the amount and the limit).
4. Set summary.total to the number of records in reviewed.
5. Set summary.adherent to the count of records with adherent true.
6. Set summary.non_adherent to the count of records with adherent false.
7. Check that adherent + non_adherent equals total before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent record ids that are not in the input.
- Do not write adherent as the string "true"; use the JSON boolean.
- Do not write counts as strings; use integers.
- Do not skip a record because it looks minor.

## Examples

### Example 1
Input:
Record R1 (exception): cash drawer short by 4.00; guideline limit 5.00; manager sign-off recorded.
Output:
{"reviewed": [{"record_id": "R1", "type": "cash_discrepancy", "adherent": true, "reason": "Shortfall 4.00 is within the 5.00 limit and sign-off is recorded."}], "summary": {"total": 1, "adherent": 1, "non_adherent": 0}}

### Example 2
Input:
Record R2 (exception): refund issued without receipt; guideline requires receipt.
Output:
{"reviewed": [{"record_id": "R2", "type": "exception", "adherent": false, "reason": "Refund issued without the required receipt."}], "summary": {"total": 1, "adherent": 0, "non_adherent": 1}}
