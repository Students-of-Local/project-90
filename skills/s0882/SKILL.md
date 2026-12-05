---
name: s0882
description: Read a game-warden counter application packet and extract the facts; a script computes the issuing record (decision, document type, fee, change, expiration date) for a fishing license, small game license or deer permit.
---

# Issue Licenses and Permits

The packet may be a form, a table, a clerk note or a short list. Lines can be in any order. Read all of it.
You do NOT compute fees, decisions or dates. You only copy the facts below. A script does the rest.

## Output Format

Reply with ONE JSON object. No ``` fences, no other words. Exactly these 10 keys:

{"holder_name": "...", "document_number": "...", "application_date": "YYYY-MM-DD", "age_years": 0, "residence_months": 0, "license_kind": "...", "term": "...", "hunter_ed_card": "...", "revocation_status": "...", "amount_tendered": 0.00}

## How to fill each key

- holder_name: the applicant name copied character for character, with the original capitals (`EMEKA BELLWEATHER` stays all capitals, `Lyle Van Der Meer` stays as written, `Harbor Supply Co` style names too). No titles.
- document_number: the serial of the next blank form / blank form no. / book serial, copied exactly (e.g. `WL-004821`). Not the receipt number (R-...) and not the query number (Q-...).
- application_date: the date the application was taken, as YYYY-MM-DD.
- age_years: the applicant age in years, a whole number (not the months in state).
- residence_months: months lived in the state ("Residency (mos)", "Mo. resident", "In state"), a whole number.
- license_kind, exactly one of:
  - `fishing` for fishing license, angling license, freshwater fishing
  - `small_game` for small game license, small-game hunting, small game hunting
  - `deer_permit` for deer permit, deer hunting permit, antlered deer permit
- term, exactly one of:
  - `annual` for annual, full year, calendar year
  - `three_day` for 3-day, three-day, short-term 3 day
- hunter_ed_card:
  - `yes` for "hunter education card shown", "hunter ed card presented", "hunter ed: yes"
  - `no` for "no hunter education card", "hunter ed card not shown", "hunter ed: none"
- revocation_status:
  - `clear` for "no revocation on file", "privileges clear", "no active revocation"
  - `revoked` for "revocation active", "privileges revoked", "active revocation on file"
- amount_tendered: the money handed over (Amt tendered, Paid at counter, cash gave), as a plain number: no $ sign, no quotes, no thousands comma. Keep every digit: `1,250.00` becomes `1250.00`, `233,000` becomes `233000`.

## Tips

- In a table, match each value to its column header; columns are in a different order each time.
- Do not guess: "hunter ed: yes" is `yes` even when the age is low or the permit is a deer permit.
- Do not add keys such as decision, fee_due or expiration_date. Only the 10 keys above.
- If the reply is rejected, a line starting with `FIX:` says what to change. Fix it and answer again.

## Examples

### Example 1
Input: Counter sheet. Applicant: Dana Whitfield. Age 34. Lived in state 48 months. Requests annual fishing license. Hunter ed card: none. No revocation on file. Date 2025-07-14. Next blank form WL-004821. Cash received $30.00.

Output:
{"holder_name": "Dana Whitfield", "document_number": "WL-004821", "application_date": "2025-07-14", "age_years": 34, "residence_months": 48, "license_kind": "fishing", "term": "annual", "hunter_ed_card": "no", "revocation_status": "clear", "amount_tendered": 30.00}

### Example 2
Input: LICENSING DATABASE CHECK Result: privileges clear. Card review: hunter ed card presented. APPLICATION SLIP (counter 4) Applicant: Harbor Supply Co. Taken: 2026-02-27. Requested: deer permit, term full year. Age: 31 | In state: 3 months. PAYMENT RECEIPT R-27555 Amt tendered $225.00. FORM BOOK LOG Next blank form: HF-004317

Output:
{"holder_name": "Harbor Supply Co", "document_number": "HF-004317", "application_date": "2026-02-27", "age_years": 31, "residence_months": 3, "license_kind": "deer_permit", "term": "annual", "hunter_ed_card": "yes", "revocation_status": "clear", "amount_tendered": 225.00}

### Example 3
Input: Walk-in, 2025-07-05, counter 1. Name on form: EMEKA BELLWEATHER. Wants freshwater fishing; term short-term 3 day. Reports 96 months in state; stated age 28. Records check: active revocation on file. Card check: hunter education card shown. Money: $30 tendered. Blank form to be used: LC-004119.

Output:
{"holder_name": "EMEKA BELLWEATHER", "document_number": "LC-004119", "application_date": "2025-07-05", "age_years": 28, "residence_months": 96, "license_kind": "fishing", "term": "three_day", "hunter_ed_card": "yes", "revocation_status": "revoked", "amount_tendered": 30.00}
