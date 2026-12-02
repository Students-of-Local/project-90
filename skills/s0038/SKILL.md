---
name: s0038
description: Read a payroll register packet and compute every deduction, net pay and remittance total as one JSON object.
---

# Payroll Deductions (Project 90, <= 3B Tier)

Input: a payroll register with the company name, tax rates, a wage-bracket table and one row per employee.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"company":"<copy>","employees":[{"name":"<copy>","ss_status":"full","gross_pay":0.0,"retirement_401k":0.0,"health_premium":0.0,"fed_taxable_wages":0.0,"fica_wages":0.0,"federal_income_tax":0.0,"social_security_tax":0.0,"medicare_tax":0.0,"state_income_tax":0.0,"union_dues":0.0,"garnishment":0.0,"total_deductions":0.0,"net_pay":0.0}],"totals":{"gross_pay":0.0,"net_pay":0.0,"federal_income_tax":0.0,"social_security_tax":0.0,"medicare_tax":0.0,"state_income_tax":0.0,"retirement_401k":0.0,"health_premium":0.0,"union_dues":0.0,"garnishment":0.0,"employer_social_security":0.0,"employer_medicare":0.0,"federal_deposit_due":0.0}}

One object in "employees" per employee, in the same order as the register.

## Steps

1. Copy company and each employee name character for character (keep capitals, e.g. `Harbor Supply Co`).
2. Write numbers without commas: `38,000.00` becomes `38000.00`, `168,600` becomes `168600`. A percent N% means multiply by N/100.
3. For EACH employee, in this order (round every money result to cents; a half cent rounds UP):
   a. gross_pay = the gross pay.
   b. retirement_401k = gross_pay x 401k percent.
   c. health_premium = the health premium (copy).
   d. fed_taxable_wages = gross_pay - retirement_401k - health_premium.
   e. fica_wages = gross_pay - health_premium (the 401k does NOT reduce this).
   f. federal_income_tax = look up fed_taxable_wages in the wage-bracket table: find the row where At least <= wages < Less than, then read the Single or Married column that matches the employee. Copy that dollar amount.
   g. Social Security room = wage base - YTD SS wages (never below 0). SS taxed wages = the smaller of fica_wages and the room. social_security_tax = SS taxed wages x SS rate.
   h. ss_status (exact rule, not everyday meaning):
      - "full": SS taxed wages equal fica_wages (all of it taxed).
      - "partial": SS taxed wages are more than 0 but less than fica_wages.
      - "none": room is 0, so no Social Security tax at all.
   i. medicare_tax = fica_wages x Medicare rate (no wage base limit).
   j. state_income_tax = fed_taxable_wages x state rate.
   k. union_dues and garnishment = copy (use 0.0 if none listed).
   l. total_deductions = retirement_401k + health_premium + federal_income_tax + social_security_tax + medicare_tax + state_income_tax + union_dues + garnishment.
   m. net_pay = gross_pay - total_deductions.
4. totals: add each field over all employees (gross_pay, net_pay, federal_income_tax, social_security_tax, medicare_tax, state_income_tax, retirement_401k, health_premium, union_dues, garnishment).
   employer_social_security = totals social_security_tax (employer matches).
   employer_medicare = totals medicare_tax.
   federal_deposit_due = federal_income_tax + 2 x (social_security_tax + medicare_tax), using the totals.
5. Check before answering: net_pay + total_deductions = gross_pay for every employee; totals equal the sums.

## Traps (Do Not Do These)

- Do not subtract the 401k when computing fica_wages.
- Do not tax Social Security above the wage base; use the room left.
- Do not look up the table with gross pay; use fed_taxable_wages.
- Do not drop a digit when removing commas.
- Do not skip an employee or reorder them.
- Do not add keys, notes or fences.

## Example

Input:
PAYROLL REGISTER - Harbor Supply Co - Weekly
Rates: Social Security 6.2% up to wage base 168,600.00; Medicare 1.45%; State income tax 3% of federal taxable wages
Federal wage-bracket table (weekly): At least | Less than | Single | Married
0 | 400 | 0 | 0
400 | 600 | 20 | 10
600 | 800 | 42 | 24
800 | 1000 | 66 | 42
1000 | 1200 | 92 | 62
1200 | 1500 | 126 | 90
1500 | 2000 | 180 | 138
2000 | 3000 | 270 | 220
Employees:
Dana Whitfield | Single | Gross 1,450.00 | 401k 5% | Health 62.50 | YTD SS wages 38,000.00 | Union 12.00 | Garnish 0.00
Luis Okafor | Married | Gross 2,400.00 | 401k 10% | Health 120.00 | YTD SS wages 168,000.00 | Union 0.00 | Garnish 150.00

Work for Dana: 401k 72.50; fed taxable 1450-72.50-62.50 = 1315.00; fica 1387.50; table row 1200-1500 Single = 126; SS 1387.50 x 0.062 = 86.025 -> 86.03 (status full); Medicare 20.11875 -> 20.12; state 39.45; deductions 418.60; net 1031.40.
Work for Luis: 401k 240.00; fed taxable 2040.00; fica 2280.00; row 2000-3000 Married = 220; room 168600-168000 = 600, so SS 600 x 0.062 = 37.20 (status partial); Medicare 33.06; state 61.20; deductions 861.46; net 1538.54.

Output:
{"company":"Harbor Supply Co","employees":[{"name":"Dana Whitfield","ss_status":"full","gross_pay":1450.0,"retirement_401k":72.5,"health_premium":62.5,"fed_taxable_wages":1315.0,"fica_wages":1387.5,"federal_income_tax":126.0,"social_security_tax":86.03,"medicare_tax":20.12,"state_income_tax":39.45,"union_dues":12.0,"garnishment":0.0,"total_deductions":418.6,"net_pay":1031.4},{"name":"Luis Okafor","ss_status":"partial","gross_pay":2400.0,"retirement_401k":240.0,"health_premium":120.0,"fed_taxable_wages":2040.0,"fica_wages":2280.0,"federal_income_tax":220.0,"social_security_tax":37.2,"medicare_tax":33.06,"state_income_tax":61.2,"union_dues":0.0,"garnishment":150.0,"total_deductions":861.46,"net_pay":1538.54}],"totals":{"gross_pay":3850.0,"net_pay":2569.94,"federal_income_tax":346.0,"social_security_tax":123.23,"medicare_tax":53.18,"state_income_tax":100.65,"retirement_401k":312.5,"health_premium":182.5,"union_dues":12.0,"garnishment":150.0,"employer_social_security":123.23,"employer_medicare":53.18,"federal_deposit_due":698.82}}
