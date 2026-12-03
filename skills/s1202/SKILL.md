---
name: s1202
description: Document quantity, quality, type, weight, test result data and value of materials in shipping, receiving and production records.
---

# Shipping and Receiving Recordkeeping (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text:

{"record_id": "...", "material": "...", "quantity_units": 0, "net_weight_kg": 0.0, "quality_grade": "A|B|C|reject", "test_result": "pass|fail|not tested", "total_value": 0.0, "value_currency": "USD|EUR|GBP"}

Do not wrap the output in code fences.

## Steps

1. Find the record identifier and copy it exactly, with its original capitalization.
2. Find the material name and copy it exactly, with its original capitalization. Do not add the item code.
3. Find the number of units. Write it as a whole number.
4. Find the net weight in kilograms. Keep the number as written.
5. Find the quality grade. Use the enum value whose cue appears (grade A, grade B, grade C, or rejected/reject).
6. Find the test result. Use pass, fail, or not tested.
7. Find the unit value and its currency. Map the symbol or code to USD, EUR or GBP.
8. Compute total_value = quantity_units * unit_value. Round to two decimals.
9. Write the JSON object.

## Traps (Do Not Do These)

- Do not change the capitalization of the record identifier or material name.
- Do not remove digits when reading numbers with thousands separators: `1,250` becomes `1250`.
- Do not wrap output in code fences.
- Do not invent a grade or test result that the record does not state.

## Examples

### Example 1
Input:
Receiving log. Record RX-40917: Copper wire spool, 12 units, net weight 348.5 kg. Grade A. Test passed. Unit value $41.25.
Output:
{"record_id": "RX-40917", "material": "Copper wire spool", "quantity_units": 12, "net_weight_kg": 348.5, "quality_grade": "A", "test_result": "pass", "total_value": 495.0, "value_currency": "USD"}

### Example 2
Input:
Production entry Harbor Supply Co batch RX-10233: Steel bracket, 1,200 units, net weight 905 kg. Grade C. Not tested. Unit value 2.10 EUR.
Output:
{"record_id": "RX-10233", "material": "Steel bracket", "quantity_units": 1200, "net_weight_kg": 905.0, "quality_grade": "C", "test_result": "not tested", "total_value": 2520.0, "value_currency": "EUR"}
