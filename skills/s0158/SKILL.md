---
name: s0158
description: Maintain logistics shipment records per corporate policy; output a structured maintenance summary as JSON.
---

# Logistics Record Maintenance (Project 90, <= 3B Tier)

The input is a shipment register packet: a depot name, a policy number of days, and shipment rows.
For each row, decide the maintenance action and total the weights.

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"depot": "<depot>", "records": [{"shipment_id": "<id>", "status": "<status>", "maintenance_action": "<action>"}], "breaches": <integer>, "total_weight_kg": <number>}

## Steps

1. Copy the depot name exactly, including capitalization (example: Quillon Depot).
2. Read the policy days number. Write it as a plain integer, removing any commas.
3. For each row, in input order, copy shipment_id exactly (example: SH-40213).
4. Status rule: status is received if the row says received, delivered or signed for; in_transit if it says in transit, en route or pending; lost if it says lost, not located or claim filed.
5. Action rule:
   - status lost -> open_claim (counts as a breach).
   - status in_transit -> follow_up_transit.
   - status received: compute days = receipt_date minus dispatch_date. If days > policy days -> escalate_policy_breach (counts as a breach). Otherwise -> close_record.
   - none is reserved for rows that need no action; do not use it for the cases above.
6. breaches = number of rows with escalate_policy_breach or open_claim.
7. total_weight_kg = sum of all weights, rounded to 2 decimals. Remove thousands separators from weights: 1,208.25 becomes 1208.25, and keep every digit (233,000 becomes 233000).
8. Copy names character for character, with original capitalization (example: Harbor Supply Co).

## Traps

- Do not wrap output in code fences.
- Do not drop any digit when removing commas.
- In_transit is not a breach even when old.
- Days are calendar days between the two dates.

## Example

Input: Depot Quillon Depot, policy 7 days. Row SH-40213 Harbor Supply Co dispatched 2025-03-01, received 2025-03-05, received, weight 412.5. Row SH-40215 Harbor Supply Co dispatched 2025-02-10, not located, weight 1,208.25.

Output:
{"depot": "Quillon Depot", "records": [{"shipment_id": "SH-40213", "status": "received", "maintenance_action": "close_record"}, {"shipment_id": "SH-40215", "status": "lost", "maintenance_action": "open_claim"}], "breaches": 1, "total_weight_kg": 1620.75}
