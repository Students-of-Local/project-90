---
name: s1202
description: Turn a receiving report, shipping manifest or production log into a JSON record documenting each line's quantity, quality, type, weight, test result and value, plus document totals.
---

# Material Record Entry (Project 90, <= 3B Tier)

You file shipping, receiving and production records. Read one document and write ONE JSON object. No markdown fences, no prose before or after.

## Output Format (keys in this order)

{"record_type":"","document_number":"","party":"","weight_unit":"","lines":[LINE,...],"total_counted":0,"total_accepted":0,"total_weight":0.0,"total_value":0.0,"lines_out_of_limits":0}

LINE = {"item_code":"","description":"","material_type":"","quantity_counted":0,"quantity_rejected":0,"quantity_accepted":0,"quality_grade":"","test_reading":0.0,"test_status":"","line_weight":0.0,"line_value":0.0,"disposition":""}

One LINE per item line, in the same order as the document. Never skip, merge or reorder lines.

## Steps

1. Header. `record_type`:
   - "receiving" = Receiving Report, goods received at dock.
   - "shipping" = Shipping Manifest, goods shipped to a customer.
   - "production" = Production Log, goods produced on a line.
   `document_number` = the document number exactly as printed (`RR-48213`). `party` = vendor, customer or line name exactly as printed, same capitalization (`Harbor Supply Co`). `weight_unit` = "kg" or "lb" (whichever the document uses for weights).
2. For each item line copy character for character: `item_code`, `description`. Do not fix spelling or case.
3. `material_type` (exact word on the line):
   - raw material -> "raw_material"; component -> "component"; finished goods -> "finished_goods"; packaging -> "packaging".
4. `quality_grade`: Grade A -> "grade_a", Grade B -> "grade_b", Grade C -> "grade_c".
5. Quantities (whole numbers). `quantity_counted` = the received / shipped / produced count. `quantity_rejected` = the rejected / damaged / scrap count (0 if none shown). Remove thousands commas keeping every digit: `1,200` -> 1200, `12,500` -> 12500. `quantity_accepted` = counted - rejected.
6. `test_reading` = the lab/test reading, copied as written. Spec limits are the min and max beside it.
   `test_status` rule (inclusive limits):
   - reading smaller than min -> "below_min"
   - reading larger than max -> "above_max"
   - otherwise (reading equal to min, equal to max, or between) -> "within_limits"
   Equal to a limit is still "within_limits".
7. `line_weight` = quantity_counted x unit weight (all units counted, rejected too). Round to 2 decimals.
8. `line_value` = quantity_accepted x unit price (rejected units have no value). Round to 2 decimals. If accepted is 0, the value is 0.0.
9. `disposition`:
   - quantity_rejected is 0 -> "accept_all"
   - quantity_rejected equals quantity_counted -> "reject_all"
   - otherwise -> "partial_accept"
10. Totals: `total_counted` = sum of quantity_counted; `total_accepted` = sum of quantity_accepted; `total_weight` = sum of line_weight; `total_value` = sum of line_value (2 decimals); `lines_out_of_limits` = how many lines have test_status other than "within_limits".
11. Check before answering: line count matches the document, every total re-added, valid JSON, all numbers plain (no commas, no $, no units).

## Reading messy documents

- Column names vary: Qty Rcvd / Qty Shipped / Qty Made = counted; Rej / Dmg / Scrap = rejected; Wt/ea = unit weight; Price/ea = unit value; Lab / Assay / Test = reading with (min-max) spec.
- Ignore notes, signatures, carrier names, dates, PO numbers and footers; they are not output fields.
- Lines may be in a table or in sentences; still produce one LINE each.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not put commas in numbers (`1200`, not `1,200`).
- Do not use rejected units in the value; do use them in the weight.
- Do not change the case of names: `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not use any enum value other than the ones listed above.
- Do not invent document numbers or lines.

## Example

Input:
RECEIVING REPORT   No. RR-48213
Vendor: Harbor Supply Co    Received at dock 2025-03-11    Weights in kg
Item    | Description       | Type         | Qty Rcvd | Rej | Wt/ea | Price/ea | QC      | Lab (min-max)
FS-2210 | Hex bolt M10 x 40 | component    | 1,200    | 0   | 0.02  | $0.15    | Grade A | 8.8 (8.0-9.5)
RM-0417 | Steel coil 2mm    | raw material | 40       | 5   | 25.5  | $31.25   | Grade B | 410 (420-520)
PK-0093 | Carton 12x12      | packaging    | 300      | 300 | 0.35  | $0.80    | Grade C | 3.1 (3.0-3.1)
Note: carrier left 11:40.

Work:
- line 1: accepted 1200; weight 1200 x 0.02 = 24.0; value 1200 x 0.15 = 180.0; 8.8 between 8.0 and 9.5 -> within_limits; rejected 0 -> accept_all
- line 2: accepted 35; weight 40 x 25.5 = 1020.0; value 35 x 31.25 = 1093.75; 410 < 420 -> below_min; partial_accept
- line 3: accepted 0; weight 300 x 0.35 = 105.0; value 0.0; 3.1 equals max -> within_limits; reject_all
- totals: counted 1540; accepted 1235; weight 1149.0; value 1273.75; out of limits 1

Output:
{"record_type":"receiving","document_number":"RR-48213","party":"Harbor Supply Co","weight_unit":"kg","lines":[{"item_code":"FS-2210","description":"Hex bolt M10 x 40","material_type":"component","quantity_counted":1200,"quantity_rejected":0,"quantity_accepted":1200,"quality_grade":"grade_a","test_reading":8.8,"test_status":"within_limits","line_weight":24.0,"line_value":180.0,"disposition":"accept_all"},{"item_code":"RM-0417","description":"Steel coil 2mm","material_type":"raw_material","quantity_counted":40,"quantity_rejected":5,"quantity_accepted":35,"quality_grade":"grade_b","test_reading":410,"test_status":"below_min","line_weight":1020.0,"line_value":1093.75,"disposition":"partial_accept"},{"item_code":"PK-0093","description":"Carton 12x12","material_type":"packaging","quantity_counted":300,"quantity_rejected":300,"quantity_accepted":0,"quality_grade":"grade_c","test_reading":3.1,"test_status":"within_limits","line_weight":105.0,"line_value":0.0,"disposition":"reject_all"}],"total_counted":1540,"total_accepted":1235,"total_weight":1149.0,"total_value":1273.75,"lines_out_of_limits":1}

## If the checker prints FIX lines

Change only what the FIX line names, then print the full JSON object again.
