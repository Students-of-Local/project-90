---
name: s0129
description: Review a taxpayer's income and expense documents and decide which tax forms each needs and which extra forms to file.
---

# Tax Forms Needed (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object, no ``` fences, no other text:

{"taxpayer":"<name>","record_forms":[{"issuer":"<issuer>","form":"<form>"}],"forms_to_file":["<form>"]}

- taxpayer and every issuer: copy character for character (keep capitals, e.g. `Harbor Supply Co`).
- record_forms: one entry per document, in the same order as the packet.
- form is exactly one of: `No extra form`, `Schedule 1`, `Schedule A`, `Schedule B`, `Schedule C`, `Schedule D and Form 8949`, `Schedule E`, `Form 8863`.

## Steps

1. Find the taxpayer name and the standard deduction (remove commas: `14,600` becomes `14600`).
2. List each document: issuer, document type, amount (remove commas: `233,000` becomes `233000`).
3. Match the document type to a row in this table:

| Document words | Form |
|---|---|
| Form W-2 / W-2 wages | No extra form |
| SSA-1099 | No extra form |
| 1099-NEC | Schedule C |
| business expense receipt | Schedule C |
| 1099-B | Schedule D and Form 8949 |
| rental income statement | Schedule E |
| 1098-T | Form 8863 |
| 1098-E | Schedule 1 |
| 1099-G | Schedule 1 |
| 1099-INT or 1099-DIV | Schedule B only if rule B below holds, else No extra form |
| 1098 mortgage interest, property tax bill, charitable donation receipt | Schedule A only if rule A below holds, else No extra form |

4. Rule B: add the amounts of ALL 1099-INT and 1099-DIV documents. If the total is MORE than 1500, every 1099-INT and 1099-DIV document gets `Schedule B`. If the total is 1500 or less, they all get `No extra form`.
5. Rule A: add the amounts of ALL 1098 mortgage interest, property tax bill and charitable donation receipt documents. If the total is MORE than the standard deduction, every one of them gets `Schedule A`. If the total equals it or is less, they all get `No extra form`.
6. forms_to_file: collect the different forms used in record_forms, leaving out `No extra form`. Write each once, in THIS order:
   `Schedule 1`, `Schedule A`, `Schedule B`, `Schedule C`, `Schedule D and Form 8949`, `Schedule E`, `Form 8863`.
   If none, write `[]`.
7. Check: same number of record_forms entries as documents; forms_to_file matches record_forms.

## Traps (Do Not Do These)

- Do not add Form 1040 to any list; it is always filed.
- Do not decide Schedule A or B one document at a time; use the totals.
- Exactly equal to the limit is NOT more than it: `No extra form`.
- Do not reorder documents. Do not invent forms or issuers.

## Example

Input:
Tax packet for Dana Whitfield. Standard deduction: 14,600.
1. Harbor Supply Co, 1099-NEC, $8,200
2. First Lake Bank, 1099-INT, $420
3. Pine Fund, 1099-DIV, $900
4. Cedar Mortgage Co, 1098 mortgage interest, $6,100
5. Ridge County, property tax bill, $2,300
6. Northfield College, Form 1098-T, $3,000

Work: interest+dividends = 420+900 = 1320, not more than 1500, so No extra form. Itemized = 6100+2300 = 8400, not more than 14600, so No extra form.

Output:
{"taxpayer":"Dana Whitfield","record_forms":[{"issuer":"Harbor Supply Co","form":"Schedule C"},{"issuer":"First Lake Bank","form":"No extra form"},{"issuer":"Pine Fund","form":"No extra form"},{"issuer":"Cedar Mortgage Co","form":"No extra form"},{"issuer":"Ridge County","form":"No extra form"},{"issuer":"Northfield College","form":"Form 8863"}],"forms_to_file":["Schedule C","Form 8863"]}
