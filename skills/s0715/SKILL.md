---
name: s0715
description: Compile athletic scores and records for one event into a ranked JSON record.
---

# Compile Scores and Athletic Records (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"event": "<event name>", "results": [{"rank": <int>, "competitor": "<name>", "score": <number>}]}

## Steps

1. Read the event name from the input.
2. List each competitor with their score as written.
3. Rank by score: lower time is better for races; higher is better for field marks. Use the order given in the input when ties exist.
4. Assign rank 1 to the best, then 2, 3, and so on.
5. Copy names exactly as written.
6. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent competitors or scores.
- Do not change the spelling of a name.
- Do not write score as a string.

## Examples

### Example 1
Input: Event: Regional 100m Final. Ana Ruiz ran 10.52. Bo Lin ran 10.61.
Output: {"event": "Regional 100m Final", "results": [{"rank": 1, "competitor": "Ana Ruiz", "score": 10.52}, {"rank": 2, "competitor": "Bo Lin", "score": 10.61}]}
