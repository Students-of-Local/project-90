---
name: s0211
description: Produce a structured report record for submission to the company's data processing department from claims data.
---

# Prepare Claims Report for Data Processing (s0211)

## Output Format

Return a single JSON object with exactly these keys, and nothing else (no markdown fences, no prose):

{"report_id": "<copied report id>", "claim_count": <integer>, "paid_amounts": [<numbers>], "status": "submitted" or "pending"}

The script computes the total and final output; you only extract the facts.

## Steps

1. Copy the report id exactly as written, keeping its original capitalization (for example, RPT-5059 stays RPT-5059). Copy it character for character, even when it starts the input.
2. Count the claim rows and write claim_count as an integer.
3. List each paid amount as a plain number in paid_amounts. Remove thousands separators while keeping every digit: 233,000 becomes 233000, and 6,174.51 becomes 6174.51. Count the digit groups: each comma stands for three more digits. Include every row, including the last one.
4. Set status to "submitted" if the input says submitted or sent to data processing; otherwise set it to "pending" (awaiting, review, or pending). Use the field's exact meaning: "pending" covers the awaiting and review wording.
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not change the capitalization of the report id (write RPT-0932, not rpt-0932).
- Do not drop digits when removing commas.
- Do not skip any row.
- Do not compute the total yourself; the script does it.

## Examples

### Example 1
Input: Report RPT-4417. Claims: 1,200.50; 340; 99.25. Status: submitted.
Output: {"report_id": "RPT-4417", "claim_count": 3, "paid_amounts": [1200.50, 340, 99.25], "status": "submitted"}

### Example 2
Input: Report RPT-0932. Claims: 5000; 750. Status: awaiting review.
Output: {"report_id": "RPT-0932", "claim_count": 2, "paid_amounts": [5000, 750], "status": "pending"}

### Example 3
Input: Header RPT-5059. Row 1: paid 2,375.40. Row 2: paid 3,690.87. Batch marked sent to data processing.
Output: {"report_id": "RPT-5059", "claim_count": 2, "paid_amounts": [2375.40, 3690.87], "status": "submitted"}
