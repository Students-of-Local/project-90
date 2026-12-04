---
name: s0129
description: Review a taxpayer's packet of income and expense records and decide which tax forms and schedules the return needs, as one JSON object.
---

# Tax Packet Form Review (Project 90, <= 3B Tier)

You get a packet of tax records. Each record has a payer name, a document type and a dollar amount. The packet also states the standard deduction. You answer with ONE JSON object. No prose, no ``` fences.

## Output Format

{"interest_total": 0, "dividend_total": 0, "itemized_total": 0, "net_self_employment_profit": 0,
 "schedule_1": "no", "schedule_a": "no", "schedule_b": "no", "schedule_c": "no",
 "schedule_d_8949": "no", "schedule_e": "no", "schedule_se": "no", "form_8863": "no",
 "records": [
  {"payer": "<name copied exactly>", "reports_on": "<value>"}
 ]}

- Flags are only "yes" or "no" (lower case).
- Totals are plain numbers: no $ sign, no commas. `233,000` becomes `233000` (keep every digit). Keep cents if the input has cents (`1,250.50` becomes `1250.50`).
- `records` has ONE entry per input record, in the same order as the input. Never skip, merge or reorder.
- `payer` is copied character for character (capitals, Inc, Co, LLC, punctuation), e.g. `Harbor Supply Co`.

## Step 1: Read every record

Records may be table rows, numbered lines or bullets. Ignore dates, account numbers, notes, headers and totals lines. For each record write down: payer, group (table below), amount. The amount is the dollar figure of that record (wages, interest, proceeds, rent, tuition, cost, gift).

| Group | Phrases in the record | Reported on (`reports_on`) |
|---|---|---|
| W | Form W-2 wages; 1099-R pension distribution; SSA-1099 Social Security benefits; estimated tax payment / 1040-ES | form_1040 |
| SE-INC | 1099-NEC; nonemployee compensation; self-employed gross receipts | schedule_c |
| BIZ-EXP | business expense (supplies, advertising, mileage, software ...) | schedule_c |
| INT | 1099-INT; interest income (bank or credit union pays you) | schedule_b if Step 3 schedule_b is yes, else form_1040 |
| DIV | 1099-DIV; ordinary dividends | schedule_b if Step 3 schedule_b is yes, else form_1040 |
| STOCK | 1099-B; stock sale proceeds | schedule_d_8949 |
| RENT | rental income; rent received | schedule_e |
| ONE | 1099-G unemployment compensation; 1098-E student loan interest; IRA contribution | schedule_1 |
| ITEM | Form 1098 mortgage interest; property tax / real estate tax; charitable contribution / donation receipt | schedule_a if Step 3 schedule_a is yes, else none |
| TUIT | 1098-T; tuition statement | form_8863 |
| NONE | personal expense: grocery receipt, utility bill, clothing, rent you pay for your own home | none |

Traps in the table:
- `1098-T` is TUIT and `1098-E` is ONE. Only plain `Form 1098` mortgage interest is ITEM.
- `student loan interest` is ONE, not INT. `mortgage interest` is ITEM, not INT. INT is only interest EARNED.
- `rent received` is RENT. Rent paid for your home is NONE.

## Step 2: Totals (add the amounts, write numbers)

- `interest_total` = sum of all INT amounts (0 if none).
- `dividend_total` = sum of all DIV amounts (0 if none).
- `itemized_total` = sum of all ITEM amounts (mortgage interest + property tax + charitable). 0 if none.
- `net_self_employment_profit` = sum of SE-INC amounts MINUS sum of BIZ-EXP amounts. It can be negative (write `-200`).

Add carefully, one amount at a time.

## Step 3: Flags (exact rules)

- `schedule_b` = "yes" if interest_total is MORE than 1500 OR dividend_total is MORE than 1500. Exactly 1500 is "no" (this differs from the everyday idea of "at least").
- `schedule_a` = "yes" if itemized_total is MORE than the standard deduction stated in the packet. Equal is "no".
- `schedule_c` = "yes" if there is at least one SE-INC or BIZ-EXP record (even a tiny one), else "no".
- `schedule_se` = "yes" if net_self_employment_profit is 400 or MORE (exactly 400 is "yes"), else "no". Negative is "no".
- `schedule_d_8949` = "yes" if there is at least one STOCK record, else "no".
- `schedule_e` = "yes" if there is at least one RENT record, else "no".
- `form_8863` = "yes" if there is at least one TUIT record, else "no".
- `schedule_1` = "yes" if there is at least one record in group ONE, SE-INC, BIZ-EXP or RENT, else "no".

Form 1040 itself is always needed, so it has no flag.

## Step 4: reports_on for every record

Use the last column of the table. INT, DIV and ITEM depend on the flags from Step 3. Allowed values only: form_1040, schedule_1, schedule_a, schedule_b, schedule_c, schedule_d_8949, schedule_e, form_8863, none.

## Step 5: Check before answering

- Same number of `records` entries as input records, same order.
- Every payer copied exactly.
- If any record says schedule_b, the schedule_b flag is "yes" (and the same for the other schedules).
- Output starts with `{` and ends with `}`.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not add keys such as `form_1040` or `taxpayer`.
- Do not use "at least 1500" for schedule_b: it must be MORE than 1500.
- Do not put dollar signs or commas inside numbers.
- Do not drop a personal expense record: output it with `none`.

## Example 1

Input:
TAX PACKET - Marlow household. Standard deduction (Single): $14,600
1. Form W-2, Brightwater Foods Inc, wages: $52,300
2. 1099-INT, Lakeview Credit Union, interest income: $1,620
3. 1099-DIV, Summit Index Funds, ordinary dividends: $300
4. Property tax, Harbor County Treasurer: $4,100
5. Form 1098 mortgage interest, Cedar Ridge Bank: $6,200
6. Charitable contribution, Riverside Food Pantry: $900
7. 1099-NEC, Harbor Supply Co, nonemployee compensation: $3,000
8. Business expense, Paper Trail Office Supply: $850
9. Grocery receipt, Fresh Market: $212

Work: interest 1620; dividends 300; itemized 4100+6200+900=11200, not more than 14600 so schedule_a no; net 3000-850=2150 so schedule_se yes; schedule_b yes (1620 > 1500); schedule_c yes; schedule_1 yes.

Output:
{"interest_total": 1620, "dividend_total": 300, "itemized_total": 11200, "net_self_employment_profit": 2150,
 "schedule_1": "yes", "schedule_a": "no", "schedule_b": "yes", "schedule_c": "yes",
 "schedule_d_8949": "no", "schedule_e": "no", "schedule_se": "yes", "form_8863": "no",
 "records": [
  {"payer": "Brightwater Foods Inc", "reports_on": "form_1040"},
  {"payer": "Lakeview Credit Union", "reports_on": "schedule_b"},
  {"payer": "Summit Index Funds", "reports_on": "schedule_b"},
  {"payer": "Harbor County Treasurer", "reports_on": "none"},
  {"payer": "Cedar Ridge Bank", "reports_on": "none"},
  {"payer": "Riverside Food Pantry", "reports_on": "none"},
  {"payer": "Harbor Supply Co", "reports_on": "schedule_c"},
  {"payer": "Paper Trail Office Supply", "reports_on": "schedule_c"},
  {"payer": "Fresh Market", "reports_on": "none"}
 ]}

## Example 2 (edge cases: exactly 1500, expense only, itemizing)

Input:
Standard deduction: 14,600
W-2 Northgate Dental Group wages $61,000 | 1099-B Pinecrest Brokerage stock sale proceeds $8,400 | Rental income, Elm Street Unit 2, rent received $9,600 | Form 1098 mortgage interest Cedar Ridge Bank $10,900 | Real estate tax Harbor County Treasurer $3,200 | Donation receipt Riverside Food Pantry $1,100 | 1098-T tuition statement Westfield State College $4,000 | 1099-INT Lakeview Credit Union interest income $1,500 | Business expense Paper Trail Office Supply $200

Work: itemized 10900+3200+1100=15200, more than 14600 so schedule_a yes. Interest is exactly 1500 so schedule_b no. No SE income: net 0-200=-200 so schedule_se no, but a business expense exists so schedule_c yes.

Output:
{"interest_total": 1500, "dividend_total": 0, "itemized_total": 15200, "net_self_employment_profit": -200,
 "schedule_1": "yes", "schedule_a": "yes", "schedule_b": "no", "schedule_c": "yes",
 "schedule_d_8949": "yes", "schedule_e": "yes", "schedule_se": "no", "form_8863": "yes",
 "records": [
  {"payer": "Northgate Dental Group", "reports_on": "form_1040"},
  {"payer": "Pinecrest Brokerage", "reports_on": "schedule_d_8949"},
  {"payer": "Elm Street Unit 2", "reports_on": "schedule_e"},
  {"payer": "Cedar Ridge Bank", "reports_on": "schedule_a"},
  {"payer": "Harbor County Treasurer", "reports_on": "schedule_a"},
  {"payer": "Riverside Food Pantry", "reports_on": "schedule_a"},
  {"payer": "Westfield State College", "reports_on": "form_8863"},
  {"payer": "Lakeview Credit Union", "reports_on": "form_1040"},
  {"payer": "Paper Trail Office Supply", "reports_on": "schedule_c"}
 ]}
