---
name: s0086
description: List guest payments and vendor expenditures from a lodging ledger; render.py totals them.
---

# Lodging Funds and Expenditures Recording

You do NOT add anything up. You only copy the property name and list the dollar amounts. A script computes the totals.

## Output Format

Return only one JSON object with exactly these keys:

{"property": "<property name>", "payments": [<number>, ...], "expenditures": [<number>, ...]}

No markdown fences, no prose, no other keys (do not write totals, do not write net funds).

## Steps

1. Property name: it appears as `Property: <name>` or `Packet for <name>.` Copy it character for character, with its original capitalization (for example `Harbor Supply Co`, `Cedar Lodge`). Do not include the label, the final period, or words like "ledger excerpt".
2. `payments`: every dollar amount marked `collected` (guest folio lines), in the order they appear. One number per line. Do not skip any and do not list any twice.
3. `expenditures`: every dollar amount marked `paid` (vendor invoice lines), in order. One number per line.
4. Write each amount as ONE plain JSON number: no `$`, no quotes, and NO comma. `$713.88` becomes `713.88`. `$1,233.50` becomes `1233.5`. `$233,000.10` becomes `233000.1`. Each comma stands for three more digits, so keep every digit: `233,000` is `233000` (six digits), never `233` and never `233,000`. A comma inside a JSON list would split one amount into two numbers, which is wrong.
5. Ignore everything that is not a dollar amount: folio numbers, invoice numbers (the `1` in `guest folio 1` or `invoice 2`), month names, customer names, dates. Only amounts marked `collected` or `paid` are listed.
6. Count check: the number of entries in `payments` must equal the number of `collected` lines, and `expenditures` the number of `paid` lines. If there is no line of a kind, write `[]`.

## Traps

- The numbers after `folio` and `invoice` are labels, not amounts.
- Do not compute totals or net funds.
- Do not change the capitalization of the property name.
- Do not wrap the output in ``` fences.
- Do not put commas inside a number.

## Example 1

Input:
Packet for Harbor Supply Co.
Doc A (cashier): guest folio 1: $1,120.50 collected; guest folio 2: $80.00 collected.
Doc B (accounts payable, May): food supplies invoice 1: $45.25 paid; repairs invoice 2: $233,000.10 paid.
Customer on file: J. Park.

Output:
{"property": "Harbor Supply Co", "payments": [1120.5, 80], "expenditures": [45.25, 233000.1]}

## Example 2

Input:
Property: Cedar Lodge
guest folio 3: $513.66 collected
linen invoice 7: $64.62 paid

Output:
{"property": "Cedar Lodge", "payments": [513.66], "expenditures": [64.62]}
