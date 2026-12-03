---
name: s0958
description: Keep records of purchases, sales, and requisitions by counting and totaling each record type from a store log.
---

# Keep Records of Purchases, Sales, and Requisitions (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"store": "<store name exactly as written>", "counts": {"purchase": <int>, "sale": <int>, "requisition": <int>}, "totals": {"purchase": <number>, "sale": <number>, "requisition": <number>}}

## Steps

1. Copy the store name character for character, keeping its original capitalization.
2. Read every record line. Classify each as purchase, sale, or requisition using the cue words in the input (purchase/bought/PO, sale/sold/receipt, requisition/req/stock request).
3. Count the records of each type. Every record counts once.
4. Sum the amounts of each type. Remove dollar signs and thousands separators; keep every digit (`233,000` becomes `233000`).
5. Check that counts add up to the number of record lines and that each total is a plain number.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a record because its reference looks odd.
- Do not change the store name's capitalization.
- A category with no records has count 0 and total 0.

## Examples

### Example 1
Input:
Store: Harbor Supply Co
PO-1041 purchase $250.50
RC-77 sale $19.99
RQ-310 requisition $42
Output:
{"store": "Harbor Supply Co", "counts": {"purchase": 1, "sale": 1, "requisition": 1}, "totals": {"purchase": 250.5, "sale": 19.99, "requisition": 42}}

### Example 2
Input:
Store: Maple Hardware
PO-200 purchase $1,200
PO-201 purchase $300
Output:
{"store": "Maple Hardware", "counts": {"purchase": 2, "sale": 0, "requisition": 0}, "totals": {"purchase": 1500, "sale": 0, "requisition": 0}}
