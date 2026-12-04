---
name: s0038
description: Compute gross pay, withheld payroll deductions, net pay and the employer tax deposit from one payroll register line and its withholding table.
---

# Payroll Deductions (Project 90, <= 3B Tier)

Input: a payroll register line for ONE employee plus a withholding table excerpt.
Labels may differ from mine; find each number by its meaning.

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words. Exactly these keys in this order:

{"employee": "...", "gross_pay": 0.00, "retirement_deduction": 0.00, "health_deduction": 0.00, "fed_taxable_wages": 0.00, "fica_wages": 0.00, "federal_tax": 0.00, "ss_status": "full", "social_security": 0.00, "medicare": 0.00, "post_tax_deductions": 0.00, "total_deductions": 0.00, "net_pay": 0.00, "tax_deposit_due": 0.00}

All money values are plain numbers in dollars (no $, no commas), 2 decimals.
Round half up to the cent at each line (12.905 becomes 12.91).

## Steps (do in order)

1. employee: copy the name character for character, same capital letters.
2. gross_pay = regular_hours x rate + overtime_hours x rate x 1.5.
3. retirement_deduction = gross_pay x 401(k) percent / 100.
4. health_deduction = the health premium (copy it).
5. fed_taxable_wages = gross_pay - retirement_deduction - health_deduction.
6. fica_wages = gross_pay - health_deduction. (401(k) does NOT reduce fica_wages.)
7. federal_tax: allowance = Single or Married allowance from the table, by the employee's filing status.
   excess = fed_taxable_wages - allowance; if below 0, excess = 0.
   federal_tax = low rate x (the smaller of excess and bracket limit) + high rate x (excess - bracket limit, only if positive).
8. Social Security: room = wage base - YTD Social Security wages (if below 0, room = 0).
   - ss_status "full": fica_wages <= room. Tax the whole fica_wages.
   - ss_status "partial": room is above 0 but less than fica_wages. Tax only room.
   - ss_status "capped": room is 0 (YTD already at or above the base). Tax is 0.00.
   social_security = taxed amount x SS rate / 100.
   Keep every digit: 168,600 is 168600.
9. medicare = fica_wages x Medicare rate / 100 (no cap).
10. post_tax_deductions = union dues + garnishment.
11. total_deductions = retirement_deduction + health_deduction + federal_tax + social_security + medicare + post_tax_deductions.
12. net_pay = gross_pay - total_deductions.
13. tax_deposit_due = federal_tax + 2 x (social_security + medicare). (Employer matches FICA.)
14. Re-read: every key present, ss_status is full, partial or capped (lower case).

## Traps (Do Not Do These)

- Do not apply the 401(k) percent to fica_wages.
- Do not use the allowance of the other filing status.
- Do not tax Social Security above the wage base.
- Do not add the employer match to total_deductions or net_pay.
- Do not change the name's capitalization or add Mr/Ms.

## Example

Input (abridged):
Harbor Supply Co, Payroll Register. Employee: Maria Quist, Filing status: Single.
Regular 40 hrs, OT 5 hrs, rate 20.00/hr. 401(k) 5%. Health premium (pre-tax) 60.00.
YTD SS wages 50,000.00. SS wage base 168,600. SS 6.2%, Medicare 1.45%.
Table: allowance Single 150.00, Married 300.00. First 600.00 above allowance taxed 10%, above that 20%.
Union dues 12.50. Garnishment 25.00.

Work:
gross = 800.00 + 150.00 = 950.00; 401(k) = 47.50; fed_taxable = 950 - 47.50 - 60 = 842.50; fica_wages = 890.00.
excess = 842.50 - 150 = 692.50; federal = 60.00 + 92.50 x 0.20 = 78.50.
room = 118600, above 890, so full; SS = 55.18; Medicare = 12.905 -> 12.91.
post-tax = 37.50; total = 47.50+60+78.50+55.18+12.91+37.50 = 291.59; net = 658.41.
deposit = 78.50 + 2 x 68.09 = 214.68.

Output:
{"employee": "Maria Quist", "gross_pay": 950.00, "retirement_deduction": 47.50, "health_deduction": 60.00, "fed_taxable_wages": 842.50, "fica_wages": 890.00, "federal_tax": 78.50, "ss_status": "full", "social_security": 55.18, "medicare": 12.91, "post_tax_deductions": 37.50, "total_deductions": 291.59, "net_pay": 658.41, "tax_deposit_due": 214.68}
