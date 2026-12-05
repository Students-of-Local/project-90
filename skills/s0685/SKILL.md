---
name: s0685
description: Audit a student cumulative file sheet and output JSON with a record-keeping action and priority for every required record item.
---

# Student Record Audit (Project 90, <= 3B Tier)

You keep student records accurate and complete as required by laws, district policies and administrative regulations. The input is an audit sheet. Output ONE JSON object and nothing else.

## Output Format

No ``` fences, no extra words. Exactly this shape:

{"student_name":"<name>","records":[{"item":"<item>","action":"<action>","priority":"<priority>"}],"items_needing_action":<integer>,"file_result":"<result>"}

## Steps

1. Copy the student name exactly as written (keep capital letters).
2. For each record row, in the same order as the sheet, copy the item name exactly as written.
3. Read four things from the row: authority, entries required, entries on file, source check.
4. Pick `action` with the FIRST rule that fits:
   - `request_missing`: entries on file is 0.
   - `complete_entry`: entries on file is more than 0 but LESS than entries required.
   - `correct_entry`: entries on file is at least entries required, but the source check says the file does NOT match the source (words like "does not match", "discrepancy").
   - `keep_as_is`: entries on file is at least entries required and the file matches the source.
5. Pick `priority`:
   - `none`: the action is `keep_as_is`.
   - `high`: the action is not `keep_as_is` AND the authority is a law (state or federal) or an administrative regulation.
   - `normal`: the action is not `keep_as_is` AND the authority is a district policy.
   (A district policy is `normal` even though it sounds important. Only law and regulation are `high`.)
6. `items_needing_action` = how many rows have an action other than `keep_as_is`. Count them.
7. `file_result` = `compliant` when `items_needing_action` is 0, otherwise `needs_action`.
8. Write the JSON. Numbers have no quotes. Rows stay in sheet order, none dropped.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not reorder, merge, rename or skip record items.
- Do not use any action or priority word other than the ones listed.
- Having MORE entries than required is fine (not incomplete).
- If entries on file is 0, the action is `request_missing` even if the source check says something.
- Do not put the number in quotes: 3 not "3".

## Example

Input:
STUDENT CUMULATIVE FILE AUDIT - Lakeview Elementary
Student: Mia Calder Ross
Record item | Required by | Entries required | Entries on file | Source check
Immunization Record | state law | 2 | 2 | matches source document
Attendance Register | administrative regulation | 180 | 171 | matches source document
Parent Contact Form | district policy | 1 | 1 | does not match source
Health Screening Form | federal law | 1 | 0 | matches source document
Field Trip Permission | district policy | 3 | 2 | matches source document

Reasoning:
- Immunization Record: 2 of 2, matches -> keep_as_is, none.
- Attendance Register: 171 < 180 -> complete_entry, regulation -> high.
- Parent Contact Form: 1 of 1 but mismatch -> correct_entry, district policy -> normal.
- Health Screening Form: 0 on file -> request_missing, law -> high.
- Field Trip Permission: 2 < 3 -> complete_entry, district policy -> normal.
- 4 rows need action, so needs_action.

Output:
{"student_name":"Mia Calder Ross","records":[{"item":"Immunization Record","action":"keep_as_is","priority":"none"},{"item":"Attendance Register","action":"complete_entry","priority":"high"},{"item":"Parent Contact Form","action":"correct_entry","priority":"normal"},{"item":"Health Screening Form","action":"request_missing","priority":"high"},{"item":"Field Trip Permission","action":"complete_entry","priority":"normal"}],"items_needing_action":4,"file_result":"needs_action"}
