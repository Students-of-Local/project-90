---
name: s0116
description: Decrease policy value for a substandard insurance risk and specify applicable endorsements or rating, returning one JSON object.
---

# Underwriting: Substandard Risk Value and Endorsements (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no markdown fences, no prose:

{"risk_id": "<string>", "classification": "substandard", "value_factor": <number>, "adjusted_value": <number>, "endorsements": ["<string>", ...], "rating_decision": "<string>"}

## Steps

1. Read the risk id, the base policy value, and the reference table in the input.
2. Confirm the risk is substandard. If not, set classification to the stated class.
3. Look up value_factor from the reference table for the stated substandard tier. Use the table value exactly.
4. adjusted_value = base_value * value_factor. Round to 2 decimal places.
5. Select endorsements: include every endorsement whose trigger condition matches the risk. List them in the order they appear in the reference table.
6. rating_decision: copy the rating rule text from the reference table that matches the tier.
7. Check that all six keys are present and types are correct before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not write value_factor as a percentage; use the decimal from the table.
- Do not invent endorsements not listed in the reference table.
- Do not put numbers in quotes.

## Examples

### Example 1
Input: risk_id R-101; base_value 50000; tier substandard-B factor 0.70; endorsements: E-17 if prior loss exists (prior loss: yes), E-22 if high hazard (no).
Output: {"risk_id": "R-101", "classification": "substandard", "value_factor": 0.70, "adjusted_value": 35000.00, "endorsements": ["E-17"], "rating_decision": "Apply substandard-B rating"}
