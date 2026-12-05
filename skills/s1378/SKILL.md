---
name: s1378
description: Calculate material requirements or yields from a batch formula, yield percent and feed ratio.
---

# Calculate Material Requirements or Yields (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"batch_id": "<batch id exactly as in input>", "calc_type": "requirement" or "yield", "value_kg": <number, 2 decimals>}

## Steps

1. Read the batch id exactly as written, character for character, including capitalization.
2. Decide calc_type: "requirement" if the input asks for a required amount or the feed needed; "yield" if it asks for the expected or resulting yield.
3. Read target_quantity_kg, yield_percent (the number before the percent sign), and feed_ratio (kg feed per kg product).
4. Compute the feed requirement: target_quantity_kg * feed_ratio / (yield_percent / 100).
5. For a yield calculation, compute: target_quantity_kg * (yield_percent / 100).
6. Round value_kg to 2 decimal places.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not convert the percent to a fraction twice.
- Do not drop digits when reading numbers with thousands separators: 233,000 is 233000.
- Do not change the batch id's capitalization.

## Examples

### Example 1
Input: Batch B-2041 for Quillon Ester needs 500 kg target. Yield is 80 percent. Feed is Harrow Acid at ratio 1.25 kg per kg product. Asked for the material required.
Output:
{"batch_id": "B-2041", "calc_type": "requirement", "value_kg": 781.25}

### Example 2
Input: Batch C-907 targets 1200 kg. Yield is 92.5 percent. Asked for the expected yield in kg.
Output:
{"batch_id": "C-907", "calc_type": "yield", "value_kg": 1110.0}
