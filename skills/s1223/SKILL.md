---
name: s1223
description: Turn one new employee's onboarding packet into the normalized payroll entry fields.
---

# New Employee Payroll Entry

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences, no commentary.

{"employee_name": "...", "start_date": "YYYY-MM-DD", "department": "...", "pay_method": "hourly|salary", "pay_rate": 0, "pay_frequency": "weekly|biweekly|semimonthly|monthly", "filing_status": "single|married|head_of_household", "direct_deposit": "yes|no"}

## Steps

Read the whole packet first. Packets come as a sentence paragraph or as a labeled form (Name:, Start:, Department:, ...). Fill the fields one by one.

1. employee_name: the employee's first and last name only, copied character for character with original capitalization and hyphens (for example `Dev Okonkwo-Reyes`). Do not add words like Employee or Name. Do not include the SSN, birth date or address.
2. start_date: the START date (not the birth date), written as YYYY-MM-DD.
3. department: ONLY the department name, copied exactly with original capitalization. Never include the job title.
   - Sentence form: "Joining Customer Care as Inventory Clerk on 2026-09-23" -> department is `Customer Care`. The department is the words between "Joining" and the word "as". The words after "as" are the job title; drop them.
   - Form layout: use the text after "Department:" (it may be several words, e.g. `Harbor Supply Co Accounts`, keep all of them) and ignore the "Title:" line.
4. pay_method: "hourly" if the packet says hourly, per hour, or $/hr. "salary" if it says salary, annual, or per year.
5. pay_rate: the money amount, hourly rate or annual salary, as a plain JSON number (no quotes). Remove the dollar sign and commas, keep every digit: `$48,200` becomes 48200, `233,000` becomes 233000 (comma = three more digits, none dropped). Keep decimals: 43.23 stays 43.23. NEVER use the hours-per-period / standard hours number (like 80 or 86) and never the allowances count.
6. pay_frequency (the pay cycle, not the hours):
   - "weekly" -> weekly
   - "biweekly" or "every two weeks" -> biweekly
   - "semimonthly" or "twice a month" -> semimonthly
   - "monthly" or "once a month" -> monthly
   Only "twice a month" / "semimonthly" is semimonthly; do not turn it into biweekly. Do not choose a frequency from the hours number.
7. filing_status: single, married, or head_of_household. "head of household" or "HOH" -> head_of_household (with underscores). The label may be misspelled, e.g. "Filling status". Ignore the allowances count.
8. direct_deposit: "yes" if the packet says direct deposit: yes or enrolled; "no" if it says direct deposit: no or paper check. Ignore the bank name and account digits.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed above (no job title, SSN, address, bank, allowances, hours, employment type).
- Do not put the job title in department.
- Do not drop digits when removing commas.
- Do not change capitalization of names or departments.
- Dates are never free text; use YYYY-MM-DD.
- pay_rate is a number, not a string.
- Enum values are lowercase exactly as listed.

## Examples

### Example 1 (sentence packet)
Input: Onboarding packet. Employee Derek Ruiz (last 4 of SSN 3161), born 1965-05-18, lives at 540 Ridge Avenue in Brookfield, OH, postal code 44102. Joining Customer Care as Inventory Clerk on 2026-09-23; the role is part time. Compensation 43.23 per hour, monthly pay cycle, 86 standard hours a cycle. Tax form: married with 3 allowance(s). Banking at Cedar Trust, account ending 6943, direct deposit: no.
Output:
{"employee_name": "Derek Ruiz", "start_date": "2026-09-23", "department": "Customer Care", "pay_method": "hourly", "pay_rate": 43.23, "pay_frequency": "monthly", "filing_status": "married", "direct_deposit": "no"}

### Example 2 (form packet)
Input: Name: Dev Okonkwo-Reyes. Start: 2026-05-01. Department: Harbor Supply Co Accounts. Title: Inventory Clerk. Salary: $233,000 annual. Frequency: twice a month. Hours per period: 86. Filing: head of household. Direct deposit: no.
Output:
{"employee_name": "Dev Okonkwo-Reyes", "start_date": "2026-05-01", "department": "Harbor Supply Co Accounts", "pay_method": "salary", "pay_rate": 233000, "pay_frequency": "semimonthly", "filing_status": "head_of_household", "direct_deposit": "no"}

### Example 3 (sentence packet, other values)
Input: Welcome aboard. Maren Holloway (SSN ending 4471, born 1988-04-12) of 218 Alder Street, Brookfield, OH 44102 is joining Fulfillment Operations as Team Lead on 2026-03-14, full time. Pay: $21.50 hourly, paid every two weeks, 80 hours per period. Filling status: HOH, 1 allowance. Harbor Savings Bank account ending 0926, enrolled in direct deposit.
Output:
{"employee_name": "Maren Holloway", "start_date": "2026-03-14", "department": "Fulfillment Operations", "pay_method": "hourly", "pay_rate": 21.5, "pay_frequency": "biweekly", "filing_status": "head_of_household", "direct_deposit": "yes"}
