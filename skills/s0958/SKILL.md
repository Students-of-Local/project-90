---
name: s0958
description: Summarize a retail store's purchase, sale, and requisition log into counts and totals per record category.
---

# Keep Records of Purchases, Sales, and Requisitions (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

```
{"store": "<store name>", "purchases": {"count": <int>, "total": <number>}, "sales": {"count": <int>, "total": <number>}, "requisitions": {"count": <int>, "total": <number>}}
```

## Steps

1. Copy the store name character for character with its original capitalization (for example `Harbor Supply Co`).
2. Read every log line. Each line names one category: purchase, sale, or requisition. Use the cue words in each line.
3. Count the lines in each category. Count every line, including repeated items.
4. Sum the monetary amounts of the lines in each category. Remove dollar signs and thousands separators, keeping every digit (`1,200.50` becomes `1200.50`; `233,000` becomes `233000`).
5. Report totals with the same precision as the amounts written.
6. Check every field before answering: all three categories present, counts are whole numbers, totals are numbers.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not lowercase or retitle the store name.
- Do not drop any digit when removing a comma.
- Do not merge the requisition category into purchases.
- Do not return counts as strings.

## Examples

### Example 1
Input:
Store: Harbor Supply Co
- Purchase PO: Copper fittings, $1,200.50
- Sale: Pipe clamps, $180
- Requisition: Shop gloves, $54.00
Output:
{"store": "Harbor Supply Co", "purchases": {"count": 1, "total": 1200.5}, "sales": {"count": 1, "total": 180}, "requisitions": {"count": 1, "total": 54}}

### Example 2
Input:
Store: Quillon Mart
- Bought: Steel rods, $233,000
- Bought: Bolts, $450
- Sold: Lamps, $99.99
Output:
{"store": "Quillon Mart", "purchases": {"count": 2, "total": 233450}, "sales": {"count": 1, "total": 99.99}, "requisitions": {"count": 0, "total": 0}}
