---
name: s1223
description: Turn one new employee's onboarding packet into the normalized payroll entry fields.
---

# New Employee Payroll Entry (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences.

{"employee_name": "...", "start_date": "YYYY-MM-DD", "department": "...", "pay_method": "hourly|salary", "pay_rate": 0, "pay_frequency": "weekly|biweekly|semimonthly|monthly", "filing_status": "single|married|head_of_household", "direct_deposit": "yes|no"}

## Steps

1. Find the employee's full name in the packet. Copy it exactly with original capitalization.
2. Find the start date. Write it as YYYY-MM-DD.
3. Copy the department name exactly.
4. Pay method: "hourly" if the packet says hourly, per hour, or $/hr; "salary" if it says salary, annual, or per year.
5. Pay rate: the hourly rate or annual salary as a plain number. Remove dollar signs and commas. Keep every digit: 233,000 becomes 233000.
6. Pay frequency: map to weekly, biweekly, semimonthly, or monthly. "Every two weeks" means biweekly.
7. Filing status: single, married, or head_of_household. "Head of household" or "HOH" maps to head_of_household.
8. Direct deposit: "yes" only if the packet says enrolled or direct deposit: yes. Otherwise "no".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed above.
- Do not drop digits when removing commas: 233,000 is 233000.
- Do not change capitalization of names or departments.
- Dates are never free text; use YYYY-MM-DD.

## Examples

### Example 1
Input packet excerpt: Name: Maren Holloway. Start date: March 14, 2026. Department: Fulfillment Operations. Pay: $21.50 per hour, paid biweekly. Filing: single. Direct deposit: yes.
Output:
{"employee_name": "Maren Holloway", "start_date": "2026-03-14", "department": "Fulfillment Operations", "pay_method": "hourly", "pay_rate": 21.5, "pay_frequency": "biweekly", "filing_status": "single", "direct_deposit": "yes"}

### Example 2
Input packet excerpt: Name: Dev Okonkwo-Reyes. Start: 2026-05-01. Department: Harbor Supply Co Accounts. Salary: $233,000 annual, paid monthly. Filing: head of household. Direct deposit: no.
Output:
{"employee_name": "Dev Okonkwo-Reyes", "start_date": "2026-05-01", "department": "Harbor Supply Co Accounts", "pay_method": "salary", "pay_rate": 233000, "pay_frequency": "monthly", "filing_status": "head_of_household", "direct_deposit": "no"}
