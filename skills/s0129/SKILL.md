---
name: s0129
description: Review a client's income statements and expense documents and decide which tax forms are needed for the return, as one JSON object.
---

# Tax Forms Needed From Financial Records (Project 90, <= 3B Tier)

Input: a tax organizer with the client name, filing status and a list of documents (W-2, 1099s, expense receipts).
Output: ONE JSON object, nothing else. No ``` fences, no commentary.

## Output Format

{"taxpayer": "<name>", "record_forms": [{"source": "<source>", "form": "<form>"}], "interest_dividend_total": 0.00, "itemized_total": 0.00, "standard_deduction": 14600, "deduction_method": "standard", "net_self_employment": 0.00, "forms_needed": ["Form 1040"]}

- Copy the name and every source character for character (keep capital letters, e.g. `Harbor Supply Co`).
- `record_forms` has ONE object per document line, in the same order as the input. Never skip or merge lines.
- Numbers: plain, no `$`, no commas. `52,400.00` becomes `52400.00`. `1,420.00` becomes `1420.00`.

## Step 1: Add three totals (amounts per document type)

- interest_dividend_total = all interest income (1099-INT) + all dividends (1099-DIV).
- itemized_total = mortgage interest + property tax + state income tax + charitable donations (all four kinds added).
- net_self_employment = 1099-NEC income + business receipts - business expenses. It can be negative.
  Rental lines, wages and everything else are NOT part of it.

## Step 2: Standard deduction from filing status

- Single = 14600
- Married filing separately = 14600
- Head of household = 21900
- Married filing jointly = 29200

deduction_method = "itemized" ONLY if itemized_total is strictly MORE than standard_deduction.
If equal or less, it is "standard". (Here "itemized" means the total beats the standard deduction, nothing else.)

## Step 3: Form for each document line

| Line says | form |
|---|---|
| W-2 wages, SSA-1099 Social Security, 1099-R pension | Form 1040 |
| 1099-G unemployment, 1098-E student loan interest | Schedule 1 |
| 1099-NEC, business receipts, business expense | Schedule C |
| 1099-INT interest, 1099-DIV dividends | Schedule B if interest_dividend_total is MORE than 1500 (exactly 1500 is NOT more); otherwise Form 1040 |
| 1099-B sale of stock | Form 8949 |
| rent received, rental expense | Schedule E |
| 1098-T tuition | Form 8863 |
| child care expenses, daycare | Form 2441 |
| mortgage interest, property tax, state income tax, charitable donation | Schedule A if deduction_method is "itemized"; otherwise Form 1040 |

## Step 4: forms_needed

Start with "Form 1040" (always). Add each of these when its rule holds. Write them in THIS order only, no repeats:

1. Form 1040 - always
2. Schedule 1 - any line got Schedule 1, Schedule C or Schedule E
3. Schedule A - any line got Schedule A
4. Schedule B - any line got Schedule B
5. Schedule C - any line got Schedule C
6. Schedule D - any line got Form 8949
7. Schedule E - any line got Schedule E
8. Schedule SE - net_self_employment is 400 or more (and there is a Schedule C line)
9. Form 2441 - any line got Form 2441
10. Form 8863 - any line got Form 8863
11. Form 8949 - any line got Form 8949

## Traps (Do Not Do These)

- Do not drop a line because its form is Form 1040; it still gets an object in record_forms.
- Do not put Schedule A in forms_needed when the method is "standard".
- Do not add rental income to net_self_employment.
- Do not use the amount of a stock sale for anything; it only means Form 8949 and Schedule D.
- Do not invent forms that are not in the table.

## Example 1

Input:
Tax organizer - Dana Whitfield. Filing status: Single.
1. Wage and Tax Statement (W-2), Harbor Supply Co: wages $52,400.00
2. 1099-INT, Lakeview Credit Union: interest income $210.55
3. 1099-DIV, Northgate Funds: dividends $1,420.00
4. 1099-NEC, Pine Street Design: nonemployee compensation $3,800.00
5. Business expense, Brightline Software: $650.00
6. Mortgage interest statement, Calder Bank: $6,200.00
7. Property tax, Marlow County: $2,900.00
8. Charitable donation, Riverside Food Bank: $1,100.00
9. 1098-T, Eastfield College: tuition $4,000.00

Work: interest+dividends = 210.55 + 1420.00 = 1630.55 (more than 1500, so Schedule B).
itemized = 6200 + 2900 + 1100 = 10200; Single standard = 14600; 10200 is not more, so "standard".
net SE = 3800 - 650 = 3150 (400 or more, so Schedule SE).

Output:
{"taxpayer": "Dana Whitfield", "record_forms": [{"source": "Harbor Supply Co", "form": "Form 1040"}, {"source": "Lakeview Credit Union", "form": "Schedule B"}, {"source": "Northgate Funds", "form": "Schedule B"}, {"source": "Pine Street Design", "form": "Schedule C"}, {"source": "Brightline Software", "form": "Schedule C"}, {"source": "Calder Bank", "form": "Form 1040"}, {"source": "Marlow County", "form": "Form 1040"}, {"source": "Riverside Food Bank", "form": "Form 1040"}, {"source": "Eastfield College", "form": "Form 8863"}], "interest_dividend_total": 1630.55, "itemized_total": 10200.00, "standard_deduction": 14600, "deduction_method": "standard", "net_self_employment": 3150.00, "forms_needed": ["Form 1040", "Schedule 1", "Schedule B", "Schedule C", "Schedule SE", "Form 8863"]}

## Example 2

Input:
Client: Omar Reyes. Head of household.
- Mortgage interest statement, Calder Bank: 14,300.00
- Property tax, Marlow County: 6,800.00
- State income tax, State Revenue Dept: 3,150.00
- Charitable donation, Riverside Food Bank: 1,200.00
- 1099-B, Summit Brokerage: sale of stock 9,000.00
- Rent received, 12 Elm Unit: 14,400.00
- Rental expense, Elm Roofing Co: 3,000.00
- Child care expenses, Little Oaks Daycare: 5,000.00

Work: no interest or dividends, total 0. itemized = 14300 + 6800 + 3150 + 1200 = 25450; standard 21900; 25450 is more, so "itemized". Net SE = 0.

Output:
{"taxpayer": "Omar Reyes", "record_forms": [{"source": "Calder Bank", "form": "Schedule A"}, {"source": "Marlow County", "form": "Schedule A"}, {"source": "State Revenue Dept", "form": "Schedule A"}, {"source": "Riverside Food Bank", "form": "Schedule A"}, {"source": "Summit Brokerage", "form": "Form 8949"}, {"source": "12 Elm Unit", "form": "Schedule E"}, {"source": "Elm Roofing Co", "form": "Schedule E"}, {"source": "Little Oaks Daycare", "form": "Form 2441"}], "interest_dividend_total": 0.00, "itemized_total": 25450.00, "standard_deduction": 21900, "deduction_method": "itemized", "net_self_employment": 0.00, "forms_needed": ["Form 1040", "Schedule 1", "Schedule A", "Schedule D", "Schedule E", "Form 2441", "Form 8949"]}
