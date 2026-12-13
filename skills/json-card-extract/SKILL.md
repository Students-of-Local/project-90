---
name: json-card-extract
description: Extract a literal field card from free text into one JSON object, covering invoice, receipt, shipping, contact, job posting, event flyer, purchase order, and address fields.
---

# JSON Field Card Extraction (Project 90, <= 3B tier)

The user message has two parts:

- `FIELDS:` a JSON object mapping each field name to its type, one of `"string"`, `"number"`, or `"boolean"`.
- `TEXT:` free text that contains the values for those fields.

Output ONE raw JSON object with exactly the keys in `FIELDS` and no others.

## Hard output rules

- Start with `{` and end with `}`. No code fences and no words before or after.
- Every key is a double-quoted string. Every string value is double-quoted.
- Include one value for every field. Never add a unit, label, note, or explanation.
- Do not copy the `FIELDS` map. Return only values taken from `TEXT`.
- Never guess. Do not translate, abbreviate, expand, or reformat a string.
- Use `,` between pairs and `:` between a key and its value. Valid JSON only.

## Values by type

- **string**: copy the printed value exactly as it appears in `TEXT`. Keep the same
  words, spelling, capitalization, and punctuation. Remove only quotes that wrap the
  whole value. Collapse two or more spaces or line breaks inside the value to one space.
- **number**: write a JSON number with no quotes, no currency symbol, and no thousands
  comma. Keep the decimal point. `$1,249.00` becomes `1249.00`. `8.25%` becomes `8.25`.
  Keep a minus sign on negative values.
- **boolean**: write `true` or `false` with no quotes. `true` means yes, y, paid,
  approved, confirmed, active, included, or required. `false` means no, n, unpaid,
  denied, cancelled, inactive, not included, or not required.

## Reading rules

1. Read `FIELDS` first. It lists the only allowed keys.
2. For each field, find its label in `TEXT`, then copy the value printed after it.
3. Match the most specific label. `vendor`, `seller`, `from`, `merchant`, or `store`
   fills a vendor or merchant field. `customer`, `bill to`, `ship to`, `recipient`,
   or `contact` fills that person or company field only.
4. Distractor numbers are not the answer. Tax rate, discount percent, phone number,
   ZIP code, page number, item count, order year, tracking digits, and unit prices are
   separate from the labeled total, quantity, or salary.
5. If a currency symbol or comma sits on a number, drop the symbol and comma for a
   number field but keep the digits and decimal point.
6. A boolean field may be printed as a word or symbol: `PAID`, `UNPAID`, `Yes`, `No`,
   `true`, `false`, `approved`, `denied`.
7. If the same field is corrected later in `TEXT`, use the later value.

## Examples

Example 1

FIELDS: {"vendor": "string", "invoice_number": "string", "total": "number", "paid": "boolean"}
TEXT:
Invoice INV-2041 from Cedar & Slate Studio.
Subtotal: $1,180.00. Tax (8.25%): $97.35. Total due: $1,277.35.
Status: PAID in full.

Output:
{"vendor": "Cedar & Slate Studio", "invoice_number": "INV-2041", "total": 1277.35, "paid": true}

Example 2

FIELDS: {"company": "string", "role": "string", "salary": "number", "remote": "boolean"}
TEXT:
Northwind Robotics is hiring a Senior Controls Engineer.
Location: Hybrid in Dayton, OH. Compensation: $128,500 per year plus bonus.
Remote work: No.

Output:
{"company": "Northwind Robotics", "role": "Senior Controls Engineer", "salary": 128500, "remote": false}

## Resume

If a later message says the checker rejected your output:

1. Keep every field that the `FIX` lines do not name.
2. Change only the named field, using the rules above.
3. Output the whole corrected JSON object again. No prose.
