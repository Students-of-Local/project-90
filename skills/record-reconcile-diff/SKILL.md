---
name: record-reconcile-diff
description: Copy two keyed tables from a two-source reconciliation text into one JSON card so a script can join, diff, and total them exactly.
---

# Two-Source Record Reconcile Card (Project 90, <= 3B Tier)

The input holds two keyed record blocks, SOURCE_A and SOURCE_B. Your ONLY job is to copy both blocks into ONE raw JSON object. A deterministic script joins the two tables on id and computes every difference, total, and flag. NEVER compare, subtract, sum, or decide anything yourself.

## Output Shape

{"source_a": [{"id": "...", "amount": "...", "status": "..."}], "source_b": [{"id": "...", "amount": "...", "status": "..."}]}

- Exactly two top-level keys: source_a and source_b.
- Every record object has exactly three keys: id, amount, status.
- One record object per printed record line. Order does not matter to the script.

## Hard Output Rules

- Output only the JSON object. It starts with { and ends with }.
- No markdown fences, no backticks, no explanation, no title line.
- Keep amount as a quoted string copied from the printed text, for example "1,250.00" or "$980.50".
- Never emit a total, a difference, a count, or any computed value.

## Steps

1. Find the line beginning with SOURCE_A: and the line beginning with SOURCE_B:.
2. A record line inside a block has exactly two | characters: id | amount | status.
3. Copy the three pieces in that order and trim spaces around each one.
4. Skip every line that is not a record line: blank lines, COLUMNS:, header rows, TOTAL:, NOTES:, and any line with fewer or more than two | characters.
5. id: copy the printed identifier exactly, for example INV-2401 or BIN-07.
6. amount: copy the printed number exactly. Keep $, currency words like USD, thousands commas, minus signs, and parentheses.
7. status: copy the printed status exactly, for example approved or on hold.
8. Do the same for source_b.
9. Count the objects: source_a has one object per SOURCE_A record line and source_b has one object per SOURCE_B record line. Never drop, add, merge, or split a record.

## What The Script Computes

matched_ids, only_in_a, only_in_b, amount_mismatches, status_mismatches, total_a, total_b, net_variance, reconciled. You do not output any of these.

## Examples

Example 1 input:
RECONCILE: Invoice register vs purchase order ledger
SOURCE_A: Invoice register
INV-2401 | $1,250.00 | approved
INV-2402 | 980.50 | pending
SOURCE_B: Purchase order ledger
INV-2401 | $1,250.00 | approved
INV-2403 | 640.00 | approved

Example 1 output:
{"source_a": [{"id": "INV-2401", "amount": "$1,250.00", "status": "approved"}, {"id": "INV-2402", "amount": "980.50", "status": "pending"}], "source_b": [{"id": "INV-2401", "amount": "$1,250.00", "status": "approved"}, {"id": "INV-2403", "amount": "640.00", "status": "approved"}]}

Example 2 input:
RECONCILE: Physical count vs ERP on hand
SOURCE_A: Physical count
BIN-07 | 48 | ok
BIN-08 | 12 | hold
TOTAL: 60
SOURCE_B: ERP on hand
BIN-07 | 48 | ok
BIN-09 | 6 | ok

Example 2 output:
{"source_a": [{"id": "BIN-07", "amount": "48", "status": "ok"}, {"id": "BIN-08", "amount": "12", "status": "hold"}], "source_b": [{"id": "BIN-07", "amount": "48", "status": "ok"}, {"id": "BIN-09", "amount": "6", "status": "ok"}]}

## Traps

- The TOTAL: line is not a record. Skip it.
- A record that appears in only one block still goes in that block. Never add it to the other block.
- Copy amounts as printed. Do not convert USD 1,250.00 to 1250.00 and do not strip a minus sign.
- Keep every status token, including a two-word status like on hold.
- One record in, one record out. Drop nothing and invent nothing.

## Resume

- Re-read the SOURCE_A block, then the SOURCE_B block.
- Confirm every object has exactly id, amount, and status.
- Confirm the object counts match the printed record lines.
- Return the single JSON object and stop.
