---
name: quarterly-estimated-tax-calc
description: Copy seven labeled values from a taxpayer brief into one flat JSON card; a deterministic renderer applies the safe-harbor rules, the $1,000 de minimis test, the four quarterly due dates, and the even installment split.
---

# Quarterly Estimated Tax Card (Project 90, <= 3B tier)

You do not calculate anything. Read ONE taxpayer brief and output ONE raw JSON object with
these EXACT 7 keys: taxpayer_id, tax_year, filing_status, prior_year_agi, prior_year_tax,
current_year_est_tax, current_year_withholding. A deterministic renderer owns every rule,
every percentage, every dollar amount, and every due date. You only copy values.

## Output format

- Output only one raw JSON object: opening brace, the 7 keys, closing brace.
- No markdown fences, no backticks, no comments, no sentences before or after.
- Every money value is a plain JSON number: no dollar sign, no commas, no quotes.
- Keep all 7 keys even when the brief omits withholding; then write 0.

## Copy each field

- taxpayer_id: the reference after the Taxpayer ID line, copied exactly, dashes and letters
  unchanged. Copy TP-26-0147, never a taxpayer name.
- tax_year: the four-digit year after the Tax year line, as a whole number.
- filing_status: copy one token: single, mfj, mfs, or hoh. If the brief spells it out,
  write the token: married filing jointly is mfj, married filing separately is mfs,
  head of household is hoh.
- prior_year_agi: the amount after Prior-year AGI.
- prior_year_tax: the amount after Prior-year tax.
- current_year_est_tax: the amount after Current-year estimated tax.
- current_year_withholding: the amount after Current-year withholding. Write 0 when the
  brief has no withholding line.

Strip the dollar sign and thousands commas from every amount. Keep every digit, every zero,
and both decimal digits verbatim (for example, 20,000.45 -> 20000.45; never drop a zero or
shift a decimal point). A blank line, letterhead, greeting, or footer is not a value. Never
use today's date. Never invent a missing amount.

## Example (placeholder values only)

Brief says:
Taxpayer ID: TP-0000
Tax year: 2026
Filing status: single
Prior-year AGI: 111,111.00
Prior-year tax: 17,777.00
Current-year estimated tax: 22,222.00
Current-year withholding: 3,333.00

Card:
{"taxpayer_id": "TP-0000", "tax_year": 2026, "filing_status": "single", "prior_year_agi": 111111, "prior_year_tax": 17777, "current_year_est_tax": 22222, "current_year_withholding": 3333}

The renderer prints the multiplier, the safe-harbor basis, the required annual payment, the
net amount due, the required flag, and the four installments. Those keys are never yours.

## Traps (Do Not Do These)

- Do not compute 90 percent, 100 percent, 110 percent, or any threshold. Copy only.
- Do not add required_annual_payment, net_estimated_due, estimated_tax_required, or installments.
- Do not compute or type a due date. The renderer builds the four dates and rolls weekends.
- Do not put dollar signs or commas inside a number, and do not quote a number.
- Do not rename, drop, or reorder keys. Do not wrap the card in fences or prose.
- Do not copy the taxpayer name, address, or filing-season heading into taxpayer_id.
- Do not change a taxpayer_id's letters, digits, or dashes.
- Do not treat a missing withholding line as an error; write 0.
- Do not choose a filing status the brief does not state.

## Resume

If a retry is requested, read the FIX lines and change ONLY the field each FIX names; resend
the same single JSON object with all 7 keys.
