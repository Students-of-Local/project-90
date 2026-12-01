---
name: s0528
description: Turn stated research results into a JSON summary with a table, a finding, and a fact-sheet line.
---

# Research Results Summary (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, with no code fences and no prose:

{"title": "<study title>", "table": [{"group": "control", "measure": "mean", "value": <number>}, {"group": "treatment", "measure": "mean", "value": <number>}, {"group": "control", "measure": "count", "value": <integer>}, {"group": "treatment", "measure": "count", "value": <integer>}], "finding": "<treatment_higher|control_higher|no_difference>", "fact_sheet": "<fact sentence>"}

## Steps

1. Copy the study title exactly.
2. Copy the control mean, the treatment mean, the control count and the treatment count as numbers.
3. Build the four table rows in the order shown above.
4. Set finding to treatment_higher if the treatment mean is larger, control_higher if the control mean is larger, otherwise no_difference.
5. Copy the fact sentence exactly.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write numbers as strings.
- Do not invent values that are not in the input.
- Do not change the study title or fact sentence.

## Examples

### Example 1
Input: Study "Reading Program Pilot". Control mean 61.5 (n=40). Treatment mean 68.25 (n=42). Fact: "Sample sizes were balanced across arms."
Output:
{"title": "Reading Program Pilot", "table": [{"group": "control", "measure": "mean", "value": 61.5}, {"group": "treatment", "measure": "mean", "value": 68.25}, {"group": "control", "measure": "count", "value": 40}, {"group": "treatment", "measure": "count", "value": 42}], "finding": "treatment_higher", "fact_sheet": "Sample sizes were balanced across arms."}
