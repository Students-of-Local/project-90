---
name: s1363
description: Record production data (weight processed, amount, product type, time and temperature) from a food roasting, baking, or drying machine log as a structured record.
---

# Record Production Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"batch_id": "...", "product_name": "...", "product_type": "...", "line": "...", "weight_kg": 0, "units_processed": 0, "start_time": "HH:MM", "end_time": "HH:MM", "temperature_c": 0}

No markdown fences. No extra text. No extra keys.

## Steps

1. Find the batch id. Copy it character for character (for example `RB-0412`).
2. Find the product name. Copy it character for character, keeping the original capitalization (for example `Almond Blend`). Do not include the batch id in it.
3. Set `product_type` by the cue rule: `roasted` if the input says roast, roasted, nuts, or beans; `baked` if it says bake, baked, bread, loaf, or biscuit; `dried` if it says dry, dried, dehydrat, or jerky; otherwise `other`.
4. Find the line or machine name (for example `Roaster 2`). Copy it exactly.
5. Weight: find the total weight in kilograms. If the input gives grams, divide by 1000. If it gives a number with thousands separators, remove the commas and keep every digit (`233,500` becomes `233500`).
6. Units processed: the count of trays, loaves, or pieces, as an integer.
7. Start and end time: copy as `HH:MM` 24-hour. Convert am/pm if needed.
8. Temperature: the processing temperature in Celsius as a number. If given in Fahrenheit, convert: C = (F - 32) x 5/9.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop or change digits when removing commas.
- Do not change the capitalization of names or ids.
- Do not put the batch id inside the product name.
- Do not invent a value that is not in the input.

## Examples

### Example 1
Input:
Batch RB-0412 | Almond Blend (roasted nuts) | Roaster 2 | 233,500 g processed | 48 trays | 06:15 to 09:40 | 182 C
Output:
{"batch_id": "RB-0412", "product_name": "Almond Blend", "product_type": "roasted", "line": "Roaster 2", "weight_kg": 233.5, "units_processed": 48, "start_time": "06:15", "end_time": "09:40", "temperature_c": 182}

### Example 2
Input:
Batch BK-7731 | Country Rye Loaf | Oven 3 | 310 kg | 62 loaves | 21:00 to 23:30 | 205 C
Output:
{"batch_id": "BK-7731", "product_name": "Country Rye Loaf", "product_type": "baked", "line": "Oven 3", "weight_kg": 310, "units_processed": 62, "start_time": "21:00", "end_time": "23:30", "temperature_c": 205}
