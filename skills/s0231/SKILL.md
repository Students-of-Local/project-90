---
name: s0231
description: Verify that a property record matches its legal description or certification and report discrepancies.
---

# Verify Property Against Legal Description (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"matches": "yes" or "no", "parcel_id": "<parcel id copied exactly>", "discrepancies": [ ... ]}

No markdown fences. No extra prose.

## Steps

1. Copy the parcel id exactly as written, keeping its original capitalization.
2. Compare the lot numbers in the record and in the certification. If they differ, add "lot_mismatch".
3. Compare the block values. If they differ, add "block_mismatch".
4. Compare the acreage values as numbers. If they differ, add "acreage_mismatch".
5. If there are no discrepancies, set discrepancies to ["none"].
6. Set matches to "yes" only when discrepancies is ["none"]; otherwise set matches to "no".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent a discrepancy that the input does not show.
- Keep every digit of a number. Do not drop digits when reading acreage.
- A lot value of "12" and "12A" are different; report lot_mismatch.

## Examples

### Example 1
Input: record lot 12, certification lot 12, block B and B, acres 0.52 and 0.52, parcel P-4471.
Output:
{"matches": "yes", "parcel_id": "P-4471", "discrepancies": ["none"]}

### Example 2
Input: record lot 7, certification lot 8, block C and C, acres 1.10 and 1.10, parcel P-9023.
Output:
{"matches": "no", "parcel_id": "P-9023", "discrepancies": ["lot_mismatch"]}
