---
name: s0038
description: Compute, withhold and account for one employee's payroll deductions, net pay and federal tax deposit from a payroll register, deduction elections and withholding tables; answer as JSON.
---

# Payroll Deductions (Project 90, <= 3B Tier)

## Output Format

Write short work lines first (W1, W2, ...), one per step below. Then write ONE JSON
object as the very last thing. No text after it. No ``` fences.
Keys in exactly this order:

{"employee_name":"","filing_status":"","retirement_type":"","gross_pay":0.00,"retirement_deferral":0.00,"health_premium":0.00,"fica_wages":0.00,"taxable_wages":0.00,"federal_withholding":0.00,"state_withholding":0.00,"social_security_status":"","social_security":0.00,"medicare":0.00,"garnishment":0.00,"union_dues":0.00,"total_deductions":0.00,"net_pay":0.00,"federal_deposit":0.00}

- Money is a plain number with 2 decimals: no $, no commas, no quotes.
- filing_status is `single` or `married`. retirement_type is `traditional` or `roth`.
- social_security_status is `full`, `partial` or `none` (rule in step 8).

## Reading the input

- Remove thousands commas and keep every digit: `12,000.00` -> `12000.00`,
  `168,600.00` -> `168600.00`. Each comma stands for three more digits.
- A percent like `5%` means multiply by 0.05.
- Copy the employee name exactly as printed, same capitals (`Marisol Quenby`). Do not
  copy the company name (`Harbor Supply Co`), the ID or a title.
- filing_status comes from the employee's own line (Single or Married). Ignore the
  table headings when deciding it.
- Traditional / pre-tax 401(k) -> `traditional`. Roth / after-tax 401(k) -> `roth`.
- A deduction that is not listed is 0.00. Overtime not listed is 0.00.

## Steps (do them in order, round each result to cents, half up)

1. gross_pay = regular pay + overtime pay.
2. retirement_deferral = gross_pay x 401(k) percent / 100.
3. health_premium = the premium per pay period.
4. fica_wages = gross_pay - health_premium.
5. taxable_wages: if traditional, fica_wages - retirement_deferral.
   If roth, taxable_wages = fica_wages (a roth deferral does NOT lower it).
6. federal_withholding: open the table of the employee's filing status only. Take the
   LAST row whose Over is less than or equal to taxable_wages.
   federal_withholding = Base + Rate% x (taxable_wages - Over).
7. state_withholding = taxable_wages x state percent / 100 (not gross_pay).
8. Social Security: remaining = wage base - year-to-date SS wages (before this check).
   - remaining <= 0: status `none`, SS wages = 0.
   - remaining >= fica_wages: status `full`, SS wages = fica_wages.
     (`full` also holds when remaining equals fica_wages exactly.)
   - otherwise: status `partial`, SS wages = remaining.
   social_security = SS wages x 0.062.
9. medicare = fica_wages x 0.0145. No wage base limit.
10. garnishment and union_dues: copy the amounts (0.00 if none).
11. total_deductions = retirement_deferral + health_premium + federal_withholding +
    state_withholding + social_security + medicare + garnishment + union_dues
    (8 numbers, add all eight).
12. net_pay = gross_pay - total_deductions.
13. federal_deposit = federal_withholding + 2 x social_security + 2 x medicare
    (the employer matches Social Security and Medicare).

Rounding: 69.075 -> 69.08 and 35.235 -> 35.24 (a trailing 5 rounds up).

## Traps (Do Not Do These)

- Do not use the wrong filing table. Do not read the Over column as the tax.
- The 401(k) never lowers fica_wages. Only the health premium does.
- Do not cap Medicare. Do not use the SS wage base as wages.
- Do not drop garnishment or union dues from total_deductions.
- Do not add keys, units, or text after the JSON.

## Example 1
Input:
Harbor Supply Co - Payroll register, pay period ending 03/15
Employee: Marisol Quenby   Filing status: Single
Earnings: Regular 2,400.00; Overtime 150.00
Elections: Traditional 401(k) 5% of gross; Health premium 120.00; Garnishment 75.00; Union dues 25.00
State income tax: 3% of taxable wages. YTD Social Security wages: 12,000.00. SS wage base: 168,600.00
Single table (Over / Base / Rate): 0 / 0 / 0%; 600 / 0 / 10%; 1,500 / 90 / 12%; 3,000 / 270 / 22%
Married table: 0 / 0 / 0%; 1,000 / 0 / 10%; 2,500 / 150 / 12%; 4,500 / 390 / 22%
Output:
W1 gross 2400+150=2550.00
W2 deferral 2550x0.05=127.50
W4 fica 2550-120=2430.00
W5 taxable 2430-127.50=2302.50
W6 single row Over 1500: 90+0.12x(2302.50-1500)=90+96.30=186.30
W7 state 2302.50x0.03=69.075 -> 69.08
W8 remaining 156600 >= 2430 -> full; SS 2430x0.062=150.66
W9 medicare 2430x0.0145=35.235 -> 35.24
W11 total 127.50+120+186.30+69.08+150.66+35.24+75+25=788.78
W12 net 2550-788.78=1761.22
W13 deposit 186.30+301.32+70.48=558.10
{"employee_name":"Marisol Quenby","filing_status":"single","retirement_type":"traditional","gross_pay":2550.00,"retirement_deferral":127.50,"health_premium":120.00,"fica_wages":2430.00,"taxable_wages":2302.50,"federal_withholding":186.30,"state_withholding":69.08,"social_security_status":"full","social_security":150.66,"medicare":35.24,"garnishment":75.00,"union_dues":25.00,"total_deductions":788.78,"net_pay":1761.22,"federal_deposit":558.10}

## Example 2 (roth, wage base reached, married, no garnishment)
Input:
Harbor Supply Co - Payroll register, pay period ending 03/15
Employee: Tavian Brooks   Filing status: Married filing jointly
Earnings: Regular 3,000.00
Elections: Roth 401(k) 10% of gross; Health premium 100.00
State income tax: 4% of taxable wages. YTD Social Security wages: 167,000.00. SS wage base: 168,600.00
Married table: 0 / 0 / 0%; 1,000 / 0 / 10%; 2,500 / 150 / 12%; 4,500 / 390 / 22%
Output:
W1 gross 3000.00; W2 deferral 300.00; W4 fica 2900.00
W5 roth -> taxable 2900.00
W6 married row Over 2500: 150+0.12x400=198.00
W7 state 2900x0.04=116.00
W8 remaining 168600-167000=1600 < 2900 -> partial; SS 1600x0.062=99.20
W9 medicare 2900x0.0145=42.05
W11 total 300+100+198+116+99.20+42.05+0+0=855.25
W12 net 3000-855.25=2144.75
W13 deposit 198+198.40+84.10=480.50
{"employee_name":"Tavian Brooks","filing_status":"married","retirement_type":"roth","gross_pay":3000.00,"retirement_deferral":300.00,"health_premium":100.00,"fica_wages":2900.00,"taxable_wages":2900.00,"federal_withholding":198.00,"state_withholding":116.00,"social_security_status":"partial","social_security":99.20,"medicare":42.05,"garnishment":0.00,"union_dues":0.00,"total_deductions":855.25,"net_pay":2144.75,"federal_deposit":480.50}
