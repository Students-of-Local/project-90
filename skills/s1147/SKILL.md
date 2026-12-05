---
name: s1147
description: Decide patron check cashing and credit card advance requests against cage limits and emit the posted record as JSON.
---

# Cash Checks and Card Advances

You only COPY facts from the workbook or slip. A script (render.py) does the decision and the arithmetic, so do not calculate anything yourself.

## Output format

Return ONE JSON object, no fences, no prose, with exactly these keys:

{"patron": "...", "transaction_type": "check_cash" or "card_advance", "amount_usd": N, "fee_rate_pct": N, "single_limit_usd": N, "daily_remaining_usd": N, "id_verified": "yes" or "no", "chargeback_flag": "yes" or "no", "disposition": "approved", "fee_usd": 0, "net_cash_usd": 0, "reason": "within_limit"}

The last four keys (disposition, fee_usd, net_cash_usd, reason) are recomputed by the script: always write exactly the placeholder values shown above for them, even when the request looks like it should be declined or referred. The other keys come from the input.

## How to fill each key

- patron: the person's name only, copied character for character with original capitalization. Drop the member number: `Lucia Navarro #95083` becomes `Lucia Navarro`. On a slip the name may start the first line before ` - REQUEST SLIP`.
- transaction_type: "check cashing" / "cash check" -> check_cash. "card advance" / "credit advance" -> card_advance.
- amount_usd: the requested / face amount of THIS request (the Req. amt, Face amount, Amount requested, Requested column). Plain number: `3,250 USD` -> 3250, `$1,000` -> 1000. Keep every digit: each comma stands for three more digits (`10,950` -> 10950, `233,000` -> 233000).
- fee_rate_pct: the fee / advance fee / service fee rate on the policy part, as a number without the % sign: `3.5 percent` -> 3.5, `0%` -> 0, `6 percent` -> 6.
- single_limit_usd: the per-transaction cap. It is called Max per transaction, Per-ticket limit, single ticket ceiling, single-transaction limit, Single transaction maximum, or "a maximum of N USD per transaction". Do NOT use the hold hours.
- daily_remaining_usd: what is LEFT of the patron's daily limit. It is called Daily limit left, Daily remaining, Rem. daily limit, remaining daily allowance, or "left under today's daily ceiling". It is on the register part, not the policy part.
- id_verified: find the ID words in the cashier / supervisor note and read them carefully.
  - "no" if the note says `ID not verified`, `not verified`, or `no id`. The word "not" makes it "no"; `ID not verified` is NOT verified.
  - "yes" only if the note says exactly `ID verified` or `id ok` (with no "not" before verified).
- chargeback_flag: "yes" only if the text says `chargeback flag` or `chargeback on file`; "no" if it says `no chargeback` (also in `Risk flag: no chargeback`).

The ID words and the chargeback words are two separate facts, often in the same sentence: `ID not verified. Risk flag: no chargeback.` gives id_verified "no" and chargeback_flag "no".

Tables may list their columns in any order: match each value to its column heading, row by row. The Hold hours, Last visit date, Member no., Ticket no. and Window are never amounts.

## Example 1

Input:
```
Harbor Supply Co cage workbook excerpt | 2025-06-01 | shift 1
POLICY TAB
| Fee | Hold | Max per transaction | Effective |
| 4.5 percent | 24 hrs | $3,000 | 2025-06-01 |
REGISTER TAB
| Account flags | Daily limit left | Member no. | Cage supervisor note |
| no chargeback | 1,000 | 41207 | id ok |
REQUESTS TAB
| Window | Txn type | Patron | Req. amt | Ticket |
| 4 | card advance | Marcus Oyelaran #41207 | 2,500 USD | T000001 |
```

Output:
{"patron": "Marcus Oyelaran", "transaction_type": "card_advance", "amount_usd": 2500, "fee_rate_pct": 4.5, "single_limit_usd": 3000, "daily_remaining_usd": 1000, "id_verified": "yes", "chargeback_flag": "no", "disposition": "approved", "fee_usd": 0, "net_cash_usd": 0, "reason": "within_limit"}

## Example 2 (slip format, ID not verified)

Input:
```
Omar Delacroix - REQUEST SLIP T100234
member no. 55120 | window 3 | 14:05 | 2025-04-02
Txn type: check cashing
Face amount: 2,200 USD | Instrument: payroll check

=== CAGE POLICY SHEET - Lakeside Casino ===
Policy: a maximum of 5000 USD per transaction; cash-advance fee 0 percent; effective 2025-04-02; 24-hour hold on uncleared items.

=== PATRON REGISTER ===
Member no. 55120 | tier Gold | last visit 2025-03-30 | $900 left under today's daily ceiling

=== CASHIER NOTES ===
RK, drawer 2: Cashier note: ID not verified. Risk flag: no chargeback.
```

Output:
{"patron": "Omar Delacroix", "transaction_type": "check_cash", "amount_usd": 2200, "fee_rate_pct": 0, "single_limit_usd": 5000, "daily_remaining_usd": 900, "id_verified": "no", "chargeback_flag": "no", "disposition": "approved", "fee_usd": 0, "net_cash_usd": 0, "reason": "within_limit"}

(The last four values stay as placeholders; the script turns this into a referral.)

## Traps

- No fences, no extra text.
- Never put `#12345` in patron.
- `ID not verified` -> id_verified "no". Do not answer "yes" out of habit or because the example shows "yes".
- Do not decide the outcome yourself and do not change the four placeholder values.
- If the script replies with a FIX line, correct the named key and answer again.
