---
name: s0012
description: Review a budget appropriation and payroll and transaction register for a food service unit; report authorization and budget-line status per transaction and remaining payroll headroom.
---

# Budget, Payroll and Transaction Review (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no prose, no markdown fences:

{"department": "<department name>", "payroll_remaining": <integer>, "transactions": [{"payee": "<payee>", "authorized": "yes" or "no", "budget_line": "within" or "over"}]}

## Steps

1. Copy the department name exactly, with its original capitalization (e.g. `Harbor Supply Co`).
2. Read the appropriation and payroll total. Remove thousands separators but keep every digit: `233,000` becomes `233000`. Each comma stands for three more digits.
3. payroll_remaining = appropriation minus payroll total. Write it as an integer.
4. For each transaction, in input order, copy the payee name exactly.
5. authorized is "yes" only when the register says the item was approved, authorized or signed off. Otherwise it is "no".
6. budget_line is "within" only when the transaction fits its budget line (within budget, under line). It is "over" when the register says over budget or exceeds the line. A reading exactly equal to the limit is "within".
7. Include every transaction from the input, in input order. Do not drop or reorder any.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not lowercase or retitle the department or payee names.
- Do not drop digits when removing commas.
- Do not add fields not listed in the output format.

## Examples

### Example 1
Input:
Department: Harbor Supply Co. Appropriation: 233,000. Payroll recorded: 141,500.
Transactions: Riverside Produce, 4,200, approved by manager, within budget. Oakgate Linens, 1,850, no approval, over budget.
Output:
{"department": "Harbor Supply Co", "payroll_remaining": 91500, "transactions": [{"payee": "Riverside Produce", "authorized": "yes", "budget_line": "within"}, {"payee": "Oakgate Linens", "authorized": "no", "budget_line": "over"}]}
