---
name: s1329
description: Record maintenance information (test results, material usage, repairs made) for a control or valve unit as a structured log entry.
---

# Record Maintenance Information (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, and nothing else:

{"unit_id": "...", "test_results": [...], "materials_used": [...], "total_material_quantity": N, "repairs_made": [...]}

- `unit_id`: copy the unit identifier exactly as written.
- `test_results`: one entry per test, in input order: {"test_name": "...", "reading": number, "status": "pass" or "fail"}.
- `materials_used`: one entry per material, in input order: {"material": "...", "quantity": integer}.
- `total_material_quantity`: the sum of all material quantities (integer).
- `repairs_made`: one entry per repair, in input order: {"repair": "...", "completed": "yes" or "no"}.

No markdown fences. No extra prose.

## Steps

1. Read the test list. For each test, copy the name exactly and copy the reading.
2. Compare the reading with the limit: status is "pass" when reading is less than or equal to the limit, otherwise "fail". Note: "pass" holds even when the reading equals the limit exactly.
3. Read the material list. Copy each material name exactly, keeping its original capitalization. Copy each quantity as a whole number.
4. Sum all material quantities into total_material_quantity.
5. Read the repair list. Copy each repair description exactly. Set completed to "yes" when the input says completed, done or finished; set it to "no" when the input says not completed, pending or deferred.
6. Check: every test, material and repair appears once, in input order.

## Traps (Do Not Do These)

- Do not change capitalization of names. A name like `Gasket set` stays `Gasket set`.
- Do not write quantities with commas. `1,200` becomes `1200`.
- A reading equal to the limit is a pass, not a fail.
- Do not add tests, materials or repairs that are not in the input.

## Example

Input:
Unit CV-4471. Seat leakage reading 2.5, limit 5.0. Gasket set 2 used. Packing ring 4 used. Replaced actuator diaphragm, completed.

Output:
{"unit_id": "CV-4471", "test_results": [{"test_name": "Seat leakage", "reading": 2.5, "status": "pass"}], "materials_used": [{"material": "Gasket set", "quantity": 2}, {"material": "Packing ring", "quantity": 4}], "total_material_quantity": 6, "repairs_made": [{"repair": "Replaced actuator diaphragm", "completed": "yes"}]}
