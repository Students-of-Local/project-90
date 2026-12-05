---
name: s1273
description: Prepare and file payroll tax returns. Compute federal withholding, FICA, FUTA and state unemployment figures and the filing status from a payroll register and tax parameters.
---

# Payroll Tax Returns (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
employer, quarter, federal_withholding, fica_employee, fica_employer, total_federal_deposit, futa_liability, state_unemployment_liability, state_return_status, federal_return_status, federal_due_date, state_due_date

No markdown fences. No extra keys. Numbers are plain numbers (no $ sign, no commas).

## Steps

1. Copy the employer legal name exactly, with its original capitalization (`Harbor Supply Co`).
2. Copy the quarter label (Q1, Q2, Q3 or Q4) from the register.
3. federal_withholding = federal_income_tax_withheld. Copy the value.
4. fica_employee = fica_wages * (social_security_rate + medicare_rate) / 100, rounded to 2 decimals.
5. fica_employer = fica_employee (the employer matches the employee share).
6. total_federal_deposit = federal_withholding + fica_employee + fica_employer, rounded to 2 decimals.
7. futa_liability = futa_taxable_wages * futa_rate / 100, rounded to 2 decimals.
8. state_unemployment_liability = state_taxable_wages * state_unemployment_rate / 100, rounded to 2 decimals.
9. Federal due date: the last day of the month after the quarter end. Format as YYYY-MM-DD.
10. State due date: the last day of the month after the quarter end. Format as YYYY-MM-DD.
11. Filing status: if the return filed date is `none`, the status is `due soon` when today is within 30 days of the due date, else `late`. If a filed date exists and is on or before the due date, the status is `filed on time`; otherwise `late`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Remove thousands separators but keep every digit: `233,000` becomes `233000`.
- `within 30 days` includes exactly 30 days.
- Rates are percents: 6.2 means 6.2 percent, so divide by 100.
- Do not invent a filed date; copy it from the register or use `none`.

## Examples

### Example 1
Input facts: employer Harbor Supply Co, quarter Q2, withholding 21830, FICA wages 184500, SS 6.2, Medicare 1.45, FUTA taxable 42000 at 0.6, state taxable 61000 at 2.7.
Output:
{"employer": "Harbor Supply Co", "quarter": "Q2", "federal_withholding": 21830, "fica_employee": 13733.25, "fica_employer": 13733.25, "total_federal_deposit": 49296.5, "futa_liability": 252, "state_unemployment_liability": 1647, "state_return_status": "filed on time", "federal_return_status": "late", "federal_due_date": "2026-07-31", "state_due_date": "2026-07-31"}
