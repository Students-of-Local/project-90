---
name: s0116
description: Compute an adjusted policy value for a substandard risk and list applicable endorsements.
---

# Underwriting Value Adjustment (s0116)

## Output Format

Return only one JSON object with exactly these keys:

{"adjusted_value": <number>, "endorsements": [<string>, ...]}

No markdown fences. No extra prose.

## Steps

1. Read the base premium (a number of dollars).
2. Read the risk class: "standard" or "substandard".
3. If the class is standard, the adjusted value equals the base premium.
4. If the class is substandard, read the surcharge percent and compute adjusted_value = base_premium * (1 - surcharge_percent / 100).
5. Round adjusted_value to two decimals.
6. Copy the endorsement names exactly as written, in the order given.
7. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond adjusted_value and endorsements.
- Do not change endorsement wording.
- Do not apply the surcharge to a standard risk.

## Examples

### Example 1
Input: Base premium 1000 dollars, substandard risk, surcharge 20 percent, endorsements: flood rider.
Output:
{"adjusted_value": 800.0, "endorsements": ["flood rider"]}

### Example 2
Input: Base premium 500 dollars, standard risk, no surcharge, endorsements: none.
Output:
{"adjusted_value": 500.0, "endorsements": []}
