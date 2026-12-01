---
name: s0158
description: Maintain a logistics record under corporate policy and output normalized JSON with a violations list.
---

# Maintain Logistics Records (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no markdown fences, no prose:

{"record_id": "<string>", "shipment_date": "YYYY-MM-DD", "quantity": <integer>, "origin": "<string>", "destination": "<string>", "policy_compliant": <true|false>, "violations": ["<string>", ...]}

## Steps

1. Copy record_id exactly as written in the input.
2. Convert shipment_date to YYYY-MM-DD. Use the day-month-year order only if the input states it explicitly; otherwise keep the order shown.
3. quantity is an integer. Remove thousands separators. Do not round.
4. origin and destination: trim surrounding spaces, keep the rest of the text as written.
5. Apply each policy rule in the input. For every rule the record breaks, add one short string to violations that names the rule.
6. policy_compliant is true only when violations is empty.
7. Check the skeleton: all seven keys present, no extra keys, types correct.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys not in the skeleton.
- Do not write quantity as a string.
- Do not write policy_compliant as "true" or "false" in quotes.
- Do not invent a violation that no rule states.

## Examples

### Example 1
Input:
Record R-1042, shipped 3 March 2024, quantity 1,250, origin " Riverside DC ", destination North Hub. Policy: quantity must be under 1000 per shipment.
Output:
{"record_id": "R-1042", "shipment_date": "2024-03-03", "quantity": 1250, "origin": "Riverside DC", "destination": "North Hub", "policy_compliant": false, "violations": ["quantity must be under 1000 per shipment"]}

### Example 2
Input:
Record R-2201, shipped 2024-07-15, quantity 480, origin Eastgate, destination Westfield. Policy: quantity must be under 1000 per shipment.
Output:
{"record_id": "R-2201", "shipment_date": "2024-07-15", "quantity": 480, "origin": "Eastgate", "destination": "Westfield", "policy_compliant": true, "violations": []}
