---
name: s0086
description: Total guest payments collected and vendor expenditures from a lodging ledger and record them as JSON.
---

# Lodging Funds and Expenditures Recording (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with exactly these keys:

{"property": "<property name, copied exactly>", "total_collected": <number>, "total_expenditures": <number>, "net_funds": <number>}

No markdown fences, no extra prose.

## Steps

1. Find the property name. Copy it character for character with its original capitalization.
2. List every guest payment amount in the ledger. Each amount is a plain number.
3. Sum the payment amounts to get total_collected.
4. List every expenditure amount. Sum them to get total_expenditures.
5. Compute net_funds = total_collected - total_expenditures.
6. Keep every digit when reading numbers. A comma is a thousands separator: `233,000` is `233000`.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not change the capitalization of the property name.
- Do not drop digits when removing commas.
- Do not add keys that are not in the output format.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Property: Harbor Inn
Guest payments: 120.50, 80.00
Expenditures: 45.25
Output:
{"property": "Harbor Inn", "total_collected": 200.5, "total_expenditures": 45.25, "net_funds": 155.25}

### Example 2
Input:
Property: Cedar Lodge Co
Guest payments: 1,250.00, 3,400.00
Expenditures: 2,000.00, 150.00
Output:
{"property": "Cedar Lodge Co", "total_collected": 4650, "total_expenditures": 2150, "net_funds": 2500}
