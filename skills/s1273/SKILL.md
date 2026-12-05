---
name: s1273
description: Compute quarterly payroll tax return totals from a payroll register.
---

# Payroll Tax Return Totals (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"employer_name": "...", "quarter": "Q1|Q2|Q3|Q4", "total_gross_wages": 0, "taxable_wages": 0, "employee_tax_withheld": 0, "employer_tax_due": 0, "total_tax_due": 0, "deposit_required": "yes|no"}

No markdown fences. No extra prose.

## Steps

1. Copy the employer name exactly, with its original capitalization (Harbor Supply Co stays Harbor Supply Co).
2. Read the quarter label (Q1, Q2, Q3 or Q4).
3. Sum all gross wages. Total gross wages is that sum.
4. For each employee, taxable wages is the lesser of gross wages and the wage base cap. Sum these.
5. Sum the federal income tax withheld across employees. That is employee tax withheld.
6. Employer tax due is taxable wages multiplied by the social security rate as a fraction (12.4 percent is 0.124).
7. Total tax due is employee tax withheld plus employer tax due.
8. deposit_required is "yes" when total tax due is greater than the deposit threshold, otherwise "no". Equal to the threshold is "no".
9. Write numbers without thousands separators. Keep every digit: 233,000 becomes 233000.

## Traps (Do Not Do These)

- Do not wrap output in fences.
- Do not lowercase the employer name.
- Do not apply the rate to gross wages above the cap.
- Do not treat equal to the threshold as a deposit.

## Examples

### Example 1
Input: Harbor Supply Co, Q2. Gross wages 4000, 2500, 7000. Federal withheld 400, 250, 700. Rate 12.4 percent. Cap 168600. Threshold 500.
Output: {"employer_name": "Harbor Supply Co", "quarter": "Q2", "total_gross_wages": 13500, "taxable_wages": 13500, "employee_tax_withheld": 1350, "employer_tax_due": 1674, "total_tax_due": 3024, "deposit_required": "yes"}
