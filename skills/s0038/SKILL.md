---
name: s0038
description: Compute and account for every payroll deduction (401k, health, federal, Social Security, Medicare, state, garnishment), net pay and payroll totals from a payroll register, as one JSON object.
---

# Payroll Deductions Register (Project 90, <= 3B Tier)

Input: a payroll register with rates, a wage base, a federal withholding table and the employees.
Output: ONE JSON object. No ``` fences, no words before or after it.

## Output Format

{"company":"Harbor Supply Co","employees":[{"name":"Dana Ortiz","gross_pay":0.00,"retirement":0.00,"health_premium":0.00,"fit_wages":0.00,"ss_wages":0.00,"federal_tax":0.00,"social_security":0.00,"medicare":0.00,"state_tax":0.00,"garnishment":0.00,"total_deductions":0.00,"net_pay":0.00,"ss_limit":"not_capped"}],"totals":{"total_gross":0.00,"total_deductions":0.00,"total_net_pay":0.00,"employer_fica":0.00,"federal_deposit":0.00,"state_tax_payable":0.00,"retirement_payable":0.00,"garnishments_payable":0.00,"health_premiums_payable":0.00}}

- One entry in "employees" per employee, in the register order.
- Numbers are plain: no $, no commas (`233,000` becomes `233000`, keep every digit).
- Round every computed money amount to cents, half up (x.xx5 goes up).
- Copy company and employee names character for character, same capitalization.

## Steps (for each employee, in this order)

1. gross_pay = copy the gross pay.
2. retirement = gross_pay x 401k percent / 100, rounded.
3. health_premium = copy it (0 if none).
4. fit_wages = gross_pay - retirement - health_premium (never below 0).
5. fica_wages = gross_pay - health_premium. The 401k does NOT reduce fica_wages.
6. ss_wages = the smaller of fica_wages and (wage base - YTD Social Security wages). Never below 0.
7. social_security = ss_wages x Social Security rate / 100, rounded.
8. medicare = fica_wages x Medicare rate / 100, rounded.
9. federal_tax: use only the table rows of the employee's filing status (single or married).
   Pick the row with the LARGEST "over" that is not more than fit_wages.
   federal_tax = base_tax + rate% x (fit_wages - over) / 100, rounded.
10. state_tax = fit_wages x state rate / 100, rounded.
11. garnishment = copy it (0 if none).
12. total_deductions = retirement + health_premium + federal_tax + social_security + medicare + state_tax + garnishment.
13. net_pay = gross_pay - total_deductions.
14. ss_limit = "capped" ONLY when ss_wages is smaller than fica_wages (the wage base cut the tax). Otherwise "not_capped". It does not mean the employee is high paid; just compare ss_wages with fica_wages.

## Totals (add over all employees)

- total_gross = sum of gross_pay
- total_deductions = sum of total_deductions
- total_net_pay = sum of net_pay
- employer_fica = sum of (social_security + medicare). The employer matches the employee share.
- federal_deposit = sum of federal_tax + sum of (social_security + medicare) + employer_fica
- state_tax_payable = sum of state_tax
- retirement_payable = sum of retirement
- garnishments_payable = sum of garnishment
- health_premiums_payable = sum of health_premium

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not subtract the 401k from fica_wages; only the health premium comes off.
- Do not use the other filing status's table rows.
- Do not use the first table row; use the highest "over" that fits.
- Do not apply Social Security above the wage base; use the room left (wage base - YTD).
- Do not forget the garnishment in total_deductions.
- Do not reorder or skip employees.

## Example

Input:
Harbor Supply Co - Payroll Register, biweekly
Rates: Social Security 6.2% to wage base 168,600; Medicare 1.45%; State 4%
Single table: over 0 base 0 0% | over 500 base 0 10% | over 1,500 base 100 12% | over 3,500 base 340 22%
Married table: over 0 base 0 0% | over 1,000 base 0 10% | over 3,000 base 200 12% | over 7,000 base 680 22%
Dana Ortiz | Single | gross 2,000.00 | 401k 5% | health 100.00 | YTD SS wages 10,000.00 | garnish 0.00
Priya Nair | Married | gross 6,000.00 | 401k 10% | health 200.00 | YTD SS wages 166,000.00 | garnish 150.00

Work for Dana Ortiz: retirement 100.00. fit_wages 2000-100-100 = 1800. fica_wages 1900. ss_wages = min(1900, 158600) = 1900. social_security 117.80. medicare 27.55. Single row over 1500: 100 + 12% x 300 = 136.00. state 72.00. total_deductions 553.35. net 1446.65. not_capped.

Work for Priya Nair: retirement 600.00. fit_wages 5200. fica_wages 5800. ss_wages = min(5800, 2600) = 2600, so capped. social_security 161.20. medicare 84.10. Married row over 3000: 200 + 12% x 2200 = 464.00. state 208.00. total_deductions 1867.30. net 4132.70.

Output:
{"company":"Harbor Supply Co","employees":[{"name":"Dana Ortiz","gross_pay":2000.00,"retirement":100.00,"health_premium":100.00,"fit_wages":1800.00,"ss_wages":1900.00,"federal_tax":136.00,"social_security":117.80,"medicare":27.55,"state_tax":72.00,"garnishment":0.00,"total_deductions":553.35,"net_pay":1446.65,"ss_limit":"not_capped"},{"name":"Priya Nair","gross_pay":6000.00,"retirement":600.00,"health_premium":200.00,"fit_wages":5200.00,"ss_wages":2600.00,"federal_tax":464.00,"social_security":161.20,"medicare":84.10,"state_tax":208.00,"garnishment":150.00,"total_deductions":1867.30,"net_pay":4132.70,"ss_limit":"capped"}],"totals":{"total_gross":8000.00,"total_deductions":2420.65,"total_net_pay":5579.35,"employer_fica":390.65,"federal_deposit":1381.30,"state_tax_payable":280.00,"retirement_payable":700.00,"garnishments_payable":150.00,"health_premiums_payable":300.00}}

Final check before answering: each employee's net_pay + total_deductions = gross_pay, and the totals add up the employee lines.
