---
name: s1363
description: Record production data (weight, amount processed, product type, processing time and temperature) from a food roasting, baking, or drying machine log.
---

# Record Production Data

## Output Format

Return one JSON object with exactly these keys, and nothing else:

{"machine_id": "...", "product_type": "...", "product_name": "...", "weight_kg": 0.0, "amount_processed_units": 0, "processing_minutes": 0, "temperature_c": 0.0}

No markdown fences. No extra prose.

## Steps

1. Machine id: the code after "Packet," or after "Machine" (like `RB-7`, `DR-4`, `BK-3`). Copy it character for character.
2. Product name: the words after "we ran" / "Product:" up to "on ... duty". Copy it exactly, keeping capital letters (for example `Harbor Blend Coffee`).
3. product_type, by the duty word (only these three values):
   - roast, roasting -> "roasted"
   - bake, baking -> "baked"
   - dry, drying, dehydrate -> "dried"
4. Find each number by the WORD RIGHT AFTER IT:
   - number followed by "units" (or trays, pieces) -> amount_processed_units (integer). It is the "Total ... units" number.
   - number followed by "kg" -> weight_kg (number). It is the "... kg net" number.
   - number followed by "minutes" -> processing_minutes (integer).
   - number followed by "C" -> temperature_c (number, write like 253.0).
   The units count and the kg weight are DIFFERENT numbers. Never put the units count in weight_kg, and never put the kg value in amount_processed_units.
5. Thousands separators: remove the comma and keep every digit. `1,564` -> 1564, `2,583` -> 2583, `2,691` -> 2691. A comma is NOT a decimal point: never turn 1,564 into 1.564. Count the digits: after a comma there are always three more digits.
6. Only if the log says so: grams -> divide by 1000 for kg; hours and minutes -> hours x 60 + minutes; Fahrenheit -> (F - 32) x 5 / 9.
7. Re-check: weight_kg is the number before "kg"; amount_processed_units is the number before "units".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the seven listed.
- Do not change capitalization of the machine id or product name.
- Do not swap weight and units count.
- Do not turn a comma into a decimal point.
- A time of `1 h 05 min` is 65 minutes, not 105.

## Examples

### Example 1
Input:
Packet, DR-4.
Work note: we ran Chili Flakes on dehydrate duty. Total 1,564 units went through, 149.0 kg net, over 183 minutes. Temperature held at 131 C.
Reading: units = 1,564 -> 1564; kg = 149.0; minutes = 183; C = 131.
Output:
{"machine_id": "DR-4", "product_type": "dried", "product_name": "Chili Flakes", "weight_kg": 149.0, "amount_processed_units": 1564, "processing_minutes": 183, "temperature_c": 131.0}

### Example 2
Input:
Packet, BK-5.
Work note: we ran Harbor Blend Coffee on roast duty. Total 1938 units went through, 383.0 kg net, over 35 minutes. Temperature held at 246 C.
Reading: units = 1938; kg = 383.0; minutes = 35; C = 246.
Output:
{"machine_id": "BK-5", "product_type": "roasted", "product_name": "Harbor Blend Coffee", "weight_kg": 383.0, "amount_processed_units": 1938, "processing_minutes": 35, "temperature_c": 246.0}

### Example 3 (different units)
Input:
Drying run on OV-3. Product: Quillon Apricot Slices. Weight 1,250 g of product, 240 trays processed, drying time 4 hours, temperature 140 F.
Output:
{"machine_id": "OV-3", "product_type": "dried", "product_name": "Quillon Apricot Slices", "weight_kg": 1.25, "amount_processed_units": 240, "processing_minutes": 240, "temperature_c": 60.0}
