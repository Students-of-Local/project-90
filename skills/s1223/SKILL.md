---
name: s1223
description: Turn a new-hire packet into a normalized payroll setup record.
---

# New Employee Payroll Entry (s1223)

## Output Format

Return one JSON object with exactly these keys: employee_name, employee_id, pay_type, annual_pay, filing_status, allowances, health_plan, retirement_pct, direct_deposit_account, start_date. No fences, no prose.

## Steps

1. Copy employee_id, the bank name and start_date exactly as written.
2. employee_name is the first_name exactly as written, capitalization kept.
3. pay_type: hourly or salaried, by its cue.
4. annual_pay is computed by answer.py; for hourly it is rate x hours_per_week x 52, for salaried it is the salary.
5. filing_status, health_plan use the enum by cue.
6. allowances is an integer; retirement_pct is the percent number.

## Traps

- Do not wrap output in fences.
- Keep digits of any number with commas: 233,000 is 233000.

## Examples

Input fact: first_name Dana, employee_id E-40217, hourly 27.5 x 38, married, 2 allowances, family, 4.0%, Harbor Supply Co, start 2026-03-02.
Output: {"employee_name": "Dana", "employee_id": "E-40217", "pay_type": "hourly", "annual_pay": 54340.0, "filing_status": "married", "allowances": 2, "health_plan": "family", "retirement_pct": 4.0, "direct_deposit_account": "Harbor Supply Co", "start_date": "2026-03-02"}
