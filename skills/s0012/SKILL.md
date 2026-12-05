---
name: s0012
description: Review a restaurant cost-control packet; flag each expense as authorized and budgeted or not, total spending per budget category, and check payroll against its budget. Output one JSON object.
---

# Budget, Payroll and Expense Review (Project 90, <= 3B Tier)

The input is a packet with: restaurant name, a list of authorized approvers, a budget table (category and dollars), a payroll budget, a payroll register, and an expense register. Reply with ONE JSON object and nothing else.

## Output Format

No ``` fences, no comments, no extra text. Exactly these six keys:

{"restaurant":"<name>",
 "transactions":[{"ref":"<ref>","decision":"<d>"}],
 "categories":[{"category":"<cat>","spent":0.00,"status":"<s>"}],
 "payroll":[{"employee":"<name>","decision":"<p>"}],
 "payroll_total":0.00,
 "payroll_status":"<s>"}

- transactions: one entry per expense row, SAME ORDER as the register.
- categories: one entry per budget table row, SAME ORDER as the budget table.
- payroll: one entry per payroll row, SAME ORDER as the register.

## Copy exactly

Copy restaurant, ref and employee character for character, keeping capital letters (Cedar Hollow Bistro, INV-2041, Ana Duarte). Never fix spelling.

Numbers: delete thousands commas and keep every digit. 12,000 becomes 12000. 4,250.00 becomes 4250.00. 1,234,500 becomes 1234500 (each comma hides three digits).

## Category names (use the lowercase word)

- Food, Food cost -> food
- Beverage, Bar -> beverage
- Supplies, Paper & cleaning -> supplies
- Utilities, Gas & electric -> utilities
- Repairs, Maintenance -> repairs
- Marketing, Advertising -> marketing

## Steps

1. Write down the authorized approvers list and the budget of each category.
2. Go through the expense rows top to bottom. Keep a running total for each category: add this row's amount to its category total FIRST (every row counts, even flagged ones). Then pick the decision by the FIRST rule that fits:
   - not_authorized: the Approved by text is not exactly one of the approver names (character for character), or it says none or is blank. `L. Brandt` is not `Brandt`.
   - no_budget_line: the category has no row in the budget table (a category missing from the table has no budget, even if it sounds similar).
   - over_budget: the running total of its category, including this row, is MORE than the category budget. Equal to the budget is NOT over.
   - ok: none of the above.
3. categories: for each budget row, spent = sum of ALL expense rows of that category (0 if none), written with 2 decimals. status is over_budget only if spent is MORE than the budget, otherwise within_budget (equal counts as within_budget, even though the word budget may suggest less).
4. payroll: each row is unsigned_timesheet if the timesheet is unsigned, not signed or missing; otherwise ok.
5. payroll_total = sum over ALL payroll rows of hours x rate. Add exact products, then round the total to 2 decimals. payroll_status is over_budget only if payroll_total is MORE than the payroll budget, otherwise within_budget.
6. Re-check: counts of entries match the packet, order matches, every number has commas removed.

## Traps (Do Not Do These)

- Do not skip a flagged row when adding to a running total.
- Do not drop or reorder rows. Do not add keys.
- Do not treat a different spelling of an approver as authorized.
- Do not use dollar signs or commas in numbers.
- Do not put the decision in words other than the four/two allowed ones: ok, not_authorized, no_budget_line, over_budget (expenses); ok, unsigned_timesheet (payroll); within_budget, over_budget (status).

## Example

Input:
Cedar Hollow Bistro - Cost Control Packet
Authorized approvers: M. Okafor, L. Brandt
BUDGET (USD): Food 12,000 | Beverage 3,500 | Supplies 1,800 | Utilities 2,400
Payroll budget: 2,000
PAYROLL: Ana Duarte, 38.5 h, 18.00, signed | Tom Weller, 40 h, 21.50, unsigned | Ivy Chen, 32 h, 17.25, signed
EXPENSES (ref | vendor | category | amount | approved by):
INV-2041 | Harbor Supply Co | Food | 4,250.00 | M. Okafor
INV-2042 | Lakeside Produce | Food | 5,100.50 | L. Brandt
INV-2043 | Northgate Print | Marketing | 600.00 | M. Okafor
INV-2044 | Lakeside Produce | Food | 3,100.00 | M. Okafor
INV-2045 | Delta Beverage | Beverage | 1,900.00 | none
INV-2046 | Pine Paper Co | Supplies | 950.00 | T. Weller

Work: food running totals 4250, 9350.50, then 12450.50 (more than 12000). Marketing has no budget row. Payroll: 693 + 860 + 552 = 2105 (more than 2000).

Output:
{"restaurant":"Cedar Hollow Bistro","transactions":[{"ref":"INV-2041","decision":"ok"},{"ref":"INV-2042","decision":"ok"},{"ref":"INV-2043","decision":"no_budget_line"},{"ref":"INV-2044","decision":"over_budget"},{"ref":"INV-2045","decision":"not_authorized"},{"ref":"INV-2046","decision":"not_authorized"}],"categories":[{"category":"food","spent":12450.50,"status":"over_budget"},{"category":"beverage","spent":1900.00,"status":"within_budget"},{"category":"supplies","spent":950.00,"status":"within_budget"},{"category":"utilities","spent":0.00,"status":"within_budget"}],"payroll":[{"employee":"Ana Duarte","decision":"ok"},{"employee":"Tom Weller","decision":"unsigned_timesheet"},{"employee":"Ivy Chen","decision":"ok"}],"payroll_total":2105.00,"payroll_status":"over_budget"}
