---
name: s0467
description: Review a completed electrical drawing sheet and its cost estimate for accuracy and code conformity, and answer with one fixed JSON review.
---

# Drawing and Estimate Review (Project 90, <= 3B Tier)

You get a review packet: a title block (project, sheet number), a circuit schedule, and a cost estimate table with a printed grand total. You check every circuit and every estimate row, then answer with ONE JSON object.

## Output Format

Only the JSON object. No ``` fences, no prose before or after. Keys in this order:

{"drawing_number": "E-114",
 "circuit_reviews": [{"circuit_id": "C-1", "finding": "conforms"}],
 "estimate_reviews": [{"item": "Duplex Receptacle 20A", "quantity_check": "matches_drawing", "amount_check": "amount_correct", "corrected_amount": 222.00}],
 "stated_total_check": "total_foots",
 "corrected_total": 996.00,
 "overall": "return_for_correction"}

One circuit_reviews entry per schedule row and one estimate_reviews entry per estimate row, in the same order as the input. Never skip, merge, sort, or add rows.

## Copying text

Copy drawing_number, circuit_id and item character for character, with the same capital letters, dashes, digits and spaces (for example `E-114`, `P1-3`, `Harbor Supply Co`, `LED Troffer 2x4`). Do not retype them from memory and do not fix them.

## Numbers

Remove `$` and thousands separators but keep every digit: `1,233,000` becomes `1233000`, `12,450.50` becomes `12450.50`. Each comma stands for three more digits. Write money as plain numbers, 2 decimals when you can.

## Steps

### A. Each circuit (breaker amps, wire AWG, load amps)
Wire ampacity table (copper):
| AWG | 14 | 12 | 10 | 8 | 6 |
| max amps | 15 | 20 | 30 | 40 | 55 |

For each circuit apply these rules IN ORDER and stop at the first that is true:
1. breaker amps is GREATER than the wire max amps -> `wire_too_small_for_breaker`
2. load amps is GREATER than 0.8 times breaker amps -> `load_over_80_percent` (a load exactly equal to 0.8 times breaker is NOT over, so it conforms)
3. otherwise -> `conforms`

0.8 times breaker: 15->12, 20->16, 25->20, 30->24, 40->32, 50->40, 60->48.
Note: `conforms` here only means these two code checks pass.

### B. Each estimate row (drawing_count, estimate_qty, unit_cost, stated_amount)
1. quantity_check: `matches_drawing` if estimate_qty equals drawing_count, else `differs_from_drawing`.
2. amount_check: compute estimate_qty x unit_cost. If it equals stated_amount -> `amount_correct`, else `amount_wrong`. (This uses estimate_qty, not drawing_count.)
3. corrected_amount: drawing_count x unit_cost, 2 decimals. (The drawing is the authority.)

### C. Totals
1. Add up all stated_amount values. If that equals the printed grand total -> `total_foots`, else `total_does_not_foot`.
2. corrected_total = the sum of all corrected_amount values.

### D. overall
`approve` only if EVERY circuit is `conforms`, EVERY row is `matches_drawing` and `amount_correct`, and the total is `total_foots`. If anything else appears -> `return_for_correction`.

## Traps (Do Not Do These)

- Do not use the printed total to compute corrected_total; add the corrected amounts.
- Do not use stated_amount in corrected_amount.
- Do not write the gauge as `12 AWG`; it only matters for the table lookup.
- Do not wrap the answer in ``` fences or add commentary.
- Do not rename the enum words; use them exactly.

## Worked Example

Input (summary of packet):
Project Larkfield Annex, Sheet E-114.
Circuits: C-1 20 A breaker, 12 AWG, load 14.0 A. C-2 30 A breaker, 12 AWG, load 22.0 A. C-3 20 A breaker, 12 AWG, load 17.5 A.
Estimate: Duplex Receptacle 20A, drawing 12, est qty 12, $18.50, $222.00. LED Troffer 2x4, drawing 8, est qty 6, $86.25, $517.50. Conduit EMT 3/4 in, drawing 40, est qty 40, $2.10, $94.00. Grand total $833.50.

Work:
- C-1: 20 > 20? no. 14.0 > 16? no -> conforms.
- C-2: 30 > 20 -> wire_too_small_for_breaker.
- C-3: 20 > 20? no. 17.5 > 16 -> load_over_80_percent.
- Receptacle: 12 = 12 matches; 12 x 18.50 = 222.00 correct; corrected 222.00.
- Troffer: 8 vs 6 differs; 6 x 86.25 = 517.50 correct; corrected 8 x 86.25 = 690.00.
- Conduit: 40 = 40 matches; 40 x 2.10 = 84.00, stated 94.00 -> amount_wrong; corrected 84.00.
- Stated amounts 222.00 + 517.50 + 94.00 = 833.50 = total -> total_foots.
- corrected_total = 222.00 + 690.00 + 84.00 = 996.00. Flags exist -> return_for_correction.

Output:
{"drawing_number": "E-114", "circuit_reviews": [{"circuit_id": "C-1", "finding": "conforms"}, {"circuit_id": "C-2", "finding": "wire_too_small_for_breaker"}, {"circuit_id": "C-3", "finding": "load_over_80_percent"}], "estimate_reviews": [{"item": "Duplex Receptacle 20A", "quantity_check": "matches_drawing", "amount_check": "amount_correct", "corrected_amount": 222.00}, {"item": "LED Troffer 2x4", "quantity_check": "differs_from_drawing", "amount_check": "amount_correct", "corrected_amount": 690.00}, {"item": "Conduit EMT 3/4 in", "quantity_check": "matches_drawing", "amount_check": "amount_wrong", "corrected_amount": 84.00}], "stated_total_check": "total_foots", "corrected_total": 996.00, "overall": "return_for_correction"}

If the checker prints FIX: lines, correct exactly those points and answer again with the whole JSON.
