---
name: s0685
description: Review an elementary-school student records packet, decide how to add, update, correct, complete or verify each file entry and how to handle each records request under law and district policy, and answer in strict JSON.
---

# Student Records Maintenance (Project 90, <= 3B Tier)

Input: a records packet for ONE student. It holds the cumulative-file entries, the documents received for each entry, the district records rules, and records-release requests.
Output: ONE raw JSON object. No ``` fences. No extra words.

## Output Format

{"student_id":"...","items":[{"field":"...","action":"..."}],"requests":[{"request_label":"...","decision":"..."}],"follow_up_due":"YYYY-MM-DD","open_follow_ups":0,"file_status":"..."}

- `items`: one object per record item, in the SAME order as the packet. Never skip one.
- `requests`: one object per release request, in the SAME order as the packet.
- Copy `student_id`, `field` and `request_label` character for character, keeping capital letters (example: `Home address`, `Pinecrest Academy`).

## Steps

1. Copy the student ID.
2. For each record item, read 4 things:
   - requirement: `required by state law`, `district policy` or `administrative regulation` means REQUIRED. `optional` or `not required` means OPTIONAL.
   - file entry: what is in the file now. The text `[blank]` means nothing is on file. Note its entry date.
   - source type (the document received):
     - `official_document` = birth certificate, court order, transfer records, state or district official record.
     - `family_form` = a form the parent or guardian signed or sent.
     - `informal_note` = verbal report, unsigned note, sticky note, "student said", hearsay.
     - `none` = no document (also `[none]`).
   - source value and source date.
3. Pick the action with the ORDERED list below. Stop at the first line that fits.
4. For each release request, pick the decision from the request table.
5. Compute `follow_up_due`, `open_follow_ups`, `file_status`.
6. Write the JSON.

## Item action list (first match wins)

A. File entry is `[blank]`:
   - source type is official_document or family_form and it has a value -> `add_entry`
   - otherwise, requirement is OPTIONAL -> `leave_blank`
   - otherwise (REQUIRED) -> `request_missing`
B. Source type is none -> `no_change`
C. Source value equals file entry (same letters and digits; ignore capital letters) -> `no_change`
D. Source type is informal_note -> `verify_before_change`
E. Source date is LATER than the file entry date (strictly later) -> `update_entry`
F. Source type is official_document (date same or earlier) -> `correct_error`
G. Anything else (a family_form that is not later) -> `verify_before_change`

Meaning: `update_entry` = the fact changed, write the newer value. `correct_error` = the file was wrong, fix it from the official document. `verify_before_change` = do NOT change the file, ask the family or check first. `request_missing` = required item empty, ask the family. `leave_blank` = optional and empty, nothing to do.
Dates are YYYY-MM-DD, so compare year, then month, then day.

## Release request table

Requester (who asks) and consent:
- parent_or_guardian (the student's parent or legal guardian) -> `release`
- school_official (staff of the same district with an educational need, such as principal or counselor) -> `release`
- new_school (a school the student is enrolling in or transferring to) -> `release_and_log`
- court_order (a subpoena or court order) -> `notify_parent_then_release`
- outside_party (anyone else: tutoring center, club, agency, relative who is not a guardian):
  - consent_on_file (signed consent is on file) -> `release_and_log`
  - no_consent -> `deny`

## Totals

- `open_follow_ups` = number of items whose action is `request_missing` or `verify_before_change`. Requests are not counted.
- `file_status` = `no_action_needed` if EVERY item action is `no_change` or `leave_blank`; otherwise `action_needed`.
- `follow_up_due` = review date + the number of days the packet gives families to respond.
  Add the days to the day number. If it passes the month length, subtract the month length and go to the next month (December goes to January of the next year).
  Month lengths: Jan 31, Feb 28 (29 in leap years like 2028), Mar 31, Apr 30, May 31, Jun 30, Jul 31, Aug 31, Sep 30, Oct 31, Nov 30, Dec 31.
  Write two digits for month and day.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not reorder, merge or drop items or requests.
- Do not use any action word that is not in the lists above.
- An optional blank item is `leave_blank`, never `request_missing`.
- An informal_note never changes the file, never `update_entry`, and never `add_entry`.
- `open_follow_ups` is a number, not a string.
- Do not rewrite names: copy `Home address` as `Home address`.

## Example

Input:
STUDENT RECORDS REVIEW - Harbor View Elementary
Student ID: 20417-B    Review date: 2025-10-06
District policy: families have 30 days to return missing or disputed items.

1. Home address (required by state law)
   File: 412 Larkspur Lane, entered 2025-08-20
   Received: parent form dated 2025-09-30: 88 Harbor Street Apt 4
2. Immunization record (required by state law)
   File: [blank], entered [blank]
   Received: official document (state immunization record) dated 2025-09-15: Up to date
3. Birth date (district policy)
   File: 2015-03-12, entered 2025-08-20
   Received: official document (birth certificate) dated 2025-08-01: 2015-03-21
4. Emergency contact phone (administrative regulation)
   File: [blank], entered [blank]
   Received: none [none] dated [none]
5. Allergy note (district policy)
   File: Peanuts, entered 2025-08-20
   Received: informal note dated 2025-09-22: student said also shellfish
6. Bus number (optional)
   File: [blank], entered [blank]
   Received: none [none] dated [none]
7. Guardian name (district policy)
   File: Priya Nair, entered 2025-08-20
   Received: parent form dated 2025-09-10: priya nair

RELEASE REQUESTS
R-1 Transcript copy for Pinecrest Academy - requested by the school the student is transferring to; no consent form.
R-2 Progress report for Dana's aunt - relative, not a guardian; no consent form.

Reasoning (not written out): 1 differs, form 2025-09-30 is later than 2025-08-20 -> update_entry. 2 blank with official source -> add_entry. 3 differs, 2025-08-01 not later, official -> correct_error. 4 blank, required, no source -> request_missing. 5 informal -> verify_before_change. 6 blank, optional -> leave_blank. 7 same ignoring capitals -> no_change. R-1 new_school -> release_and_log. R-2 outside_party, no consent -> deny. Open follow-ups: items 4 and 5 = 2. Due: 2025-10-06 + 30 days = Oct 36 -> Nov 5.

Output:
{"student_id":"20417-B","items":[{"field":"Home address","action":"update_entry"},{"field":"Immunization record","action":"add_entry"},{"field":"Birth date","action":"correct_error"},{"field":"Emergency contact phone","action":"request_missing"},{"field":"Allergy note","action":"verify_before_change"},{"field":"Bus number","action":"leave_blank"},{"field":"Guardian name","action":"no_change"}],"requests":[{"request_label":"R-1 Transcript copy for Pinecrest Academy","decision":"release_and_log"},{"request_label":"R-2 Progress report for Dana's aunt","decision":"deny"}],"follow_up_due":"2025-11-05","open_follow_ups":2,"file_status":"action_needed"}
