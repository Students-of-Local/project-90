---
name: s1202
description: Summarize shipping/receiving/production lot records into per-lot quantity, quality, material, weight, test result and value, plus totals.
---

# Lot Record Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"site": "<site name>", "lots": [{"lot_id": "...", "quantity": 0, "quality": "grade_a|grade_b|reject", "material": "steel|copper|polymer", "weight_kg": 0.0, "test_result": "pass|fail|pending", "value": 0.0}], "total_quantity": 0, "total_weight_kg": 0.0, "total_value": 0.0}

## Steps

1. Copy the site name exactly, with its original capitalization and suffix (`Harbor Supply Co`).
2. For each lot line, in input order, copy the lot id exactly (`LT-0417`).
3. Quantity: the count of units as a whole number. Remove thousands separators: `1,200` becomes `1200`. Keep every digit.
4. Quality: `grade_a` for Grade A, `grade_b` for Grade B, `reject` for reject.
5. Material: `steel`, `copper` or `polymer`.
6. Weight: the net weight in kg as a number. Remove thousands separators but keep every digit: `850,500` becomes `850500`.
7. Test result: `pass`, `fail` or `pending`. Pending means the test has not finished, even if the word sounds like a pass.
8. Value of the lot = quantity multiplied by unit value. Keep two decimals.
9. Totals: sum quantity, weight_kg and value across all lots.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop a lot, even a rejected or pending one.
- Do not change the capitalization of the site name or lot ids.
- Do not drop digits when removing separators.

## Examples

### Example 1
Input: Site: Harbor Supply Co. LT-0417: 120 units, Grade A, steel, net 850.5 kg, test PASS, unit value $4.25.
Output: {"site": "Harbor Supply Co", "lots": [{"lot_id": "LT-0417", "quantity": 120, "quality": "grade_a", "material": "steel", "weight_kg": 850.5, "test_result": "pass", "value": 510.0}], "total_quantity": 120, "total_weight_kg": 850.5, "total_value": 510.0}
