---
name: rate-metrics
description: Compute on-time delivery rate, fill rate, inventory turns, defect percentage or average defects per lot from a log and reply with one JSON object.
---

# Rate Metrics (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no other text. Keys in this order:

{"company":"...","metric":"...","formula":"...","unit":"...","numerator":0,"denominator":0,"result":0}

## Steps

1. Copy the company name from the report header character for character (keep capitals, e.g. `Harbor Supply Co`).
2. Pick the metric from the words in the request:
   - "on-time delivery rate" -> `on_time_rate`
   - "fill rate" or "order fulfillment rate" -> `fill_rate`
   - "inventory turns" or "turnover" -> `inventory_turns`
   - "defect percentage" or "percent defective" -> `defect_percent`
   - "average defects per lot" -> `average_defects_per_lot`
3. Write numbers without `$` and without commas. Keep every digit: `233,000` becomes `233000`, `1,250,400` becomes `1250400`.
4. Find numerator and denominator with the table.
5. result = multiplier x numerator / denominator. Round half up to 2 decimals (2.3333 -> 2.33, 3.90625 -> 3.91). If denominator is 0, result is 0.
6. Copy `formula` and `unit` from the table exactly.

| metric | numerator | denominator | multiplier | unit |
|---|---|---|---|---|
| on_time_rate | number of deliveries on time | number of deliveries | 100 | percent |
| fill_rate | sum of units shipped (each line capped at units ordered) | sum of units ordered | 100 | percent |
| inventory_turns | sum of all cost of goods sold entries | average of the inventory readings (sum / how many readings) | 1 | turns |
| defect_percent | sum of defective units | sum of units inspected | 100 | percent |
| average_defects_per_lot | sum of defective units | number of lots inspected | 1 | defects_per_lot |

Formula text, exactly:
- on_time_rate: `on-time deliveries / total deliveries x 100`
- fill_rate: `units shipped / units ordered x 100`
- inventory_turns: `cost of goods sold / average inventory`
- defect_percent: `defective units / units inspected x 100`
- average_defects_per_lot: `defective units / lots inspected`

## Rules that differ from everyday meaning

- A delivery is on time when delivered date is the same as or earlier than promised date. Only a later date is late. Compare year, then month, then day.
- Fill rate: a line shipped more than ordered counts only the ordered units (ordered 50, shipped 55 counts 50).
- Inventory turns: use ALL inventory readings listed, not only the first and last. Do not use the ending value alone.
- Count every row in the log once. Do not skip rows.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not write percent signs or words in number fields.
- Do not change the company spelling.
- Do not round the numerator or denominator before dividing.
- Do not add keys.

## Example 1 (delivery log)

Input:
Harbor Supply Co - Delivery log, March. Report the on-time delivery rate.
PO-1001 promised 2026-03-02 delivered 2026-03-02
PO-1002 promised 2026-03-04 delivered 2026-03-06
PO-1003 promised 2026-03-09 delivered 2026-03-08
PO-1004 promised 2026-03-12 delivered 2026-03-12

Work: 1001 same day = on time. 1002 late. 1003 early = on time. 1004 same day = on time. 3 of 4. 100 x 3 / 4 = 75.

Output:
{"company":"Harbor Supply Co","metric":"on_time_rate","formula":"on-time deliveries / total deliveries x 100","unit":"percent","numerator":3,"denominator":4,"result":75.0}

## Example 2 (inventory turns)

Input:
Delta Parts Ltd - Q1 ledger. Compute inventory turns.
Cost of goods sold: Jan $41,000; Feb $38,500; Mar $45,500
Inventory on hand: Jan 31 $30,000; Feb 28 $34,000; Mar 31 $32,000

Work: COGS = 41000 + 38500 + 45500 = 125000. Average inventory = (30000 + 34000 + 32000) / 3 = 32000. 125000 / 32000 = 3.90625 -> 3.91.

Output:
{"company":"Delta Parts Ltd","metric":"inventory_turns","formula":"cost of goods sold / average inventory","unit":"turns","numerator":125000,"denominator":32000,"result":3.91}

## Example 3 (defects)

Input:
Quillon Plastics - Inspection log. Compute the defect percentage.
Lot L-17: 480 inspected, 12 defective
Lot L-18: 520 inspected, 9 defective
Lot L-19: 500 inspected, 14 defective

Work: inspected 480 + 520 + 500 = 1500. Defective 12 + 9 + 14 = 35. 100 x 35 / 1500 = 2.3333 -> 2.33.

Output:
{"company":"Quillon Plastics","metric":"defect_percent","formula":"defective units / units inspected x 100","unit":"percent","numerator":35,"denominator":1500,"result":2.33}

If the same log asked for the average defects per lot: 35 / 3 = 11.67, denominator 3, unit defects_per_lot.

## Example 4 (fill rate)

Lines: SO-220-1 ordered 100 shipped 90; SO-220-2 ordered 50 shipped 55. Shipped counted 90 + 50 = 140. Ordered 150. 100 x 140 / 150 = 93.33.
