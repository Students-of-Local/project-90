---
name: s0467
description: Review an electrical drawing package (cost estimate, circuit schedule, revisions) and output one JSON review with approve or return decision.
---

# Electrical Drawing and Estimate Review (Project 90, <= 3B Tier)

You check a completed drawing package. Do the steps in order. Output ONE JSON object, no ``` fences, no extra words.

## Output Format

{"project": "<name>", "revision_status": "match", "estimate_lines": [{"item": "<text>", "correct_amount": 0.0, "line_status": "correct"}], "corrected_total": 0.0, "total_status": "correct", "circuit_checks": [{"circuit": "<label>", "finding": "conforms"}], "issue_count": 0, "decision": "approve"}

Allowed values:
- revision_status: `match` or `mismatch`
- line_status, total_status: `correct` or `wrong`
- finding: `conforms`, `breaker_exceeds_wire`, `load_over_80_percent`
- decision: `approve` or `return_for_correction`

## Steps

1. Copy `project` exactly as written in the heading (keep capitals, e.g. `Harbor Supply Co Warehouse`). No sheet number.
2. Revision: find the drawing title block revision and the revision the estimate says it was prepared from. Keep only the letter/number (`Rev C` becomes `C`). Same = `match`. Different = `mismatch`.
3. Estimate lines. Keep the SAME order as the input, one entry per line, skip none. For each line:
   - `item` = the description only, copied exactly (no qty, no price, no unit like EA or LF).
   - Remove `$` and commas from numbers. Keep every digit: `1,250.00` becomes `1250.00`, `30,000.00` becomes `30000.00`.
   - `correct_amount` = qty x unit cost. Do the multiplication yourself. NEVER copy the printed amount. Round to 2 decimals (third decimal 5 or more rounds up).
   - Compare to the printed amount on that line. Equal = `correct`. Not equal (even by 1 cent) = `wrong`.
4. `corrected_total` = add ALL the `correct_amount` values (not the printed amounts). Use 2 decimals.
   Compare with the final printed total (the last total line, after any subtotal). Equal = `correct`, else `wrong`.
5. Circuits. Keep input order, one entry per circuit. `circuit` = the label exactly as written (number and description, e.g. `C-1 Dock receptacles`).
   Maximum breaker for each copper wire size (project standard):
   - 14 AWG: 15 A   - 12 AWG: 20 A   - 10 AWG: 30 A   - 8 AWG: 40 A   - 6 AWG: 55 A
   Decide `finding` in this order, stop at the first yes:
   a. Breaker amps are MORE than the maximum for the wire size: `breaker_exceeds_wire`.
   b. Else load amps are MORE than 80 percent of the breaker: `load_over_80_percent`. (Equal to 80 percent is NOT over: that is `conforms`.)
      80 percent of breaker: 15 is 12, 20 is 16, 25 is 20, 30 is 24, 35 is 28, 40 is 32, 45 is 36, 50 is 40, 55 is 44, 60 is 48.
   c. Else `conforms`.
   Note: the label `conforms` is only the result of a and b both being no.
6. `issue_count` = (number of wrong lines) + (1 if total_status is wrong) + (number of circuits that are not `conforms`) + (1 if revision_status is mismatch).
7. `decision` = `approve` if issue_count is 0, else `return_for_correction`.
8. Numbers in output are plain JSON numbers (no `$`, no commas, no quotes). `issue_count` is a whole number.

## Traps (Do Not Do These)

- Do not trust printed amounts or printed totals; recompute.
- Do not drop, add or reorder lines or circuits.
- Do not put `Rev` in revision logic; compare only the letters/numbers.
- Do not use the 80 percent rule when the breaker is already too big for the wire (rule a wins).
- Do not wrap the answer in ``` fences or add commentary.

## Example 1
Input:
HARBOR SUPPLY CO WAREHOUSE - ELECTRICAL PACKAGE
Project: Harbor Supply Co Warehouse
Drawing E-101 title block: Rev B
Estimate header: based on drawing Rev C
Item | Qty | Unit cost | Amount
Duplex receptacle | 40 | $18.50 | $740.00
12 AWG THHN wire | 6 | $42.25 | $253.50
Panel breaker 20A | 5 | $11.20 | $65.00
Estimate total: $1,058.50
PANEL SCHEDULE
C-1 Dock receptacles: 12 AWG, 20 A breaker, load 17 A
C-2 Office lights: 14 AWG, 20 A breaker, load 9 A

Work: B vs C = mismatch. 40 x 18.50 = 740.00 correct. 6 x 42.25 = 253.50 correct. 5 x 11.20 = 56.00, printed 65.00 wrong. Total 740 + 253.5 + 56 = 1049.50, printed 1058.50 wrong. C-1: 12 AWG max 20, breaker 20 fine; 80 percent of 20 is 16, load 17 is more, so load_over_80_percent. C-2: 14 AWG max 15, breaker 20 is more, so breaker_exceeds_wire. issues: 1 line + 1 total + 2 circuits + 1 revision = 5.
Output:
{"project": "Harbor Supply Co Warehouse", "revision_status": "mismatch", "estimate_lines": [{"item": "Duplex receptacle", "correct_amount": 740.0, "line_status": "correct"}, {"item": "12 AWG THHN wire", "correct_amount": 253.5, "line_status": "correct"}, {"item": "Panel breaker 20A", "correct_amount": 56.0, "line_status": "wrong"}], "corrected_total": 1049.5, "total_status": "wrong", "circuit_checks": [{"circuit": "C-1 Dock receptacles", "finding": "load_over_80_percent"}, {"circuit": "C-2 Office lights", "finding": "breaker_exceeds_wire"}], "issue_count": 5, "decision": "return_for_correction"}

## Example 2 (different layout, clean package)
Input:
Project: Quillon Depot Lighting Retrofit
Drawing sheet E-201, title block revision: 3
Estimate (prepared from drawing revision 3)
- LED high bay fixture, 24 x $1,250.00 = $30,000.00
- EMT conduit 3/4 in, 350.5 x $2.40 = $841.20
Estimate total: $30,841.20
Circuits:
L-4 Shop lighting | 10 AWG | 30 A breaker | 24 A load

Work: 3 vs 3 = match. 24 x 1250.00 = 30000.00 correct. 350.5 x 2.40 = 841.20 correct. Total 30841.20 correct. L-4: 10 AWG max 30, breaker 30 fine; 80 percent of 30 is 24, load 24 is equal, not over, so conforms. issues 0.
Output:
{"project": "Quillon Depot Lighting Retrofit", "revision_status": "match", "estimate_lines": [{"item": "LED high bay fixture", "correct_amount": 30000.0, "line_status": "correct"}, {"item": "EMT conduit 3/4 in", "correct_amount": 841.2, "line_status": "correct"}], "corrected_total": 30841.2, "total_status": "correct", "circuit_checks": [{"circuit": "L-4 Shop lighting", "finding": "conforms"}], "issue_count": 0, "decision": "approve"}
