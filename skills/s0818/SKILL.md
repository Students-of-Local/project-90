---
name: s0818
description: Summarize a veterinary clinic's appointment book, client payments and budget into a JSON business record.
---

# Veterinary Clinic Administrative Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences:

{"clinic": "...", "appointments_scheduled": 0, "next_appointment_date": "YYYY-MM-DD", "payments_accepted_total": 0.0, "payment_method": "card", "budget_status": "under", "budget_variance": 0.0}

## Steps

1. Copy the clinic name exactly as written, capitalization included.
2. appointments_scheduled = number of appointment rows whose status is booked (cancelled rows do not count).
3. next_appointment_date = the earliest date among booked appointments.
4. payments_accepted_total = sum of all payment amounts, two decimals.
5. payment_method = the method with the largest total amount paid.
6. budget_variance = budget_actual minus budget_planned (negative means under budget).
7. budget_status: "under" if actual < planned; "within" if actual equals planned; "over" if actual > planned.
8. Remove thousands separators from amounts but keep every digit: 233,000 becomes 233000.

## Traps (Do Not Do These)

- Do not count cancelled appointments.
- "within" holds only when the reading equals the planned budget exactly, not for any small overrun.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input: Clinic Harbor Animal Clinic. Appointments: 2026-03-02 booked, 2026-03-05 cancelled. Payments: 120.50 card, 45.00 cash. Planned budget 5000, actual 4800.
Output: {"clinic": "Harbor Animal Clinic", "appointments_scheduled": 1, "next_appointment_date": "2026-03-02", "payments_accepted_total": 165.5, "payment_method": "card", "budget_status": "under", "budget_variance": -200.0}
