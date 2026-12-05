---
name: s1483
description: Compute total cargo load weight per aircraft compartment from a manifest and limit chart, and flag whether each is within its limit.
---

# Aircraft Compartment Load Weights (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"aircraft": "<aircraft name>", "compartments": [{"name": "<compartment name>", "total_kg": <number>, "status": "within_limit" or "over_limit"}]}

## Steps

1. Copy the aircraft name exactly as written, with its original capitalization.
2. For each compartment, in the order it appears on the chart:
   a. Copy the compartment name exactly, with original capitalization.
   b. Find every piece weight assigned to that compartment on the manifest.
   c. Add all piece weights to get total_kg. Keep decimals as written.
   d. Find the compartment's limit on the chart.
   e. Set status to "over_limit" only if total_kg is strictly greater than the limit. If total_kg equals the limit, status is "within_limit".
3. Do not round. Do not convert units.
4. When a weight has a thousands separator, remove the commas but keep every digit: `2,500.5` becomes `2500.5`.

## Traps (Do Not Do These)

- Do not mark a compartment over_limit when it is exactly at its limit.
- Do not drop pieces because the weight looks small.
- Do not change the case of names.
- Do not output any key not listed in the format.

## Examples

### Example 1
Input:
Aircraft: Harbor Freighter 300
Chart: Compartment A1 limit 4500 kg; Compartment B2 limit 3000 kg
Manifest: A1 pieces 1200, 850.5, 600. B2 piece 2999.9.

Output:
{"aircraft": "Harbor Freighter 300", "compartments": [{"name": "Compartment A1", "total_kg": 2650.5, "status": "within_limit"}, {"name": "Compartment B2", "total_kg": 2999.9, "status": "within_limit"}]}

### Example 2
Input:
Aircraft: Coastal Lifter 45
Chart: Hold 1 limit 3,200 kg
Manifest: Hold 1 pieces 1,800, 1,500.

Output:
{"aircraft": "Coastal Lifter 45", "compartments": [{"name": "Hold 1", "total_kg": 3300, "status": "over_limit"}]}
