---
name: s1378
description: Compute material requirements and yield for a chemical batch from a formula and a target size.
---

# Material Requirements and Yield (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"batch_id": "<batch id copied exactly>", "requirements": [{"name": "<ingredient name copied exactly>", "quantity": <number>}], "yield_percent": <number>}

## Steps

1. Copy the batch id exactly as written, with its original capitalization and prefix.
2. For each ingredient in the formula, copy its name exactly as written, with its original capitalization.
3. Requirement quantity = quantity_per_unit multiplied by target_units. Keep full precision.
4. Yield percent = measured_output divided by target_units, multiplied by 100. If measured_output is 0 or missing, set yield_percent to 0.
5. Round every number to 2 decimal places.
6. Check the JSON before answering: keys and types match the skeleton.

## Traps (Do Not Do These)

- Do not change the batch id or ingredient names, even the capitalization.
- Do not write a number as a string.
- Do not divide by quantity_per_unit; multiply.
- Do not put a % sign in yield_percent; it is a plain number.

## Examples

### Example 1
Input: Batch `B-2041` targets 500 units. Ingredients: Sodium Carbonate 0.4 per unit, Glycerin Base 1.25 per unit. Measured output 470.
Output:
{"batch_id": "B-2041", "requirements": [{"name": "Sodium Carbonate", "quantity": 200.0}, {"name": "Glycerin Base", "quantity": 625.0}], "yield_percent": 94.0}

### Example 2
Input: Batch `CH-77` targets 120 units. Ingredients: Harbor Supply Co Salt 2.5 per unit. Measured output 0.
Output:
{"batch_id": "CH-77", "requirements": [{"name": "Harbor Supply Co Salt", "quantity": 300.0}], "yield_percent": 0.0}
