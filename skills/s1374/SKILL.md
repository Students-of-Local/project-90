---
name: s1374
description: Apply size alterations to prepress text blocks and report final size and position for each block.
---

# Prepress Text Block Make-up (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, no markdown fences, no prose:

{"job_name": "<job name>", "blocks": [{"block_id": "<id>", "x_pt": <number>, "y_pt": <number>, "final_size_pt": <number>}]}

## Steps

1. Copy the job name exactly, with its original capitalization.
2. For each text block, in input order, copy block_id exactly.
3. Copy x_pt and y_pt as numbers.
4. Compute final_size_pt from start_size_pt and the action:
   - none: final = start.
   - increase: final = start + action value.
   - decrease: final = start - action value.
   - set: final = action value.
5. Write numbers without units and without thousands separators.
6. Keep every block, in input order.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add fields not in the output skeleton.
- Do not round sizes unless the input asks for it.
- Do not change the capitalization of the job name or block identifiers.

## Examples

### Example 1
Input:
Job: Harbor Supply Catalog. Page 612 by 792 pt.
Block TXT-07 at x 36, y 72, starts at 10 pt, increase by 2 pt.
Block TXT-08 at x 300, y 72, starts at 12 pt, set to 9 pt.

Output:
{"job_name": "Harbor Supply Catalog", "blocks": [{"block_id": "TXT-07", "x_pt": 36, "y_pt": 72, "final_size_pt": 12}, {"block_id": "TXT-08", "x_pt": 300, "y_pt": 72, "final_size_pt": 9}]}
