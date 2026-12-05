---
name: s0882
description: Read a wildlife-agency license counter application packet and decide whether to issue the fishing license, hunting license, trapping permit or game transport permit, with fee, valid-through date and form number, as one JSON object.
---

# Issue Licenses, Permits or Other Documentation (Project 90, <= 3B Tier)

You are a game warden at the license counter. The input is an application packet: application form, records check, and the form book. You decide, then fill in one JSON object.

## Output Format

Output ONE JSON object, nothing else. No ``` fences, no comments.

{"holder_name": "<name>", "date_received": "<YYYY-MM-DD>", "form_number": "<number>", "document": "<document>", "decision": "<decision>", "fee_usd": <integer>, "valid_through": ["<YYYY-MM-DD>"]}

- holder_name, date_received, form_number: copy character for character from the packet (keep capital letters, prefix, leading zeros, hyphens).
- form_number is always the NEXT UNUSED number in the form book, even when you deny (then it is simply not used).
- fee_usd is a plain integer (30, not "$30").
- valid_through is a list: ONE date when decision is issue, otherwise an empty list [].

## Steps

1. Copy the applicant name, the date received (YYYY-MM-DD) and the next unused form number.
2. Set document from the request. Use exactly one of:
   - fishing_license_annual = annual fishing license
   - fishing_license_3day = 3-day (short-term) fishing license
   - hunting_license = hunting license
   - trapping_permit = trapping permit
   - game_transport_permit = permit/tag to transport taken game
3. Read age (whole years), residency, hunter education certificate (yes/no), records check.
4. Choose decision. Go down this list; the FIRST rule that matches wins:
   1. Records check says suspended or revoked -> deny_revoked (any document).
   2. Document is a fishing license (annual or 3day) and age is under 16 (15 or less) -> no_license_needed. Nothing is issued. (This is not a refusal for cause; the person simply needs no license.)
   3. Document is hunting_license and age is under 12 (11 or less) -> deny_under_age.
      Document is trapping_permit and age is under 14 (13 or less) -> deny_under_age.
   4. Document is hunting_license or trapping_permit, age is 39 or less, and certificate is no -> deny_no_safety_certificate. (Age 40 or more does not need the certificate.)
   5. Anything else -> issue.
   game_transport_permit only gets rule 1; otherwise it is issue.
5. fee_usd: if decision is not issue, fee_usd is 0. If issue, look up the table:

   | document | resident | nonresident |
   |---|---|---|
   | fishing_license_annual | 25 | 60 |
   | fishing_license_3day | 10 | 20 |
   | hunting_license | 30 | 150 |
   | trapping_permit | 40 | 200 |
   | game_transport_permit | 10 | 10 |

   Special case: fishing_license_annual, resident, age 65 or more -> 10.
   "nonresident" means lives out of state. Only that word (or out-of-state) means nonresident.
6. valid_through (only when issue):
   - fishing_license_annual, hunting_license, trapping_permit: December 31 of the year of date received, e.g. 2025-12-31.
   - fishing_license_3day: date received plus 2 days.
   - game_transport_permit: date received plus 30 days.
   Adding days: new_day = day + N. If new_day is more than the days in that month, subtract the month length, move to the next month (after December go to January of next year). Repeat if still too big.
   Month lengths: Jan 31, Feb 28 (29 in 2028), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.
   Write the date as YYYY-MM-DD with two-digit month and day.
7. Write the JSON object. Re-check: name, date and number copied exactly; fee 0 and [] when not issued.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any explanation.
- Do not put a dollar sign or a decimal in fee_usd.
- Do not give a valid_through date to a denied application.
- Do not apply the certificate rule to fishing licenses or transport permits.
- Do not apply the age-39 certificate rule before the minimum-age rule: check age minimum first.
- Do not change the form number; do not add 1 to it.
- Do not use a decision name that is not in the list: issue, deny_revoked, deny_under_age, deny_no_safety_certificate, no_license_needed.

## Examples

### Example 1 (denied: no certificate)
Input:
LICENSE COUNTER APPLICATION. Applicant: Teodor Vance Ashby, age 34. State resident. Requested: hunting license. Hunter education certificate: none. Records check: clear. Received 2025-09-12. Form book: next unused WD-004417.
Output:
{"holder_name": "Teodor Vance Ashby", "date_received": "2025-09-12", "form_number": "WD-004417", "document": "hunting_license", "decision": "deny_no_safety_certificate", "fee_usd": 0, "valid_through": []}

### Example 2 (issued, 3-day, date arithmetic)
Input:
Applicant: Priya Nandakumar, age 41. Nonresident (out-of-state). Requested: 3-day fishing license. No certificate shown. Records check: no suspensions on file. Received 2025-08-30. Next unused WD-004418.
Work: nonresident 3day fee 20. 30 + 2 = 32, August has 31 days, 32 - 31 = 1 -> September 1.
Output:
{"holder_name": "Priya Nandakumar", "date_received": "2025-08-30", "form_number": "WD-004418", "document": "fishing_license_3day", "decision": "issue", "fee_usd": 20, "valid_through": ["2025-09-01"]}

### Example 3 (issued, other documentation, year rollover)
Input:
Applicant: Harbor Supply Co (age on form: 58). State resident. Requested: game transport permit. Hunter education certificate on file. Records check: clear. Received 2025-12-20. Next unused WD-004419.
Work: fee 10. 20 + 30 = 50, December has 31 days, 50 - 31 = 19 -> January 19 of 2026.
Output:
{"holder_name": "Harbor Supply Co", "date_received": "2025-12-20", "form_number": "WD-004419", "document": "game_transport_permit", "decision": "issue", "fee_usd": 10, "valid_through": ["2026-01-19"]}

### Example 4 (no license needed)
Input:
Applicant: Lena Ortiz-Brandt, age 12. State resident. Requested: annual fishing license. Certificate: none. Records check: clear. Received 2025-05-03. Next unused WD-004420.
Output:
{"holder_name": "Lena Ortiz-Brandt", "date_received": "2025-05-03", "form_number": "WD-004420", "document": "fishing_license_annual", "decision": "no_license_needed", "fee_usd": 0, "valid_through": []}

### Example 5 (senior resident, annual)
Input:
Applicant: Walter E. Pruitt, age 71. State resident. Requested: annual fishing license. Records check: clear. Received 2025-03-18. Next unused WD-004421.
Output:
{"holder_name": "Walter E. Pruitt", "date_received": "2025-03-18", "form_number": "WD-004421", "document": "fishing_license_annual", "decision": "issue", "fee_usd": 10, "valid_through": ["2025-12-31"]}
