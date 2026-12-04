---
name: s0012
description: Review a restaurant cost-control packet; flag each invoice as ok, unauthorized, unbudgeted or over_budget, track budget lines, and verify payroll rows and total against budget. Output JSON only.
---

# Budget, Payroll and Transaction Review (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No markdown fences, no extra words.

{"transactions":[{"ref":"INV-101","decision":"ok"}],"budget_lines":[{"category":"food","total_spent":0.00,"remaining":0.00,"status":"within_budget"}],"payroll":[{"employee":"Ana Torres","expected_gross":0.00,"status":"correct"}],"payroll_total_paid":0.00,"payroll_status":"within_budget"}

- One entry per invoice, per budget line, per payroll row. Same order as the input.
- `ref` and `employee`: copy character for character (capitals, dashes, prefix).
- Numbers are plain numbers: remove `$` and commas. `9,000.00` becomes `9000.00` (keep every digit). A negative balance keeps its minus sign.

## Category names (use the short value in the output)

- Food Purchases / Food Cost = food
- Beverage Purchases / Bar and Beverage = beverage
- Paper Goods / Disposables = paper_goods
- Cleaning Supplies / Janitorial = cleaning
- Repairs & Maintenance / Repair Service = repairs
- Utilities / Gas and Electric = utilities
- Smallwares and Equipment / New Equipment = equipment
- Marketing / Advertising = marketing

## Steps

1. Find the 4 parts of the packet: budget schedule (budget and spent before), approval authority list (name and limit), invoice register, payroll register (with the overtime rule and the payroll budget).
2. Go through the invoices from first to last. For each one:
   a. Add its amount to the running total of its category. The running total starts at that category's "spent before". If the category has no budget line, skip this.
   b. Pick the decision. The FIRST rule that fits wins:
      1. `unauthorized`: the approver is not named in the authority list (None, blank, unknown name), OR the amount is more than that person's limit. An amount equal to the limit is allowed.
      2. `unbudgeted`: the invoice is authorized but its category has no budget line.
      3. `over_budget`: the running total is more than the budget. (Equal to the budget is NOT over.)
      4. `ok`: none of the above.
   Unauthorized invoices still count in the running total.
3. For each budget line, in schedule order:
   - total_spent = spent before + all invoice amounts of that category.
   - remaining = budget - total_spent (can be negative).
   - status `within_budget` when remaining is 0 or more (exactly on budget is within). `over_budget` when remaining is below 0.
4. For each payroll row:
   - regular hours = hours, but at most the overtime-after hours.
   - overtime hours = hours minus the overtime-after hours (0 if negative).
   - expected_gross = regular hours * rate + overtime hours * rate * multiplier, rounded to 2 decimals.
   - status: `correct` if Paid equals expected_gross, `overpaid` if Paid is higher, `underpaid` if Paid is lower.
5. payroll_total_paid = sum of the Paid column as recorded (not expected_gross). payroll_status is `within_budget` when that total is at most the payroll budget, else `over_budget`.
6. Write the JSON. Check: every invoice, budget line and payroll row appears once.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not use the label text as the category; use the short value (`Janitorial` = `cleaning`).
- Do not list a category with no budget line in budget_lines.
- Do not drop or reorder rows. Do not skip rows that look fine.
- Do not put numbers in quotes.
- Do not mark an invoice over_budget when unauthorized applies first.

## Example

Input:
Harbor Grill - Weekly Cost Control, week of 3 March
BUDGET: Category | Budget | Spent before
Food Purchases | 9,000.00 | 3,200.00
Cleaning Supplies | 600.00 | 150.00
Utilities | 1,200.00 | 900.00
AUTHORITY: Dana Ruiz up to 2,500.00; Lee Chao up to 500.00
INVOICES: Ref | Vendor | Category | Amount | Approved by
INV-101 | Valley Farms | Food Purchases | 1,800.00 | Dana Ruiz
INV-102 | Bright Clean Co | Janitorial | 480.00 | Lee Chao
INV-103 | Metro Gas | Gas and Electric | 350.00 | Lee Chao
INV-104 | Sign Shop | Advertising | 220.00 | Dana Ruiz
INV-105 | Valley Farms | Food Purchases | 3,100.00 | None
PAYROLL: overtime after 40 hrs at 1.5x. Payroll budget 2,000.00
Employee | Hours | Rate | Paid
Ana Torres | 44 | 15.00 | 690.00
Ben Okafor | 38 | 14.50 | 560.00

Work:
- INV-101 food running 3200+1800=5000 <= 9000, Dana limit ok: ok.
- INV-102 cleaning running 150+480=630 > 600, Lee 480 <= 500: over_budget.
- INV-103 utilities running 900+350=1250 > 1200: over_budget.
- INV-104 marketing has no budget line, Dana ok: unbudgeted.
- INV-105 approver None: unauthorized (still counts: food total 3200+1800+3100=8100).
- Ana: 40*15=600 + 4*15*1.5=90 = 690.00, paid 690.00: correct. Ben: 38*14.5=551.00, paid 560.00: overpaid. Total paid 1250.00 <= 2000.00.

Output:
{"transactions":[{"ref":"INV-101","decision":"ok"},{"ref":"INV-102","decision":"over_budget"},{"ref":"INV-103","decision":"over_budget"},{"ref":"INV-104","decision":"unbudgeted"},{"ref":"INV-105","decision":"unauthorized"}],"budget_lines":[{"category":"food","total_spent":8100.00,"remaining":900.00,"status":"within_budget"},{"category":"cleaning","total_spent":630.00,"remaining":-30.00,"status":"over_budget"},{"category":"utilities","total_spent":1250.00,"remaining":-50.00,"status":"over_budget"}],"payroll":[{"employee":"Ana Torres","expected_gross":690.00,"status":"correct"},{"employee":"Ben Okafor","expected_gross":551.00,"status":"overpaid"}],"payroll_total_paid":1250.00,"payroll_status":"within_budget"}
