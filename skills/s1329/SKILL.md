---
name: s1329
description: Record maintenance information (test results, material usage, repairs made) from a valve or control unit work-order packet as a structured record.
---

# Record Maintenance Information (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"unit_id": "...", "service_date": "YYYY-MM-DD", "test_results": [...], "material_usage": [...], "total_material_quantity": 0, "repairs_made": [...]}

No markdown fences. No extra prose.

## Steps

1. Copy the unit identifier exactly, with the original capitalization and punctuation.
2. Convert the service date to YYYY-MM-DD.
3. Test results: for each test, copy the test name exactly. `reading` is the measured number. `result` is "pass" if the reading is less than or equal to the limit, otherwise "fail". Note: "within" here means reading <= limit; do not invent a stricter rule.
4. Material usage: one entry per material line, name copied exactly. Quantity is a whole number. Remove thousands separators but keep every digit: `1,500` becomes `1500`, `233,000` becomes `233000`.
5. `total_material_quantity` is the sum of all material quantities.
6. Repairs made: one entry per repair line, copied exactly, in input order.

## Traps (Do Not Do These)

- Do not change the capitalization of names (keep `Teflon seat ring`, not `teflon seat ring`).
- Do not drop digits when removing commas: each comma stands for three digits.
- Do not wrap output in ``` fences.
- Do not add repairs or materials that are not in the input.
- Do not write the result as "within" or "exceeds"; use only "pass" or "fail".

## Examples

### Example 1
Input:
Unit: VLV-2209-K. Service date 11 Feb 2026.
Seat leakage test: reading 4.5, limit 5.0.
Actuator stroke test: reading 12.0, limit 10.0.
Materials: Teflon seat ring x2; O-ring kit x1,500.
Repairs: Replaced worn seat ring; Recalibrated positioner.
Output:
{"unit_id": "VLV-2209-K", "service_date": "2026-02-11", "test_results": [{"test_name": "Seat leakage test", "reading": 4.5, "result": "pass"}, {"test_name": "Actuator stroke test", "reading": 12.0, "result": "fail"}], "material_usage": [{"material": "Teflon seat ring", "quantity": 2}, {"material": "O-ring kit", "quantity": 1500}], "total_material_quantity": 1502, "repairs_made": [{"repair": "Replaced worn seat ring"}, {"repair": "Recalibrated positioner"}]}
