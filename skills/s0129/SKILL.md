---
name: s0129
description: Review a client's income statements and expense receipts (tax year 2024) and list the IRS forms and schedules needed to prepare the return, as one JSON object.
---

# Tax Forms Needed from Financial Records (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words. Keys in this order:

{"interest_and_dividends_total": 0, "business_net_profit": 0, "itemized_deductions_total": 0, "forms_needed": ["Form 1040"]}

All three totals are whole numbers (no commas, no $, no decimals). business_net_profit can be negative.

## Steps (do them in order)

1. Read the header: filing status, children's ages. Read every document line: type, issuer, amount.
   Write amounts with no commas: 233,000 becomes 233000.
2. interest_and_dividends_total = add every 1099-INT (bank interest) line and every 1099-DIV (dividends) line. If none, 0.
3. business_net_profit = add every business income line (1099-NEC, 1099-K, self-employment receipts)
   then subtract every business expense line (business expense, business supplies, business mileage). If none, 0.
4. itemized_deductions_total = M + SALT + C where:
   - M = all mortgage interest lines (Form 1098 mortgage interest statement). Not 1098-T, not 1098-E.
   - SALT = property tax lines + state income tax paid lines, added together; if that sum is more than 10000, use 10000.
   - C = all charitable donation lines.
5. Standard deduction by filing status: Single 14600. Married filing jointly 29200. Head of household 21900.
6. Decide each form with the table below. Always include Form 1040.
7. Write forms_needed in THIS fixed order, each at most once:
   Form 1040, Form 2441, Form 8863, Form 8949, Schedule 1, Schedule 8812, Schedule A, Schedule B, Schedule C, Schedule D, Schedule E, Schedule SE

## Form rules (exact)

| Form | Include it when |
|---|---|
| Form 1040 | always |
| Form 2441 | there is at least one daycare / dependent care line |
| Form 8863 | there is at least one 1098-T / tuition line |
| Form 8949 | there is at least one 1099-B / stock sale proceeds line |
| Schedule D | same as Form 8949: include both or neither |
| Schedule 8812 | at least one dependent child is 16 or younger (age under 17) |
| Schedule A | itemized_deductions_total is MORE than the standard deduction (equal is NOT enough) |
| Schedule B | interest_and_dividends_total is MORE than 1500 (exactly 1500 is NOT enough) |
| Schedule C | at least one business income line OR at least one business expense line |
| Schedule SE | business_net_profit is 400 or more (399 or less, or negative: no) |
| Schedule E | at least one rental income line OR at least one rental expense line |
| Schedule 1 | Schedule C, Schedule SE or Schedule E is included, OR there is a 1099-G unemployment compensation line, OR there is a 1098-E student loan interest line |

These lines need NO extra form (they are reported on Form 1040 itself): Form W-2 wages, 1099-R / IRA / pension
distribution, SSA-1099 Social Security benefits, estimated tax payment (1040-ES).

## Traps (Do Not Do These)

- Do not add W-2, 1099-R, SSA-1099, rental, or stock amounts into the interest and dividends total.
- Do not count 1098-T (tuition) or 1098-E (student loan interest) as mortgage interest.
- Do not count rental expenses in business_net_profit; rental lines only trigger Schedule E.
- Do not forget the 10000 cap on property tax + state income tax together.
- Do not use the label's everyday meaning: "Schedule A" is needed only when itemized total is greater than the standard deduction.
- Do not list a form twice or out of the fixed order. Do not invent forms that are not in the list.
- Do not wrap the answer in ``` fences.

## Example 1

Input:
Client: Dana Whitfield. Filing status: Head of household. Children: ages 9 and 4.
Documents received:
- Form W-2, Brightwater Dental Group: $52,000
- 1099-NEC, Harbor Supply Co: $6,200
- business supplies, Corner Stationery: $900
- 1099-INT, Lakeview Credit Union: $410
- 1099-DIV, Northgate Brokerage: $1,350
- 1098 mortgage interest statement, Summit Home Loans: $9,800
- property tax, Marlow County: $4,300
- state income tax paid, State Revenue Dept: $3,900
- charitable donation, Riverside Food Bank: $1,500
- daycare, Little Oaks Learning: $4,800

Work: interest+dividends 410+1350 = 1760 (more than 1500: Schedule B).
Business 6200-900 = 5300 (Schedule C, Schedule SE, Schedule 1).
Itemized: M 9800; SALT 4300+3900 = 8200 (under cap); C 1500; total 19500. Standard deduction 21900. 19500 is not more: no Schedule A.
Children 9 and 4: Schedule 8812. Daycare: Form 2441.

Output:
{"interest_and_dividends_total": 1760, "business_net_profit": 5300, "itemized_deductions_total": 19500, "forms_needed": ["Form 1040", "Form 2441", "Schedule 1", "Schedule 8812", "Schedule B", "Schedule C", "Schedule SE"]}

## Example 2

Input:
Client: Omar Castellanos. Single. No dependents.
- Form W-2, Pinecrest Logistics: $71,000
- 1099-B, Eastfield Brokerage: $12,400
- 1098-T, Calder Community College: $5,200
- rental income, Unit 2B tenant: $14,400
- rental expense, Reliable Plumbing: $3,100
- 1098 mortgage interest statement, Summit Home Loans: $14,000
- property tax, Marlow County: $8,000
- state income tax paid, State Revenue Dept: $5,000
- charitable donation, Open Library Fund: $2,000

Work: no interest or dividends: 0. No business lines: 0.
SALT 8000+5000 = 13000, over cap, use 10000. Itemized 14000+10000+2000 = 26000. Single standard 14600. 26000 is more: Schedule A.
Stock sale: Form 8949 and Schedule D. Tuition: Form 8863. Rental: Schedule E, so Schedule 1.

Output:
{"interest_and_dividends_total": 0, "business_net_profit": 0, "itemized_deductions_total": 26000, "forms_needed": ["Form 1040", "Form 8863", "Form 8949", "Schedule 1", "Schedule A", "Schedule D", "Schedule E"]}
