---
name: s1363
description: Record production data (weight, amount processed, product type, processing time and temperature) from a food roasting, baking, or drying machine log.
---

# Record Production Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, and nothing else:

{"machine_id": "...", "product_type": "...", "product_name": "...", "weight_kg": 0.0, "amount_processed_units": 0, "processing_minutes": 0, "temperature_c": 0.0}

No markdown fences. No extra prose.

## Steps

1. Read the log. Find the machine identifier, product name, weight, unit count, processing time, and temperature.
2. Copy the machine identifier and product name character for character, keeping original capitalization.
3. Decide product_type: roasted if the log says roast or roasting; baked if it says bake or baking; dried if it says dry, drying, or dehydrate.
4. weight_kg is the net weight in kilograms as a number. If the log gives grams, divide by 1000.
5. amount_processed_units is the count of units as an integer.
6. processing_minutes is the total time in whole minutes. If the log gives hours and minutes, convert: hours times 60 plus minutes.
7. temperature_c is the set temperature in degrees Celsius as a number. If the log gives Fahrenheit, convert: (F - 32) times 5 divided by 9.
8. Check every field before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the seven listed.
- Do not change the capitalization of the machine identifier or product name.
- Do not drop any digit when removing thousands separators: `1,250` becomes `1250`.
- A time of `1 h 05 min` is 65 minutes, not 105.

## Examples

### Example 1
Input:
Line log. Machine RB-7 ran Harbor Blend Coffee, roasting cycle. Net weight 42.5 kg, 18 units processed, cycle time 1 h 05 min, set temperature 215 C.
Output:
{"machine_id": "RB-7", "product_type": "roasted", "product_name": "Harbor Blend Coffee", "weight_kg": 42.5, "amount_processed_units": 18, "processing_minutes": 65, "temperature_c": 215.0}

### Example 2
Input:
Drying run on OV-3. Product: Quillon Apricot Slices. Weight 1,250 g of product, 240 trays processed, drying time 4 hours, temperature 140 F.
Output:
{"machine_id": "OV-3", "product_type": "dried", "product_name": "Quillon Apricot Slices", "weight_kg": 1.25, "amount_processed_units": 240, "processing_minutes": 240, "temperature_c": 60.0}
