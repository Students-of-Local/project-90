---
name: s1378
description: Extract batch facts from a production log; render.py computes material requirements and yield.
---

# Material Requirements and Yield

You only COPY numbers and names from the log. You do NOT multiply or divide: the script render.py does that.

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"batch_id": "<batch id>", "target_units": <number>, "measured_output": <number>, "requirements": [{"name": "<ingredient name>", "quantity_per_unit": <number>}]}

Do not add any other key (no quantity, no yield_percent).

## Steps

1. batch_id: copy the batch id character for character, with its original capitalization and prefix (for example `B-2632`, `LOT-5485`, `CP-1669`). It follows words like Batch, Batch No., Batch ref. It is not the work order number (WO-...), not a lot number like L6606, not a PO.
2. target_units: the planned amount of finished product. It is labelled Scheduled charge, Target output, Target batch size, Batch size ordered, planned qty, or similar. It is NOT the measured / packed-out / recorded output. Write it as a plain number. Remove thousands commas and keep every digit: `1,250` becomes `1250`, `15,000` becomes `15000`, `862.5` stays `862.5`. Ignore the unit word (L, gal, lb, kg, pounds, liters).
3. measured_output: the amount actually produced: Measured output, Packed-out quantity, Finished product recorded. Plain number, commas removed (`13,350` becomes `13350`). If the log says none recorded or 0, write 0.
4. requirements: one entry per ingredient line of the FORMULA, in the order listed, and only those lines. Do not invent or add ingredients (the product name is not an ingredient). name = copy the ingredient name exactly with its original capitalization, without the unit. quantity_per_unit = the rate per 1 unit of product (column or text like `Qty per unit`, `qty/unit`, `Rate per unit`, `lb/unit`, `per unit of finished product`). Copy the rate as written, for example 2.26 or 0.244. Do NOT copy the Lot, Tank, Grade, Seq, setpoint, hold time, drums filled or revision numbers.
5. Do not multiply anything. Do not write numbers as strings.
6. The script checks the reply. If it prints a line starting with FIX:, correct that and answer again.

## Example 1

Input: Batch `B-2041` targets 500 units. Ingredients: Sodium Carbonate 0.4 per unit, Glycerin Base 1.25 per unit. Measured output 470.

Output:
{"batch_id": "B-2041", "target_units": 500, "measured_output": 470, "requirements": [{"name": "Sodium Carbonate", "quantity_per_unit": 0.4}, {"name": "Glycerin Base", "quantity_per_unit": 1.25}]}

## Example 2

Input: Batch ref LOT-5485. Target output: 1,250 pounds. Formula per 1 lb: Harbor Supply Co Salt: 2.72 lb/unit. Measured output: 0 pounds (none recorded).

Output:
{"batch_id": "LOT-5485", "target_units": 1250, "measured_output": 0, "requirements": [{"name": "Harbor Supply Co Salt", "quantity_per_unit": 2.72}]}
