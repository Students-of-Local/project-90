---
name: s1199
description: Complete a postal form (address change, mail theft or loss, or special service such as registered or priority mail) from a request record, returning the filled fields as JSON.
---

# Postal Clerk Form Completion (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences, no prose.

{"form_type": "...", "customer_name": "...", "service_name": "...", "reference_number": "...", "event_date": "YYYY-MM-DD", "service_level": "...", "item_count": 0}

## Steps

1. Find the request kind. Pick `form_type` from these exact values:
   - `address_change` for a change of address or forwarding order.
   - `mail_theft` for stolen mail.
   - `mail_loss` for lost or missing mail.
   - `special_service` for registered, priority or other special-service mail.
2. Copy `customer_name` exactly as written, keeping original capitalization. Do not add titles.
3. Copy `service_name` exactly as written (for example `Registered Mail`). Use an empty string when none is named.
4. Copy `reference_number` exactly as printed (tracking, case or article number). Use an empty string when none is printed.
5. Write `event_date` as YYYY-MM-DD. Keep the year, month and day exactly as on the request.
6. Pick `service_level`:
   - `priority` only when priority mail is named.
   - `registered` only when registered mail is named.
   - `standard` for a plain or first-class mailing.
   - `none` for a non-service request such as an address change with no service named.
   The word "registered" in a sentence about something else does not make the level `registered`.
7. Set `item_count` to the number of mail pieces named, as a whole-number integer written as digits. Remove commas from large numbers: `1,200` becomes `1200`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or reference numbers.
- Do not invent a reference number, date or count that is not in the record.
- Do not output `item_count` as a string: write `2`, not `"2"`.
- Do not output `service_level` as `registered` unless registered mail is actually requested.

## Examples

### Example 1
Input:
Request: lost mail. Customer Marisol Quen reports 2 pieces missing, reference RX4471209, lost on 18 February 2026. Standard mailing.
Output:
{"form_type": "mail_loss", "customer_name": "Marisol Quen", "service_name": "", "reference_number": "RX4471209", "event_date": "2026-02-18", "service_level": "standard", "item_count": 2}

### Example 2
Input:
Special service request from Dorian Vex for Registered Mail, one article, mailed 2026-03-03, no reference number yet.
Output:
{"form_type": "special_service", "customer_name": "Dorian Vex", "service_name": "Registered Mail", "reference_number": "", "event_date": "2026-03-03", "service_level": "registered", "item_count": 1}
