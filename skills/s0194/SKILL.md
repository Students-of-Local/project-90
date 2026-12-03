---
name: s0194
description: Produce a structured letter-of-thanks plan for a donor gift record.
---

# Write and Send Letters of Thanks to Donors

Your reply is passed to a script (render.py) that adds 7 days to the date and prints the final answer. You only extract and copy facts. Do no date arithmetic.

## Output Format

Return one JSON object with exactly these keys:

{"salutation": "<full donor name>", "gift_summary": "<one of the four phrases>", "send_date": "<GIFT date, YYYY-MM-DD>", "delivery_method": "<mail|email>", "signature": {"name": "<sender name>", "title": "<sender title>"}}

No markdown fences. No extra prose. No extra keys.

## Steps

1. salutation: copy the FULL donor name (first name AND last name) character for character, keeping capital letters. The donor is the person named as "donor" or "donor name" or in "Donor record for ...", NOT the person who signs. Do not add Dear, Mr or Ms. Even when the preference says "first name salutation", still output the full name with both words. Some surnames look like ordinary words (for example "Area"): they are still part of the name. "Donor record for Hiro Area" gives "Hiro Area".
2. gift_summary: read the word(s) after "Designation:" and look them up in this table. Use the phrase on the right, exactly:
   - general fund, unrestricted -> "general fund gift received"
   - capital campaign, building -> "capital campaign gift received"
   - scholarship, student aid -> "scholarship gift received"
   - program, initiative -> "program gift received"
   "building" is NOT general fund: it is capital campaign. Choose "general fund gift received" only when the line says general fund or unrestricted.
3. send_date: copy the date after "Gift received on" exactly as written (YYYY-MM-DD). Do NOT add 7 days yourself; render.py does it.
4. delivery_method: look ONLY at the "Salutation preference:" line. The "Preferred delivery channel:" line is a decoy. Ignore it completely.
   - preference says "informal" or "first name" -> "email"
   - preference says "formal", "Dear Mr" or "Dear Ms" -> "mail"
   So "informal salutation" gives email even if the channel line says mail, and "formal salutation" gives mail even if the channel line says email.
5. signature.name and signature.title: copy from the line "Thanks to be signed by <name>, <title>, for <organization>." exactly, keeping capitalization.

## Traps (Do Not Do These)

- Do not use the delivery channel line to pick delivery_method.
- Do not shorten the salutation to a first name only.
- Do not map "building" to general fund.
- Do not change the capitalization of any name or title.
- Do not put the signer's name in salutation.
- Do not add 7 days to send_date yourself.
- Do not add keys.

## Examples

### Example 1
Input:
Gift acknowledgement request from Harbor Supply Co; donor Grace Vance.
Gift received on 2026-11-08 in the amount of $1,899.
Designation: initiative.
Salutation preference: informal salutation.
Thanks to be signed by Marcus Vance, Director of Advancement, for Harbor Supply Co.
Preferred delivery channel: mail.

Output:
{"salutation": "Grace Vance", "gift_summary": "program gift received", "send_date": "2026-11-08", "delivery_method": "email", "signature": {"name": "Marcus Vance", "title": "Director of Advancement"}}

(Preference is informal, so email; the channel line saying mail is ignored. render.py turns send_date into 2026-11-15.)

### Example 2
Input:
Thank-you workflow, donor name Omar Tanaka, organization Maple Valley Clinic.
Gift received on 2026-07-17 in the amount of $275.
Designation: student aid.
Salutation preference: Dear Mr salutation.
Thanks to be signed by Omar Holt, Development Officer, for Maple Valley Clinic.
Preferred delivery channel: email.

Output:
{"salutation": "Omar Tanaka", "gift_summary": "scholarship gift received", "send_date": "2026-07-17", "delivery_method": "mail", "signature": {"name": "Omar Holt", "title": "Development Officer"}}

### Example 3
Input:
Donor record for Sam Area.
Gift received on 2026-05-02 in the amount of $4,100.
Designation: building.
Salutation preference: first name salutation.
Thanks to be signed by Lena Reyes, Development Officer, for Harbor Youth Center.
Preferred delivery channel: mail.

Output:
{"salutation": "Sam Area", "gift_summary": "capital campaign gift received", "send_date": "2026-05-02", "delivery_method": "email", "signature": {"name": "Lena Reyes", "title": "Development Officer"}}

("building" is capital campaign. "first name salutation" gives email, but the salutation still holds the full name "Sam Area".)

## If render.py prints a FIX line

Change your reply as the FIX line says and reply again with only the JSON object.
