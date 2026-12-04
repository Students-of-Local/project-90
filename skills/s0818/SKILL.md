---
name: s0818
description: Summarize a veterinary clinic's administrative extract (appointments, client payments, budget) as structured JSON.
---

# Veterinary Practice Administration (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: clinic, appointments, payments_total, payments, budget_remaining, record_count. No markdown fences, no prose.

## Steps

1. Copy the clinic name exactly, with its original capitalization. Example: `Harbor Animal Clinic`.
2. List each appointment: client name, date as YYYY-MM-DD, status (booked, completed, or cancelled). Keep the original capitalization of names.
3. List each payment: client name, amount as a plain number, method (card, cash, check, or invoice).
4. payments_total = sum of all payment amounts.
5. budget_remaining = allocated minus spent.
6. record_count = number of appointments plus number of payments.

## Traps

- Do not wrap output in fences.
- When removing thousands separators, keep every digit: `5,000` becomes `5000`.
- Keep client names with original capitalization (`Dana Whitfield`, not `dana whitfield`).
- A status of `cancelled` is its own value; do not map it to `booked`.

## Example

Input facts: clinic `Harbor Animal Clinic`; one completed appointment for `Dana Whitfield` on 2026-03-02; one card payment of 120.5 from `Dana Whitfield`; budget allocated 5000, spent 3200.75.

Output:
{"clinic":"Harbor Animal Clinic","appointments":[{"client":"Dana Whitfield","date":"2026-03-02","status":"completed"}],"payments_total":120.5,"payments":[{"client":"Dana Whitfield","amount":120.5,"method":"card"}],"budget_remaining":1799.25,"record_count":2}
