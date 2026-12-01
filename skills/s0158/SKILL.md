---
name: s0158
description: Maintain a logistics record under corporate policy and return a JSON summary with zero failures.
---

# Logistics Record Maintenance (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys and no others:

{"record_id": "<string>", "status": "on_time" | "late" | "pending", "quantity": <integer>, "policy_compliant": true | false}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy the record identifier exactly as written in the input into record_id.
2. Find the delivery status. Map it: "on or before" or "on time" -> on_time; "after the deadline" or "late" -> late; "not yet" or "pending" -> pending.
3. Copy the units recorded into quantity as an integer.
4. Find the policy limit. Set policy_compliant to true if quantity is less than or equal to the limit, otherwise false.
5. Check that the object has exactly the four keys before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the four listed.
- Do not write the boolean as the string "true" or "false".
- Do not write quantity as a string or decimal.
- Do not invent a record identifier.

## Examples

### Example 1
Input: Record REC-204 was delivered on time. 40 units were logged against a policy limit of 50.
Output:
{"record_id": "REC-204", "status": "on_time", "quantity": 40, "policy_compliant": true}

### Example 2
Input: Record REC-377 arrived after the deadline with 60 units logged; the policy limit is 50.
Output:
{"record_id": "REC-377", "status": "late", "quantity": 60, "policy_compliant": false}
