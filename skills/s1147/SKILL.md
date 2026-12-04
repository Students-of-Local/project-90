---
name: s1147
description: Decide patron check cashing and credit card advance requests against cage limits and emit the posted record as JSON.
---

# Cash Checks and Credit Card Advances (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object, no fences, no prose:

{"patron": "<patron name>", "transaction_type": "check_cash" or "card_advance", "disposition": "approved" or "declined" or "referred", "amount_usd": <number>, "fee_usd": <number>, "net_cash_usd": <number>, "reason": "<reason enum>"}

Keep the patron name exactly as written, capitalization included.

## Steps

1. Read the request: patron name, transaction type, requested amount, fee rate, single limit, daily remaining, ID status, chargeback flag.
2. Decide the reason in this order (first match wins):
   - ID not verified -> reason failed_id_check, disposition referred.
   - Chargeback flag yes -> reason chargeback_flag, disposition referred.
   - Requested amount greater than single limit -> reason over_single_limit, disposition declined.
   - Requested amount greater than daily remaining -> reason over_daily_limit, disposition declined.
   - Otherwise -> reason within_limit, disposition approved.
3. Fee: check_cash has fee 0. card_advance fee = requested * fee_rate_pct / 100, rounded to 2 decimals.
4. amount_usd = requested amount. net_cash_usd = amount_usd - fee_usd if approved, else 0.
5. Write numbers as plain numbers (no commas, no $).

## Traps

- Do not wrap output in fences.
- Do not treat a request equal to the limit as over it: over means strictly greater.
- A declined or referred request has net_cash_usd 0.
- Keep every digit when reading numbers like 4,200 -> 4200.

## Examples

Input: Patron Dana Whitfield requests check cashing of 4,200 dollars; single limit 5000; daily remaining 9000; ID verified; no chargeback.
Output: {"patron": "Dana Whitfield", "transaction_type": "check_cash", "disposition": "approved", "amount_usd": 4200, "fee_usd": 0, "net_cash_usd": 4200, "reason": "within_limit"}

Input: Marcus Oyelaran requests a card advance of 2500 at fee rate 4.5%; single limit 3000; daily remaining 1000; ID verified; no chargeback.
Output: {"patron": "Marcus Oyelaran", "transaction_type": "card_advance", "disposition": "declined", "amount_usd": 2500, "fee_usd": 0, "net_cash_usd": 0, "reason": "over_daily_limit"}
