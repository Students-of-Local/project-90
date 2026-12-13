---
name: record-match-reconcile
description: Copy two CSV row lists and four matching options into one JSON card so a deterministic script can match and reconcile the records exactly.
---

# Record Match and Reconcile Card (Project 90, <= 3B Tier)

The input is ONE JSON object with two CSV row lists and four matching options. Your ONLY job is
to copy that object into ONE raw JSON card. A deterministic script parses the rows, runs the
matching passes, groups many-to-one payments, and computes every amount, delta, total, and note.
NEVER match, compare, sum, subtract, or decide anything yourself.

## Output Shape

{"left": ["id,date,amount,ref", "..."], "right": ["id,date,amount,ref", "..."], "key": "date+amount", "tolerance": {"amount": 0.01, "date_days": 1}, "mode": "one_to_one", "normalize": {"case": true, "trim": true}}

- Exactly six top-level keys: left, right, key, tolerance, mode, normalize.
- "left" and "right" are arrays of CSV row strings. Copy every string exactly, in order.
- Copy "key", "tolerance", "mode", and "normalize" exactly as the input prints them.

## Hard Output Rules

- Output only the JSON object. It starts with { and ends with }.
- No markdown fences, no backticks, no explanation, no title line.
- A row string stays ONE string. Do not split a row into fields, and do not join two rows.
- Keep the header row string exactly as printed. The script skips it.
- Keep spaces, currency symbols, commas inside quoted cells, and letter case exactly as printed.
- Never emit a match, an amount, a delta, a total, a count, or a note. The script computes all of them.

## Steps

1. Read the input object. It has left, right, key, tolerance, mode, normalize.
2. Copy the left array into your card left array, string by string, in the same order.
3. Copy the right array into your card right array, string by string, in the same order.
4. Copy key exactly. It is one of date+amount, ref+amount, or amount.
5. Copy tolerance exactly as an object with amount and date_days.
6. Copy mode exactly. It is one_to_one or many_to_one.
7. Copy normalize exactly as an object with case and trim booleans.
8. Count: your left length equals the input left length, and your right length equals the input right length.
9. Return the single JSON object and stop.

## What The Script Does (do not do it yourself)

- Parses each CSV row as id, date, amount, ref, and normalizes the values.
- Pass 1 exact_key: pairs records with the same key (date+amount, ref+amount, or amount).
- Pass 2 amount_date_tolerance: pairs leftovers within the stated amount and day tolerance.
- Pass 3 fuzzy_reference: pairs leftovers whose references share a 4-character alphanumeric prefix or a
  4-digit run, with amounts within tolerance.
- Pass 4 many_to_one: only in many_to_one mode, groups 2 or 3 leftover left records that sum to one right amount
  within tolerance and sit within the day tolerance.
- Every pass is greedy in input order, and no record is ever used twice.
- Reports each match with left_ids, right_ids, amount (sum of left ids), delta (left minus right), and rule.
- Reports unmatched_left and unmatched_right in input order.
- Reports totals left, right, matched, delta in exact cents, and notes naming the rules that fired.

## Examples

Input:
{"left": ["id,date,amount,ref", "B-1001,2026-03-01,1250.00,ACME PAYROLL", "B-1002,2026-03-02,88.50,OFFICE CO"], "right": ["id,date,amount,ref", "GL-71,2026-03-01,$1250.00,ACME PAYROLL", "GL-72,2026-03-03,88.51,OFFICE CO"], "key": "date+amount", "tolerance": {"amount": 0.01, "date_days": 1}, "mode": "one_to_one", "normalize": {"case": true, "trim": true}}

Output:
{"left": ["id,date,amount,ref", "B-1001,2026-03-01,1250.00,ACME PAYROLL", "B-1002,2026-03-02,88.50,OFFICE CO"], "right": ["id,date,amount,ref", "GL-71,2026-03-01,$1250.00,ACME PAYROLL", "GL-72,2026-03-03,88.51,OFFICE CO"], "key": "date+amount", "tolerance": {"amount": 0.01, "date_days": 1}, "mode": "one_to_one", "normalize": {"case": true, "trim": true}}

Input:
{"left": ["id,date,amount,ref", "P-9,2026-04-10,100.00,INV 4001", "P-10,2026-04-10,50.00,INV 4002"], "right": ["id,date,amount,ref", "PAY-3,2026-04-11,150.00,WIRE 4001 4002"], "key": "date+amount", "tolerance": {"amount": 0.01, "date_days": 1}, "mode": "many_to_one", "normalize": {"case": true, "trim": true}}

Output:
{"left": ["id,date,amount,ref", "P-9,2026-04-10,100.00,INV 4001", "P-10,2026-04-10,50.00,INV 4002"], "right": ["id,date,amount,ref", "PAY-3,2026-04-11,150.00,WIRE 4001 4002"], "key": "date+amount", "tolerance": {"amount": 0.01, "date_days": 1}, "mode": "many_to_one", "normalize": {"case": true, "trim": true}}

## Traps

- Do not output the match report. The answer is the card; the script prints the report.
- Do not drop the header row string. Copy it; the script skips it.
- Do not drop, merge, reorder, or invent a row. One input row string, one output row string.
- Do not split a row on commas. Keep the whole CSV line as one string.
- Do not change 1250.00 to 1,250.00 or $1,250.00, and do not lowercase a reference.
- Do not change the mode, tolerance, key, or normalize values. Copy them exactly.
- Do not wrap the JSON in markdown or add a sentence before or after it.

## Resume

If the checker rejects the card, re-read the input object and output the whole card again.
Confirm six keys, both arrays at their input lengths, and all four option values copied exactly.
Fix only the named row or option, keep every other string unchanged, and return the single JSON object.
