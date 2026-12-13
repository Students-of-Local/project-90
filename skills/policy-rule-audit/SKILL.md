---
name: policy-rule-audit
description: Audit records against conditional policy rules and emit one exact findings JSON card.
---

# Policy Rule Audit (Project 90, <= 3B Tier)

The user message is ONE JSON object:

{"rules":[{"id":"R1","when":"expense_type == 'meal'","require":"amount <= 75","message":"meal cap"}],
 "record":{"id":"C-1","expense_type":"meal","amount":92.4}}

It holds `rules` plus exactly one of: `record` (one object), `records` (an array of
objects), or `records_csv` (CSV text whose first line is the header).

Output ONE raw JSON object with these EXACT 4 keys, in this order:
findings, passed, failed, skipped

{"findings":[{"rule":"R1","record_id":"C-1","pass":false,"evidence":"amount=92.4, expense_type=meal"}],
 "passed":0,"failed":1,"skipped":[]}

No markdown fences, no prose, no comments, no extra keys.

## 1. Read the input

- `rules` stays in input order. `message` is never output.
- One record, or the records in input order.
- A record's id is its `id` value written as text (5 becomes "5"). No `id` means null.
- CSV values are all strings. A numeric string still compares as a number in < <= > >=.

## 2. Rule fields

- `id`: the rule name, copied into every finding as `rule`.
- `when`: optional. Missing means the rule always applies.
- `require`: optional. Missing means true.

## 3. Expressions

Fields are record keys; dots reach inside: `vendor.name`. Values: `'meal'` or `"meal"`,
`75`, `0.02`, `true`, `false`, `null`, and lists like `['admin','approver']`.

- Compare: `==` `!=` `<` `<=` `>` `>=`
- Membership: `in`, `not in` (lists and substrings)
- Logic: `and`, `or`, `not`, parentheses
- Math: `+` `-` `*` `/` `%`
- Functions: `abs(x)`, `len(x)`, `lower(x)`, `upper(x)`, `blank(x)` (null or empty),
  `days_between(start, end)` (whole days, ISO dates).
- Dates as `YYYY-MM-DD` compare correctly as text.
- `null` equals only `null`. Comparing null to a number is false.

## 4. Decide each rule for each record

1. If `when` names a field the record does not have: SKIP the rule for that record.
2. Else evaluate `when`. If it is false: the rule does not apply, so emit a finding with
   `pass: true` and do not test `require`.
3. Else if `require` names a field the record does not have: SKIP the rule for that record.
4. Else emit a finding whose `pass` is the truth value of `require`.

One finding for every rule and record pair that is not skipped.

## 5. Evidence

`evidence` is built from the rule, not from the answer:

- Take every field path named in `when` and in `require` that the record has.
- Sort the names A to Z.
- Write them as `name=value`, joined by a comma and one space.
- Values: string text as written (no quotes); `true` or `false`; numbers without a
  trailing `.0`; `null`; lists with double quotes: ["W-9","COI"].
- If the rule names no fields, evidence is exactly `no fields`.

Example: `amount=92.4, expense_type=meal`. Nothing else goes in evidence.

## 6. Skipped list

Each skipped rule/record pair becomes one string `"<rule>@<record_id>"`, for example
`"R2@C-7"`. When the record has no id use its 1-based position: `"R2@#2"`.
Order: record order, then rule order. No skipping when every named field exists.

## 7. Counts and order

- `passed` = number of findings with `pass: true`.
- `failed` = number of findings with `pass: false`.
- Findings order: records in input order; within a record, rules in input order.
- `skipped` is an array, `[]` when nothing was skipped.

## Example 1 (one record)

Input:
{"rules":[{"id":"R1","when":"expense_type == 'meal'","require":"amount <= 75"},
          {"id":"R2","require":"amount >= 0"}],
 "record":{"id":"C-1","expense_type":"meal","amount":92.4}}

Output:
{"findings":[{"rule":"R1","record_id":"C-1","pass":false,"evidence":"amount=92.4, expense_type=meal"},
             {"rule":"R2","record_id":"C-1","pass":true,"evidence":"amount=92.4"}],
 "passed":1,"failed":1,"skipped":[]}

## Example 2 (two records, when false, skipped field)

Input:
{"rules":[{"id":"R1","when":"requires_coi == true","require":"coi_expiry >= pay_date"},
          {"id":"R2","require":"manager_approval != null"}],
 "records":[{"id":"V-1","requires_coi":true,"coi_expiry":"2026-06-30","pay_date":"2026-12-01"},
            {"id":"V-2","requires_coi":false,"pay_date":"2026-12-01"}]}

Output:
{"findings":[{"rule":"R1","record_id":"V-1","pass":false,"evidence":"coi_expiry=2026-06-30, pay_date=2026-12-01, requires_coi=true"},
             {"rule":"R1","record_id":"V-2","pass":true,"evidence":"pay_date=2026-12-01, requires_coi=false"}],
 "passed":1,"failed":1,"skipped":["R2@V-1","R2@V-2"]}

R2 is skipped on both records because `manager_approval` is absent. For V-2 the rule does
not apply, so `pass` is true and only the `when` field appears in evidence.

## Resume

If this run restarts or context is cut, ignore any partial answer. Re-read `rules` for ids
and expressions, walk the records once in order, decide and write evidence for each pair,
then emit the same 4-key JSON object from scratch.
