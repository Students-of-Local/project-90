---
name: s0818
description: Turn a veterinary practice admin note into a JSON record of the scheduling, payment, budgeting, or records action.
---

# Veterinary Admin Action Record (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"action": "<action>", "client": "<client>", "amount": <number>}

- action: one of schedule_appointment, accept_payment, budget_entry, maintain_record
- client: the client name exactly as written
- amount: the dollar amount as a number; use 0 if none is stated

## Steps

1. Find the action cue: "schedule"/"appointment" -> schedule_appointment; "payment"/"paid" -> accept_payment; "budget" -> budget_entry; "record" -> maintain_record.
2. Copy the client name exactly.
3. Copy the dollar amount as a plain number (no $ sign, no commas).
4. Emit the JSON object.

## Traps

- Do not wrap output in code fences.
- Do not add keys beyond action, client, amount.
- Amount must be a number, not a string.

## Examples

Input: Jordan Vale paid $85.50 for the dental visit.
Output: {"action": "accept_payment", "client": "Jordan Vale", "amount": 85.5}

Input: Please schedule a checkup for Priya Nair next Tuesday.
Output: {"action": "schedule_appointment", "client": "Priya Nair", "amount": 0}
