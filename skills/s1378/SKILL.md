---
name: s1378
description: Calculate material requirements or yields from a batch formula, process loss, and target output.
---

# Material Requirements and Yield (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no markdown fences, no prose:

{"product": "<product name copied exactly>", "charged_kg": <number>, "ingredients": [{"name": "<ingredient name copied exactly>", "required_kg": <number>}]}

## Steps

1. Copy the batch name exactly, with original capitalization, into `product`.
2. Read the target output in kilograms. Remove thousands separators but keep every digit.
3. Read the process loss percent and its basis.
   - If the basis is `charged`, the loss is taken on charged material: charged_kg = target / (1 - loss/100).
   - If the basis is `finished`, the loss is taken on finished output: charged_kg = target * (1 + loss/100).
4. For each ingredient, required_kg = charged_kg * (percent_of_batch / 100). Keep the ingredient names exactly as written.
5. Round numbers to 4 decimal places. Do not round intermediate values.
6. Check the output against the traps below before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write a loss of 5 percent as 5 when computing; it is 0.05.
- Do not apply a charged-basis loss as target * (1 + loss). Charged basis divides by (1 - loss).
- Do not change ingredient names or the product name, including capitalization.
- Do not drop ingredients or add ingredients that are not in the input.

## Examples

### Example 1
Input: Batch "Solvent Blend A", target 500 kg. Ingredients: Base Resin 60%, Stabilizer 40%. Process loss 5% of charged.
Output:
{"product": "Solvent Blend A", "charged_kg": 526.3158, "ingredients": [{"name": "Base Resin", "required_kg": 315.7895}, {"name": "Stabilizer", "required_kg": 210.5263}]}

### Example 2
Input: Batch "Harbor Supply Co Gel", target 1,200 kg. Ingredients: Polymer 70%, Filler 30%. Process loss 4% of finished.
Output:
{"product": "Harbor Supply Co Gel", "charged_kg": 1248, "ingredients": [{"name": "Polymer", "required_kg": 873.6}, {"name": "Filler", "required_kg": 374.4}]}
