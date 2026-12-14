---
name: us-federal-tax-estimator
description: Copy eight labeled facts from a US taxpayer brief into one JSON card; a Decimal renderer computes 2026 federal income tax, FICA, marginal and effective rates, total tax, and refund or amount owed.
---

# US Federal Tax Estimator (Project 90, <= 3B tier)

You do no arithmetic. Copy eight facts from ONE taxpayer brief into ONE JSON card.
A renderer computes AGI, the deduction, the 2026 bracket tax, FICA, the rates, total tax,
and refund or amount owed.

## Output: exactly eight keys

Output ONLY one raw JSON object. No fence, no markdown, no sentences around it.

{"filing_status":"<copy the Filing status text>","wages":<copy the Wages number>,"other_income":<copy the Other income number>,"pretax_deductions":<copy the Pre-tax deductions number>,"itemized_deductions":<copy the Itemized deductions number>,"federal_withheld":<copy the Federal withholding number>,"tax_year":<copy the Tax year number>,"taxpayer_id":"<copy the Taxpayer ID text>"}

Those angle-bracket words are placeholders, never values. Replace each one with the brief's
own value. Never output angle brackets, placeholder words, dollar signs, or thousands commas.

## Input brief

The brief has one labeled line per fact:

Filing status: ...
Taxpayer ID: ...
Tax year: ...
Wages: ...
Other income: ...
Pre-tax deductions: ...
Itemized deductions: ...
Federal withholding: ...

Read only those eight lines. Ignore the title, source, client, notes, and every other line.

## Copy rules

- filing_status: copy the text after `Filing status:` exactly, keeping its words.
- taxpayer_id: copy the text after `Taxpayer ID:` exactly, inside double quotes.
- tax_year: the whole number after `Tax year:`, copied as a JSON number with no quotes.
- wages, other_income, pretax_deductions, itemized_deductions, federal_withheld: copy each
  number as a JSON number. Remove `$` and commas. Keep the cents.
- Use 0 when an optional money line is missing. In practice all eight lines are present.
- Never add, subtract, estimate, round, or change a value. Never add a key.

## Accepted filing statuses

The copied text may use any spelling below. The renderer normalizes it.

single: single, Single, S
married filing jointly: married filing jointly, Married filing jointly, MFJ, Joint
married filing separately: married filing separately, Married filing separately, MFS
head of household: head of household, Head of household, HOH

Copy the line exactly. The renderer rejects any status not on this list.

## Number rules

- Write the number as digits with a period and two decimals: no dollar sign, no thousands
  comma, no quotes. Copy the digits; do not add or remove separators.
- Write 0.00 for a zero amount or a missing optional line.
- Amounts are never negative. Copy the digits you see; do not recompute them.

## Check before you output

- Eight keys, spelled exactly as in the skeleton.
- Every value comes from its own labeled line, never from another line.
- One JSON object only. Nothing before it and nothing after it.

## If the renderer rejects your card

Read its FIX lines. Change ONLY the named key, then output the whole card again.
- "not a supported status": copy the Filing status line exactly.
- "must be a non-negative dollar amount": copy that number again without $ or commas.
- "extra key": delete that key. "missing key": add the key with its line's value.

## What the renderer computes

Do not output these keys. The renderer adds agi, standard_deduction, deduction_used,
deduction_method, taxable_income, income_tax, social_security_tax, medicare_tax,
additional_medicare_tax, fica_tax, marginal_rate_pct, effective_rate_pct, total_tax,
and refund_or_owed.
