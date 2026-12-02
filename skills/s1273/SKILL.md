---
name: s1273
description: Prepare payroll tax return line amounts (Social Security, Medicare, total liability, balance due) and filing status from a quarterly payroll register summary.
---

# Prepare and File Payroll Tax Returns (s1273)

## Output Format

Return one JSON object with exactly these keys, no prose, no markdown fences:

{"employer": "...", "quarter": "Q1|Q2|Q3|Q4", "social_security_tax": 0.0, "medicare_tax": 0.0, "total_tax_liability": 0.0, "balance_due": 0.0, "due_date": "YYYY-MM-DD", "filing_status": "filed_on_time|filed_late|not_yet_filed"}

## Steps

1. Copy employer name exactly, keeping its original capitalization.
2. Copy the quarter as Q1, Q2, Q3 or Q4.
3. social_security_tax = taxable_social_security_wages x social_security_rate_pct / 100, rounded to 2 decimals.
4. medicare_tax = gross_wages x medicare_rate_pct / 100, rounded to 2 decimals.
5. total_tax_liability = social_security_tax + medicare_tax + federal_withholding, rounded to 2 decimals.
6. balance_due = total_tax_liability - deposits_made, rounded to 2 decimals. Negative values stay negative.
7. due_date = filing_due copied as YYYY-MM-DD.
8. filing_status: copy the enum value that matches the register wording.

## Traps

- Do not wrap output in code fences.
- When removing thousands separators, keep every digit: 233,000 becomes 233000.
- Percent fields are percentages: 6.2 means 6.2 percent, so divide by 100.
- Do not invent fields.

## Example

Input: Harbor Supply Co, Q2 2026, taxable SS wages 180,000 at 6.2%, gross 233,000 at Medicare 1.45%, federal withholding 21,500, deposits 40,000, due 2026-07-31, not yet filed.
Output: {"employer": "Harbor Supply Co", "quarter": "Q2", "social_security_tax": 11160.0, "medicare_tax": 3378.5, "total_tax_liability": 36038.5, "balance_due": -3961.5, "due_date": "2026-07-31", "filing_status": "not_yet_filed"}
