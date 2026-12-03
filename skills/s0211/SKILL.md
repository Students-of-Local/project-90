---
name: s0211
description: Produce a structured report record for submission to the company's data processing department from claims data.
---

# Prepare Claims Report for Data Processing (s0211)

## Output Format

Return a single JSON object with exactly these keys, and nothing else (no markdown fences, no prose):

{"report_id": "<copied report id>", "claim_count": <integer>, "total_paid": <number>, "status": "submitted" or "pending"}

## Steps

1. Read the input. Copy the report id exactly as written, keeping its original capitalization.
2. Count the claim rows. Write claim_count as an integer.
3. Sum every paid amount to get total_paid. Remove thousands separators first, keeping every digit: 233,000 becomes 233000.
4. Set status to "submitted" if the input says submitted or sent to data processing; otherwise set it to "pending" (awaiting or pending).
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not change the capitalization of the report id.
- Do not drop digits when removing commas.

## Examples

### Example 1
Input: Report RPT-4417. Claims: 1,200.50; 340; 99.25. Status: submitted.
Output: {"report_id": "RPT-4417", "claim_count": 3, "total_paid": 1639.75, "status": "submitted"}

### Example 2
Input: Report RPT-0932. Claims: 5000; 750. Status: awaiting review.
Output: {"report_id": "RPT-0932", "claim_count": 2, "total_paid": 5750, "status": "pending"}
