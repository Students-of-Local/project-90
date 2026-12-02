---
name: s0086
description: Total collected payments by method and expenditures by category, then net balance, from a lodging property period log.
---

# Lodging Payments and Expenditures Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no prose or code fences:

{"property_name": "...", "period": "...", "collected_by_method": [{"method": "...", "total": 0}], "expended_by_category": [{"category": "...", "total": 0}], "total_collected": 0, "total_expended": 0, "net_balance": 0}

## Steps

1. Copy the property name and period exactly as written, keeping original capitalization. Example: `Harbor View Inn`.
2. List every payment line. Map each method to one of: card, cash, check, bank_transfer.
3. Sum amounts per method. Remove thousands separators but keep every digit (`1,200` becomes `1200`).
4. List every expenditure line. Map each category to one of: housekeeping, maintenance, utilities, supplies.
5. Sum amounts per category the same way.
6. total_collected is the sum of all payments. total_expended is the sum of all expenditures.
7. net_balance = total_collected minus total_expended.
8. Include only methods and categories that appear in the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of the property name.
- Do not drop digits when removing commas.
- Do not add categories or methods that are not in the input.

## Examples

### Example 1
Input: Harbor View Inn, March 2026. Payments: card 1,200.50; cash 300. Expenditures: housekeeping 450.25; utilities 610.
Output:
{"property_name": "Harbor View Inn", "period": "March 2026", "collected_by_method": [{"method": "card", "total": 1200.5}, {"method": "cash", "total": 300}], "expended_by_category": [{"category": "housekeeping", "total": 450.25}, {"category": "utilities", "total": 610}], "total_collected": 1500.5, "total_expended": 1060.25, "net_balance": 440.25}
