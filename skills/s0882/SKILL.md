---
name: s0882
description: Read a game-warden counter application packet and return a JSON issuing record (decision, document type, fee, change, expiration date) for a fishing license, small game license or deer permit.
---

# Issue Licenses and Permits (Project 90, <= 3B Tier)

The packet may be a form, a clerk note or a short list. Lines can be in any order. Read all of it.

## Output Format

Reply with ONE JSON object. No ``` fences, no other words. Exactly these 7 keys:

{"holder_name": "...", "document_number": "...", "document_type": "...", "decision": "...", "fee_due": 0.00, "change_due": 0.00, "expiration_date": "YYYY-MM-DD"}

- holder_name: applicant name copied character for character (keep capitals, e.g. `Harbor Supply Co` style names stay as written).
- document_number: the serial of the next blank form, copied exactly (e.g. `WL-004821`). Copy it even when nothing is issued.
- fee_due and change_due: numbers with two decimals, no $ sign, no quotes.

## Steps (do in order)

1. Find these facts in the packet: name, form serial, application date, age, months lived in state, which document (fishing / small game / deer permit), term (annual or 3-day), hunter education card (shown or not), revocation (active or none), money handed over.
2. Residency: lived in state 6 months or more = resident. 5 months or fewer = nonresident.
3. document_type = `resident_` or `nonresident_` + `fishing`, `small_game` or `deer_permit`. Always fill it, even when denied.
4. Fee. Look up the base fee in the table. If resident AND age is 65 or more, cut the base fee in half (senior). Then add 2.00 issuing charge. That sum is the total fee.
5. decision: go down this list; the FIRST line that is true wins.
   1. revocation active -> `deny_revoked`
   2. fishing and age under 16 -> `not_required` (young anglers need no license; nothing is issued)
   3. small game or deer permit and age under 12 -> `deny_age`
   4. small game or deer permit and age under 40 and no hunter education card -> `deny_hunter_ed`
   5. money handed over is LESS than the total fee -> `hold_short_payment` (nothing is issued until full payment)
   6. otherwise -> `issue`
   Fishing never needs a hunter education card; ignore that line for fishing.
6. fee_due: the total fee from step 4 when decision is `issue` or `hold_short_payment`. For every other decision fee_due = 0.00.
7. change_due: if decision is `issue`: money handed over minus total fee. Any other decision: the whole amount handed over goes back, so change_due = money handed over.
8. expiration_date (always fill it, even when denied):
   - annual: December 31 of the application year (`2025-07-14` -> `2025-12-31`).
   - 3-day: application date plus 2 days. Add 2 to the day number; if it passes the end of the month, subtract the month length and go to the next month (Dec 31 + 2 -> Jan 2 next year).
   Month lengths: Jan 31, Feb 28 (29 if year divisible by 4), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.

## Fee table (dollars, base fee before senior cut and before the 2.00 charge)

| document | annual resident | annual nonresident | 3-day resident | 3-day nonresident |
|---|---|---|---|---|
| fishing | 25.00 | 55.00 | 11.50 | 18.50 |
| small_game | 20.00 | 85.00 | 9.00 | 30.00 |
| deer_permit | 35.00 | 210.00 | 17.50 | 75.00 |

## Traps (Do Not Do These)

- `hold_short_payment` is only when the money is less than the total fee. Paying exactly the fee is `issue` with change 0.00.
- `not_required` is only for fishing under 16. `deny_age` is only for hunting under 12. Do not mix them up.
- The senior cut is for residents only. A nonresident aged 70 pays full base fee.
- Hunter education rule applies only under age 40 and only for small game or deer permit.
- Do not invent a new serial number. Do not change the name's capitals.
- Never wrap the answer in ``` fences.
- Remove thousands commas if any, keeping every digit (`1,250` is `1250`).

## Examples

### Example 1
Input: Counter sheet. Applicant: Dana Whitfield. Age 34. Lived in state 48 months. Requests annual fishing license. Hunter ed card: none. No revocation on file. Date 2025-07-14. Next blank form WL-004821. Cash received $30.00.

Work: 48 months -> resident. Fishing annual resident base 25.00, age 34 no cut, + 2.00 = 27.00. No revocation, age ok, 30.00 >= 27.00 -> issue. Change 3.00. Annual -> 2025-12-31.

Output:
{"holder_name": "Dana Whitfield", "document_number": "WL-004821", "document_type": "resident_fishing", "decision": "issue", "fee_due": 27.00, "change_due": 3.00, "expiration_date": "2025-12-31"}

### Example 2
Input: Priya Nandakumar, age 71, 240 months in state, wants a 3-day small game license. No hunter education card. Privileges clear. Date 2026-02-27. Form WL-004822. Tendered 5.00.

Work: resident. Small game 3-day resident base 9.00. Age 71 -> half = 4.50. + 2.00 = 6.50. Age over 40 so no hunter ed needed. 5.00 < 6.50 -> hold_short_payment. fee_due 6.50. Money goes back: change 5.00. Feb 27 + 2 days = Mar 1 (2026 is not a leap year): 2026-03-01.

Output:
{"holder_name": "Priya Nandakumar", "document_number": "WL-004822", "document_type": "resident_small_game", "decision": "hold_short_payment", "fee_due": 6.50, "change_due": 5.00, "expiration_date": "2026-03-01"}

### Example 3
Input: Cole Merriweather, age 27, lived here 2 months, requests annual deer permit. No hunter education card. No active revocation. 2025-10-03. Form WL-004823. Paid 225.00.

Work: 2 months -> nonresident. Deer permit annual nonresident base 210.00 + 2.00 = 212.00 (not used). Age 27 is under 40, hunting, no card -> deny_hunter_ed. fee_due 0.00. Whole 225.00 goes back. Annual -> 2025-12-31.

Output:
{"holder_name": "Cole Merriweather", "document_number": "WL-004823", "document_type": "nonresident_deer_permit", "decision": "deny_hunter_ed", "fee_due": 0.00, "change_due": 225.00, "expiration_date": "2025-12-31"}
