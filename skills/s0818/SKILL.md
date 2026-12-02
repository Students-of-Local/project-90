---
name: s0818
description: Summarize a veterinary clinic's administrative records (appointments, payments, budget, reconciliation) as a fixed JSON object.
---

# Veterinary Clinic Administrative Summary (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else:

{"clinic": "<clinic name>", "scheduled_appointments": <integer>, "payments_total": <number>, "budget_remaining": <number>, "reconciliation": "reconciled" or "mismatch"}

No markdown fences. No prose.

## Steps

1. Copy the clinic name exactly as written in the header.
2. Count appointment lines whose status is booked (confirmed or booked). Do not count cancelled ones.
3. Add all payment amounts. payments_total is that sum.
4. budget_remaining = budget allocated minus budget spent.
5. If payments_total equals the stated ledger total, reconciliation is "reconciled"; otherwise "mismatch".
6. Check the object has exactly the five keys before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not count cancelled appointments.
- Do not add keys that are not in the output format.
- Do not round money to whole numbers.

## Examples

### Example 1
Input: clinic Harbor Animal Clinic; appointments booked, booked, cancelled; payments 120.5, 80.0, 45.25; budget allocated 2000.0 spent 1450.75; ledger total stated 245.75.
Output:
{"clinic": "Harbor Animal Clinic", "scheduled_appointments": 2, "payments_total": 245.75, "budget_remaining": 549.25, "reconciliation": "reconciled"}
