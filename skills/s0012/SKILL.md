---
name: s0012
description: Read a food-service month-end packet (budget report, approval limits, expenditure register, payroll register) and output one JSON object showing budget status, a decision for each expenditure, and payroll checks.
---

# Budget, Expenditure and Payroll Review (Project 90, <= 3B Tier)

Reply with ONE JSON object. No ``` fences. No words before or after it.

## Output Format

{"budget_lines":[{"category":"...","remaining":0,"status":"..."}],
 "transactions":[{"ref":"...","decision":"..."}],
 "payroll":[{"employee":"...","status":"...","excess_hours":0}],
 "payroll_total":0,
 "payroll_status":"..."}

- One entry for EVERY row, in the same order as the input. Never skip, merge or sort rows.
- Copy category, ref and employee text character for character (keep capitals, hyphens, spaces).
- Numbers: plain digits only. No $, no commas, no quotes. `12,000.00` becomes `12000`.
  `2,100.50` becomes `2100.5`. Keep every digit: `233,000` becomes `233000`.
- The packet may use pipes, columns, bullet lines or sentences, and column order may differ.
  Spent to date may be called Actual, YTD or Expended. Approval limit may be called authority
  or signing limit. Hours paid may be called Actual or Worked. Scheduled may be called Approved hours.

## Steps

1. Budget lines. For each budget category: `remaining = budget - spent_to_date`
   (negative if spent is more than budget). Write remaining as a number.
   `status` (check in this order):
   - `over_budget`: remaining is below 0.
   - `near_limit`: remaining is 0 or more AND remaining x 10 is less than or equal to budget
     (10 percent or less of the budget is left; exactly 10 percent counts; remaining 0 counts).
   - `on_track`: everything else.
2. Transactions. For each register row, decide two yes/no questions. Each row stands alone: compare
   its amount with the remaining from step 1 (do NOT add other rows together).
   - AUTHORIZED = yes only if the `approved_by` name is in the approval-limit list, spelled EXACTLY
     the same (`Lee Parks` is not `Lee Park`), AND amount is less than or equal to that person's limit.
     The word `NONE`, a blank, or a name not in the list = no. Amount equal to limit = yes.
   - BUDGETED = yes only if the row's category is EXACTLY a category in the budget report AND
     amount is less than or equal to that category's remaining. A category missing from the budget
     report = no. Remaining below the amount = no. Amount equal to remaining = yes.
   `decision`:
   - `ok`: authorized yes, budgeted yes.
   - `unauthorized`: authorized no, budgeted yes.
   - `unbudgeted`: authorized yes, budgeted no.
   - `unauthorized_unbudgeted`: both no.
   The label `unbudgeted` means only: budgeted = no (it also covers a category that exists but has too
   little remaining).
3. Payroll rows. `excess_hours = hours_paid - scheduled_hours` if that is above 0, else 0
   (paid fewer hours than scheduled is 0, not negative).
   `status`: `over_scheduled` if excess_hours is above 0; `within_schedule` if it is 0
   (equal hours, or fewer hours, are `within_schedule`).
4. `payroll_total` = add up the gross pay of ALL employees (gross pay, not rate, not hours).
5. `payroll_status`: `payroll_over` if payroll_total is more than the payroll budget;
   `payroll_within` if it is less than or equal to the payroll budget.
6. Check: row counts equal the input counts; every enum value is spelled exactly as above;
   no stray text.

## Traps (Do Not Do These)

- Do not change names: `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not add several transactions of one category together; test each against its own remaining.
- Do not treat a close name as a match. Do not treat a missing category as budgeted.
- Do not use any status word that is not listed above.
- Do not put units or commas in numbers. Do not add extra keys.
- Do not drop the budget lines or payroll rows that look fine; every row gets an entry.

## Worked Example

Input:
Riverbend Grill - Month-End Packet
BUDGET REPORT (Category | Budget | Spent to date)
Food Cost | 12,000.00 | 9,400.00
Supplies | 2,500.00 | 2,300.00
Equipment Repair | 1,000.00 | 1,150.00
APPROVAL LIMITS
Maria Ortiz | 5,000.00
Sam Lund | 500.00
EXPENDITURES (Ref | Vendor | Category | Amount | Approved by)
INV-101 | Harbor Supply Co | Food Cost | 2,100.00 | Maria Ortiz
INV-102 | Quick Fix LLC | Equipment Repair | 400.00 | Sam Lund
INV-103 | Delta Paper | Supplies | 150.00 | NONE
INV-104 | Linen Works | Laundry | 300.00 | Sam Lund
PAYROLL (payroll budget 1,800.00) (Employee | Hours paid | Scheduled | Gross pay)
Ann Cole | 42.5 | 40 | 765.00
Ben Ruiz | 30 | 32 | 480.00
Cy Day | 38 | 36 | 570.00

Work:
- Food Cost: 12000-9400 = 2600; 26000 > 12000 so on_track.
- Supplies: 2500-2300 = 200; 2000 <= 2500 so near_limit.
- Equipment Repair: 1000-1150 = -150, below 0 so over_budget.
- INV-101: Maria limit 5000 >= 2100 yes; 2100 <= 2600 yes -> ok.
- INV-102: Sam limit 500 >= 400 yes; remaining -150 < 400 no -> unbudgeted.
- INV-103: NONE no; 150 <= 200 yes -> unauthorized.
- INV-104: Sam 500 >= 300 yes; Laundry not in budget report no -> unbudgeted.
- Ann 42.5-40 = 2.5 over_scheduled; Ben 30-32 < 0 so 0 within_schedule; Cy 38-36 = 2 over_scheduled.
- Total 765+480+570 = 1815; 1815 > 1800 -> payroll_over.

Output:
{"budget_lines":[{"category":"Food Cost","remaining":2600,"status":"on_track"},{"category":"Supplies","remaining":200,"status":"near_limit"},{"category":"Equipment Repair","remaining":-150,"status":"over_budget"}],"transactions":[{"ref":"INV-101","decision":"ok"},{"ref":"INV-102","decision":"unbudgeted"},{"ref":"INV-103","decision":"unauthorized"},{"ref":"INV-104","decision":"unbudgeted"}],"payroll":[{"employee":"Ann Cole","status":"over_scheduled","excess_hours":2.5},{"employee":"Ben Ruiz","status":"within_schedule","excess_hours":0},{"employee":"Cy Day","status":"over_scheduled","excess_hours":2}],"payroll_total":1815,"payroll_status":"payroll_over"}
