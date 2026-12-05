---
name: s1273
description: Prepare payroll tax return figures from a payroll register and produce the filing record (liability, deposits, balance, due date).
---

# Payroll Tax Return Preparation and Filing (s1273)

You are given a payroll register for one tax period. Prepare the return figures and the filing record. Output one JSON object only, no fences, no prose.

## Output Format

{"employer": ..., "period_end": ..., "filing_due": ..., "total_wages": ..., "taxable_ss_wages": ..., "taxable_medicare_wages": ..., "taxable_fui_wages": ..., "employee_fica_tax": ..., "employer_fica_tax": ..., "fui_tax": ..., "federal_withholding_total": ..., "total_liability": ..., "total_deposits": ..., "balance_due": ..., "overpayment": ..., "filing_status": ...}

## Steps

1. Copy employer exactly as printed, including the suffix (Co, LLC). Keep capitalization.
2. Copy period_end and filing_due as YYYY-MM-DD.
3. Sum gross_wages over all employees for total_wages.
4. Taxable SS and Medicare wages: sum gross_wages of employees with status regular only.
5. Taxable FUI wages: sum fui_wage_base over all employees.
6. Employee FICA = taxable SS wages x ss_rate/100 + taxable Medicare wages x medicare_rate/100.
7. Employer FICA equals employee FICA.
8. FUI tax = taxable FUI wages x fui_rate/100.
9. Federal withholding total = sum federal_withholding.
10. Total liability = employee FICA + employer FICA + FUI tax + federal withholding total.
11. Total deposits = sum of all deposit amounts.
12. If liability > deposits: balance_due = liability - deposits, overpayment = 0, filing_status = balance_due. If deposits > liability: overpayment = deposits - liability, balance_due = 0, filing_status = overpaid. If equal: both 0, filing_status = settled.
13. Round every money value to 2 decimals. Keep every digit of every number; do not drop thousands digits.

## Traps

- Do not include exempt_from_fica wages in the SS or Medicare base.
- Do not use gross_wages for the FUI base; use fui_wage_base.
- Do not output a percent sign; rates are already percents, divide by 100.
- Do not invent deposits or employees.

## Example

Input: employer Harbor Supply Co, period end 2026-03-31, due 2026-04-30, rates ss 6.2, medicare 1.45, fui 0.6; employees Ada Quill regular gross 2000 fui 2000 withholding 200; Tomas Reyes FICA exempt gross 1000 fui 0 withholding 50; deposit 2026-04-15 amount 1200.
Output: {"employer": "Harbor Supply Co", "period_end": "2026-03-31", "filing_due": "2026-04-30", "total_wages": 3000, "taxable_ss_wages": 2000, "taxable_medicare_wages": 2000, "taxable_fui_wages": 2000, "employee_fica_tax": 152, "employer_fica_tax": 152, "fui_tax": 12, "federal_withholding_total": 250, "total_liability": 566, "total_deposits": 1200, "balance_due": 0, "overpayment": 634, "filing_status": "overpaid"}
