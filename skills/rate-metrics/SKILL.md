---
name: rate-metrics
description: Read a delivery, order, stock or inspection log and compute one rate, percentage, turns or average figure with row-by-row outcomes, as a JSON object.
---

# Rate, Percentage and Average Metrics (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"company":"<name>","metric":"<metric>","rows":[{"ref":"<row id>","outcome":"ok"}],"active_rows":0,"numerator":0,"denominator":0,"result":0}

- "rows" has one entry for EVERY row of the log table, in the same order.
- Numbers are plain: no commas, no % sign, no quotes. `233,000` becomes `233000` (keep every digit; each comma stands for three more digits).

## Steps

1. company: copy the company name from the report header character for character, keeping capitals (for example `Harbor Supply Co`).
2. metric: pick it from the report title or request:
   - "on-time delivery rate" / "on time" -> `on_time_delivery_rate`
   - "order fulfillment rate" -> `order_fulfillment_rate`
   - "inventory turns" / "inventory turnover" -> `inventory_turns`
   - "defect percentage" / "percent defective" -> `defect_percentage`
   - "average defects per batch" -> `average_defects_per_batch`
3. For each row, in order, copy its id into "ref" exactly as written (`PO-1041`, `Lot A7`, `Jan`).
4. Give each row an outcome (rules below).
5. active_rows = number of rows whose outcome is not "skip".
6. Compute numerator, denominator and result with the table below.
7. Round with half up to 2 decimals (`66.666` -> `66.67`, `12.5` stays `12.5`, `6.0` is written `6`).
8. Check: one rows entry per table row, active_rows is right, result matches numerator and denominator.

## Outcome rules (exact; the words are labels, not everyday meaning)

- `skip`: the row status says cancelled or voided. Always, for every metric. A skipped row is used nowhere else.
- For all other rows:
  - on_time_delivery_rate: `ok` if the delivered date is the SAME day or EARLIER than the promised date. `miss` if it is later. Dates are YYYY-MM-DD: compare year, then month, then day.
  - order_fulfillment_rate: `ok` if quantity shipped is GREATER THAN OR EQUAL to quantity ordered. `miss` if it is less.
  - inventory_turns, defect_percentage, average_defects_per_batch: ALWAYS `ok`, even when the row has many defects. `miss` is never used.

## Which columns to use (ignore the other columns)

- on_time_delivery_rate: promised date and delivered date (quantities are decoys).
- order_fulfillment_rate: quantity ordered and quantity shipped (dates are decoys).
- inventory_turns: cost of goods sold (COGS) and ending inventory value.
- defect_percentage and average_defects_per_batch: units inspected and units defective.

## Formulas (only rows that are not skip)

| metric | numerator | denominator | result |
|---|---|---|---|
| on_time_delivery_rate | count of ok | active_rows | numerator / denominator * 100 |
| order_fulfillment_rate | count of ok | active_rows | numerator / denominator * 100 |
| inventory_turns | sum of COGS | sum of ending inventory / active_rows, rounded to 2 decimals | numerator / denominator (use the rounded denominator) |
| defect_percentage | sum of defective | sum of inspected | numerator / denominator * 100 |
| average_defects_per_batch | sum of defective | active_rows | numerator / denominator |

If the denominator is 0, the result is 0.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not drop skipped rows from "rows"; list them with outcome "skip".
- Do not count a skipped row in any sum or count.
- Do not change the case of names or row ids.
- Do not write the result with a % sign. 66.67 is right, "66.67%" is wrong.
- Do not mark a late row `ok`. A delivery on the promised day is `ok`.
- Do not use the dates for defect or inventory metrics, nor the quantities for on-time.

## Examples

### Example 1 (on-time delivery)
Input:
Harbor Supply Co - Supplier delivery log, Q3 2025
Report: on-time delivery rate
PO | Promised | Delivered | Qty ordered | Qty received | Status
PO-1041 | 2025-07-03 | 2025-07-02 | 120 | 120 | closed
PO-1042 | 2025-07-10 | 2025-07-12 | 80 | 80 | closed
PO-1043 | 2025-07-15 | 2025-07-15 | 200 | 190 | closed
PO-1044 | 2025-07-22 | 2025-07-30 | 60 | 0 | cancelled

Output:
{"company":"Harbor Supply Co","metric":"on_time_delivery_rate","rows":[{"ref":"PO-1041","outcome":"ok"},{"ref":"PO-1042","outcome":"miss"},{"ref":"PO-1043","outcome":"ok"},{"ref":"PO-1044","outcome":"skip"}],"active_rows":3,"numerator":2,"denominator":3,"result":66.67}

(PO-1042 is later than promised. PO-1043 is the same day, so ok. PO-1044 is cancelled. 2 / 3 * 100 = 66.67.)

### Example 2 (order fulfillment)
Input:
Northgate Metals Ltd - Order desk, week 14 - order fulfillment rate
Order | Qty ordered | Qty shipped | Status
SO-77 | 40 | 40 | closed
SO-78 | 25 | 20 | closed

Output:
{"company":"Northgate Metals Ltd","metric":"order_fulfillment_rate","rows":[{"ref":"SO-77","outcome":"ok"},{"ref":"SO-78","outcome":"miss"}],"active_rows":2,"numerator":1,"denominator":2,"result":50}

### Example 3 (inventory turns)
Input:
Northgate Metals Ltd - Stock report H1 2025 - inventory turns
Month | COGS | Ending inventory | Status
Jan | 41,000 | 20,000 | closed
Feb | 38,500 | 18,500 | closed
Mar | 45,000 | 22,500 | closed

Output:
{"company":"Northgate Metals Ltd","metric":"inventory_turns","rows":[{"ref":"Jan","outcome":"ok"},{"ref":"Feb","outcome":"ok"},{"ref":"Mar","outcome":"ok"}],"active_rows":3,"numerator":124500,"denominator":20333.33,"result":6.12}

(COGS 41000+38500+45000 = 124500. Inventory 20000+18500+22500 = 61000, / 3 = 20333.33. 124500 / 20333.33 = 6.12.)

### Example 4 (defect percentage)
Input:
Brightline Plastics Inc - Final inspection log - defect percentage
Lot | Inspected | Defective | Status
Lot A7 | 1,200 | 18 | closed
Lot A8 | 950 | 21 | closed
Lot A9 | 1,850 | 31 | voided

Output:
{"company":"Brightline Plastics Inc","metric":"defect_percentage","rows":[{"ref":"Lot A7","outcome":"ok"},{"ref":"Lot A8","outcome":"ok"},{"ref":"Lot A9","outcome":"skip"}],"active_rows":2,"numerator":39,"denominator":2150,"result":1.81}

(Same log asked as average defects per batch: numerator 39, denominator 2, result 19.5, metric `average_defects_per_batch`.)
