---
name: s1319
description: Complete a repair bill and shop record from a repair packet: labor, parts, expenses, tax, grand total, and status.
---

# Complete Repair Bills and Shop Records (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text:

{"record_id": "...", "customer": "...", "labor_hours": 0.0, "labor_total": 0.0, "parts_total": 0.0, "expense_total": 0.0, "tax_total": 0.0, "grand_total": 0.0, "status": "billable"}

No markdown fences. No extra keys.

## Steps

1. Copy `record_id` and `customer` exactly as printed, with original capitalization.
2. Labor: convert total labor minutes to hours (minutes / 60). `labor_total` = hours * hourly rate.
3. Parts: for each part, unit price * quantity. `parts_total` is the sum.
4. Expenses: sum every expense amount. `expense_total` is that sum.
5. Tax: taxable base = labor_total + parts_total. `tax_total` = base * tax_rate / 100.
6. `grand_total` = labor_total + parts_total + expense_total + tax_total.
7. `status` is the one value whose cue appears in the packet: billable, warranty, or disputed.
8. Round every money value to 2 decimals. `labor_hours` to 2 decimals.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop any digit when reading amounts with commas: `1,250` is 1250.
- Do not charge tax on expenses.
- `status` must be one of the three enum values; do not invent others.
- Copy names with their original capitalization.

## Examples

### Example 1
Input facts: record RO-40213, customer Harbor Supply Co, billable, labor rate 85.0, 90 minutes, parts Toner drum 42.5 x2, expenses 12.0 and 7.25, tax 8.0%.
Output:
{"record_id": "RO-40213", "customer": "Harbor Supply Co", "labor_hours": 1.5, "labor_total": 127.5, "parts_total": 85.0, "expense_total": 19.25, "tax_total": 17.6, "grand_total": 249.35, "status": "billable"}
