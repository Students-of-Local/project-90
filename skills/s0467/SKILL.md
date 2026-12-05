---
name: s0467
description: Review an electrical drawing panel schedule and its cost estimate for accuracy and code/standard conformity, and answer with per-item findings as JSON.
---

# Drawing and Estimate Review (Project 90, <= 3B Tier)

The input is a review packet: a title block, a panel schedule (one row per circuit), a cost estimate
(one row per item, with a drawing takeoff quantity and a price-book price), and a spec limit.
You check every circuit and every estimate line, in the order given, and answer with JSON only.

## Output Format

Only one JSON object. No ``` fences. No extra words. Keys in this order:

{"project": "...", "sheet": "...",
 "circuit_reviews": [{"circuit_id": "...", "finding": "..."}],
 "panel_total_finding": "...",
 "estimate_reviews": [{"item": "...", "finding": "..."}],
 "subtotal_finding": "...", "total_finding": "...",
 "corrected_total": 0.00, "failed_circuits": 0, "failed_lines": 0,
 "disposition": "..."}

Copy `project`, every `circuit_id` and every `item` character for character (keep capitals,
spaces, hyphens). `sheet` is only the sheet number, such as `E-201` (no `Rev`). One review per circuit and one
per estimate line, same order as the input. Never skip, merge or sort rows.

## Numbers

Remove commas and $ signs but keep every digit: `12,250.50` becomes `12250.50`; `233,000` becomes `233000`.
Each comma stands for three more digits. `10%` means use 10 in the formulas below.

## Part A: each circuit (do the checks in this order, stop at the first failure)

Wire table (copper): ampacity = highest breaker the wire may have; R = ohms per 1000 ft.

| Wire | ampacity | R |
|------|----------|---|
| 14 AWG | 15 | 3.14 |
| 12 AWG | 20 | 1.98 |
| 10 AWG | 30 | 1.24 |
| 8 AWG | 40 | 0.778 |
| 6 AWG | 55 | 0.491 |
| 4 AWG | 70 | 0.308 |
| 3 AWG | 85 | 0.245 |
| 2 AWG | 95 | 0.194 |

First: amps = load VA / volts.
1. If breaker amps is more than the wire ampacity: `wire_too_small_for_breaker`.
2. Else needed = amps x 1.25 when duty is `continuous`, or amps x 1 when duty is `intermittent`
   (the word means exactly this; CONT = continuous, INT = intermittent).
   If breaker amps is less than needed: `breaker_too_small_for_load`. Equal is fine.
3. Else VD% = 2 x R x run_ft / 1000 x amps / volts x 100.
   If VD% is more than the spec voltage-drop limit: `voltage_drop_too_high`. Equal is fine.
4. Else `ok`.

Panel total: add all circuit VA values. Same as the stated panel total: `panel_total_correct`,
otherwise `panel_total_wrong`.

## Part B: each estimate line (stop at the first failure)

1. qty x unit price must equal the stated extension to the cent (a difference of 0.005 or less is fine).
   If not: `extension_wrong`.
2. Else if qty is not equal to the drawing qty: `quantity_differs_from_drawing`.
3. Else if unit price is not equal to the book price: `price_differs_from_book`.
4. Else `ok`.

Subtotal: add the stated extensions as printed (not your own products). Equal to the stated subtotal
within 0.005: `subtotal_correct`, else `subtotal_wrong`.
Total: stated subtotal x (1 + markup/100). Equal to the stated total within 0.005: `total_correct`,
else `total_wrong`.

## Part C: corrected total and disposition

- `corrected_total` = (sum over ALL lines of drawing qty x book price) x (1 + markup/100), rounded to 2 decimals.
  It uses the drawing qty and the book price, not the estimate's own qty and price.
- `failed_circuits` = number of circuits whose finding is not `ok`.
- `failed_lines` = number of lines whose finding is not `ok`.
- `disposition` = `approve` only if failed_circuits is 0, failed_lines is 0, and panel_total_finding,
  subtotal_finding and total_finding are all correct. Otherwise `return_for_correction`.

## Steps

1. Copy project and sheet from the title block.
2. Write the table of circuits; compute amps for each; apply Part A in order.
3. Add the VA values for the panel total.
4. Apply Part B to each line; then subtotal and total.
5. Compute corrected_total, the two counts, and the disposition.
6. Check: reviews count equals rows count; counts match the non-ok findings.

## Traps (Do Not Do These)

- Do not use the 125% rule for `intermittent` circuits.
- Do not call equal values a failure (breaker equal to needed, VD equal to the limit).
- Do not report two findings for one row; use only the first failing check.
- Do not use your own product sums for the subtotal check; use the printed extensions.
- Do not use the markup as 0.125 when it is 12.5%; divide by 100 once.
- Do not wrap the answer in ``` fences or add commentary.

## Example

Input:
PROJECT: Harbor Supply Co Warehouse Fit-Out   SHEET E-201 Rev C
PANEL LP-2 SCHEDULE. Spec: max voltage drop 3%
Ckt | Load | VA | Volts | Duty | Breaker | Wire | Run ft
1 | Dock lighting | 1920 | 120 | CONT | 20A | 12 AWG | 90
2 | Compressor | 2400 | 240 | INT | 30A | 12 AWG | 40
3 | Receptacles | 1440 | 120 | INT | 20A | 12 AWG | 60
Panel total stated: 5760 VA
ESTIMATE (overhead and profit 10%)
Item | Unit | Qty | Dwg qty | Unit price | Book price | Ext
Duplex receptacle | EA | 24 | 24 | 6.50 | 6.50 | 156.00
20A breaker | EA | 10 | 12 | 18.00 | 18.00 | 180.00
12 AWG THHN wire | LF | 500 | 500 | 0.45 | 0.42 | 225.00
Subtotal stated 561.00. Total stated 617.10

Work:
- Ckt 1: amps 16. Wire 12 AWG ampacity 20, breaker 20 fine. Needed 16 x 1.25 = 20, breaker 20 fine.
  VD = 2 x 1.98 x 90 / 1000 x 16 / 120 x 100 = 4.752 %, more than 3: voltage_drop_too_high.
- Ckt 2: breaker 30 is more than 20: wire_too_small_for_breaker.
- Ckt 3: amps 12, breaker fine, VD = 2.376 %: ok.
- Panel: 1920 + 2400 + 1440 = 5760: panel_total_correct.
- Line 1 ok. Line 2: 10 x 18 = 180 fine, qty 10 is not 12: quantity_differs_from_drawing.
  Line 3: 500 x 0.45 = 225 fine, qty same, 0.45 is not 0.42: price_differs_from_book.
- Subtotal 156 + 180 + 225 = 561: subtotal_correct. Total 561 x 1.10 = 617.10: total_correct.
- Corrected: 24 x 6.50 + 12 x 18 + 500 x 0.42 = 156 + 216 + 210 = 582; 582 x 1.10 = 640.20.

Output:
{"project": "Harbor Supply Co Warehouse Fit-Out", "sheet": "E-201", "circuit_reviews": [{"circuit_id": "1", "finding": "voltage_drop_too_high"}, {"circuit_id": "2", "finding": "wire_too_small_for_breaker"}, {"circuit_id": "3", "finding": "ok"}], "panel_total_finding": "panel_total_correct", "estimate_reviews": [{"item": "Duplex receptacle", "finding": "ok"}, {"item": "20A breaker", "finding": "quantity_differs_from_drawing"}, {"item": "12 AWG THHN wire", "finding": "price_differs_from_book"}], "subtotal_finding": "subtotal_correct", "total_finding": "total_correct", "corrected_total": 640.2, "failed_circuits": 2, "failed_lines": 2, "disposition": "return_for_correction"}
