---
name: s0129
description: Review a client's income statements and expense documents and list the tax forms needed to prepare the return, as one JSON object.
---

# Tax Forms Needed From Financial Records (Project 90, <= 3B Tier)

You get a client tax packet: a filing status and a list of records (source, document, amount).
You reply with ONE JSON object. No markdown fences. No extra words.

## Output Format

{"records":[{"source":"...","home_form":"..."}],"itemized_total":0,"standard_deduction":0,"deduction_method":"standard","interest_dividend_total":0,"forms_needed":["Form 1040"]}

Exactly these 6 keys. Nothing else.

## Table A: document phrase -> home_form

| Document phrase in the record | home_form |
|---|---|
| Form W-2, W-2 wage statement | Form 1040 |
| Form 1099-R, pension distribution statement | Form 1040 |
| Form 1099-G, unemployment compensation statement | Form 1040 |
| Form 1099-NEC, nonemployee compensation | Schedule C |
| profit and loss statement, business income statement | Schedule C |
| rental income statement, rent roll summary | Schedule E |
| Form 1099-INT, bank interest statement | Schedule B |
| Form 1099-DIV, dividend statement | Schedule B |
| Form 1099-B, brokerage sale statement | Schedule D |
| Form 1098 mortgage interest statement, mortgage interest statement | Schedule A |
| property tax bill, county property tax receipt | Schedule A |
| charitable donation receipt, church contribution letter | Schedule A |
| child care provider receipt, daycare payment record | Form 2441 |
| Form 1098-T, tuition statement | Form 8863 |
| business equipment purchase invoice, equipment purchase invoice | Form 4562 |
| utility bill, grocery receipt, personal credit card statement | none |

"Form 1098-T" (tuition) is NOT "Form 1098 mortgage interest statement" (mortgage).
"Form 1099-INT" is interest income (Schedule B). A mortgage interest statement is Schedule A.

## Table B: standard deduction by filing status

- Single = 14600
- Married filing separately = 14600
- Head of household = 21900
- Married filing jointly = 29200

## Steps

1. Write one entry in "records" for every record, in the same order as the input.
   Copy the source name character for character (keep capitals, dots, hyphens).
   Set home_form from Table A using the document phrase. Use the exact text from Table A.
2. Remove commas from amounts: 52,300 becomes 52300. 21,000 becomes 21000.
3. itemized_total = add the amounts of records whose home_form is Schedule A. If none, 0.
4. standard_deduction = the number from Table B for the filing status.
5. deduction_method: "itemized" only if itemized_total is GREATER than standard_deduction.
   If it is equal or smaller, write "standard". (Here "itemized" is a strict greater-than test.)
6. interest_dividend_total = add the amounts of records whose home_form is Schedule B. If none, 0.
7. forms_needed. Start with "Form 1040" (always). Then add every other home_form that
   appears in your records, except:
   - leave out "none" (never list it);
   - leave out Schedule A when deduction_method is "standard";
   - leave out Schedule B when interest_dividend_total is 1500 or less (1500 exactly is left out).
   List each form once, in this fixed order:
   Form 1040, Schedule A, Schedule B, Schedule C, Schedule D, Schedule E, Form 2441, Form 4562, Form 8863.
8. Check: 6 keys, records count equals input record count, numbers are plain integers (no quotes, no commas).

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not drop, reorder or merge records, even ones with home_form "none" or duplicate sources.
- Do not put amounts in quotes. Do not keep commas in numbers.
- Do not add Schedule A just because a record maps to Schedule A; check step 5 first.
- Do not add Schedule B just because a record maps to Schedule B; check step 7 first.
- Do not list a form twice. Do not list "none" in forms_needed.
- Ignore dollar caps and phase-outs; just add the amounts as written.

## Example 1

Input:
CLIENT TAX PACKET - Marlow Household
Filing status: Single
Records received:
1. Harbor Supply Co | Form W-2 | 52,300
2. First Prairie Bank | Form 1099-INT | 420
3. Tri-County Mortgage | Form 1098 mortgage interest statement | 9,800
4. Lakeview County Treasurer | property tax bill | 3,100
5. Greenway Utilities | utility bill | 212
6. St. Anne Parish | charitable donation receipt | 1,500

Work: Schedule A records 9800 + 3100 + 1500 = 14400. Single standard = 14600. 14400 is not greater
than 14600, so standard. Schedule B records: 420, which is 1500 or less, so no Schedule B.

Output:
{"records":[{"source":"Harbor Supply Co","home_form":"Form 1040"},{"source":"First Prairie Bank","home_form":"Schedule B"},{"source":"Tri-County Mortgage","home_form":"Schedule A"},{"source":"Lakeview County Treasurer","home_form":"Schedule A"},{"source":"Greenway Utilities","home_form":"none"},{"source":"St. Anne Parish","home_form":"Schedule A"}],"itemized_total":14400,"standard_deduction":14600,"deduction_method":"standard","interest_dividend_total":420,"forms_needed":["Form 1040"]}

## Example 2

Input:
CLIENT TAX PACKET - Okafor Family
Filing status: Married filing jointly
1. Northgate Dental Group | profit and loss statement | 88,400
2. Eastside Brokerage | Form 1099-B | 6,200
3. Pinecrest Mortgage | Form 1098 mortgage interest statement | 21,000
4. Marion County Treasurer | property tax bill | 6,800
5. Westside Rotary Club | charitable donation receipt | 2,500
6. Cedar Bank | Form 1099-DIV | 1,100
7. Union Credit Co | Form 1099-INT | 700

Work: Schedule A records 21000 + 6800 + 2500 = 30300. Joint standard = 29200. 30300 is greater, so
itemized. Schedule B records 1100 + 700 = 1800, more than 1500, so Schedule B is needed.

Output:
{"records":[{"source":"Northgate Dental Group","home_form":"Schedule C"},{"source":"Eastside Brokerage","home_form":"Schedule D"},{"source":"Pinecrest Mortgage","home_form":"Schedule A"},{"source":"Marion County Treasurer","home_form":"Schedule A"},{"source":"Westside Rotary Club","home_form":"Schedule A"},{"source":"Cedar Bank","home_form":"Schedule B"},{"source":"Union Credit Co","home_form":"Schedule B"}],"itemized_total":30300,"standard_deduction":29200,"deduction_method":"itemized","interest_dividend_total":1800,"forms_needed":["Form 1040","Schedule A","Schedule B","Schedule C","Schedule D"]}
