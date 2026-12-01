---
name: s0158
description: Maintain a logistics record as a normalized JSON entry following corporate record policy.
---

# Maintain Logistics Records (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order:
{"record_id": "...", "shipment_ref": "...", "event_date": "YYYY-MM-DD", "status": "...", "quantity": 0, "notes": "..."}

No markdown fences. No extra keys. No prose before or after.

## Steps

1. Copy record_id exactly as written in the input.
2. Copy shipment_ref exactly as written.
3. Write event_date as YYYY-MM-DD.
4. Set status to one of: received, stored, dispatched, delivered. Use the cue word in the input (received/arrived at dock -> received; stored/put away -> stored; dispatched/left depot -> dispatched; delivered/handed over -> delivered).
5. quantity is an integer with no units or commas.
6. Copy notes exactly as written.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys.
- Do not write quantity as a string.
- Do not change the case or wording of record_id, shipment_ref or notes.

## Examples

### Example 1
Input: Record REC-0412, shipment SHP-77310, on 2026-03-04 pallets were stored; quantity 36; note: Pallets placed in bay C2.
Output:
{"record_id": "REC-0412", "shipment_ref": "SHP-77310", "event_date": "2026-03-04", "status": "stored", "quantity": 36, "notes": "Pallets placed in bay C2"}
