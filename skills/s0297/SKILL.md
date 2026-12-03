---
name: s0297
description: Write a user-facing notice about a web application problem, resolution, or change, using only facts from the incident record.
---

# Inform Web Site Users (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else (no fences, no prose):

{"notice_type": ..., "site": ..., "feature": ..., "status": ..., "effective_date": ..., "user_action": ..., "message": ...}

## Steps

1. Read the incident record. Find the site name, the feature name, the effective date, and the one-sentence summary.
2. Copy the site name and feature name character for character, keeping the original capitalization.
3. Choose notice_type: `problem` if the record reports an outage or error, `resolution` if it reports a fix or restoration, `change` if it reports a release or update.
4. Choose status from the record's status word: investigating, identified, resolved, scheduled, or deployed.
5. Write effective_date as YYYY-MM-DD.
6. Choose user_action from the record. If the record says no action is needed, use `none`.
7. Copy the one-sentence summary as message.
8. Check the JSON: all seven keys present, no extra keys, strings quoted.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of site or feature names.
- Do not invent a date, status or action that the record does not state.
- Do not add keys beyond the seven listed.

## Examples

### Example 1
Input: Incident record: Harbor Supply Portal, Order Tracking. Status: identified. Effective 2026-04-02. Problem: order status pages return errors. User action: retry later.
Output:
{"notice_type": "problem", "site": "Harbor Supply Portal", "feature": "Order Tracking", "status": "identified", "effective_date": "2026-04-02", "user_action": "retry later", "message": "Order status pages return errors."}

### Example 2
Input: Change record: Quillon Customer Hub, Invoice Download. Status: deployed. Effective 2026-05-10. Update: PDF invoices now use a new layout. No action needed.
Output:
{"notice_type": "change", "site": "Quillon Customer Hub", "feature": "Invoice Download", "status": "deployed", "effective_date": "2026-05-10", "user_action": "none", "message": "PDF invoices now use a new layout."}
