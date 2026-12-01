---
name: s0617
description: Compile library circulation, materials, and equipment counts into a fixed JSON record.
---

# Library Records Compilation (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object with exactly these keys, in this order:

{"period": "<period>", "circulation": {"checkouts": <int>, "returns": <int>}, "materials": {"added": <int>, "withdrawn": <int>}, "equipment": {"on_loan": <int>, "available": <int>}}

No markdown fences. No prose before or after the JSON.

## Steps

1. Find the period label in the input. Copy it exactly.
2. Find the number of checkouts and returns. Write them as integers.
3. Find the number of materials added and withdrawn. Write them as integers.
4. Find the number of equipment items on loan and available. Write them as integers.
5. Put the values into the output skeleton above. Do not add keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write numbers as strings.
- Do not invent a value that the input does not state.
- Do not swap returns and checkouts, or added and withdrawn.

## Examples

### Example 1
Input: Period: March week 2. 120 checkouts and 98 returns recorded. 14 items added, 3 withdrawn. 6 equipment units on loan, 10 available.
Output:
{"period": "March week 2", "circulation": {"checkouts": 120, "returns": 98}, "materials": {"added": 14, "withdrawn": 3}, "equipment": {"on_loan": 6, "available": 10}}
