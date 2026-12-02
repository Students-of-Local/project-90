---
name: s1025
description: Decide acceptance for a program enrollment request and produce the enrollment record and notice as JSON.
---

# Enroll Individuals in Programs and Notify Them (Project 90, <= 3B Tier)

## Output Format

Output one JSON object with exactly these keys, in this order, and nothing else:

{"applicant": "<applicant name>", "program": "<program name>", "status": "<accepted|waitlisted|rejected>", "notify_via": "<email|phone|mail>", "notice": "<notice text>"}

No markdown fences. No prose before or after.

## Steps

1. Copy `applicant` exactly, preserving every character and capitalization.
   - Row: copy after `applicant ` up to the next ` | ` or end.
   - Memo: copy the full name immediately before the eligibility phrase (`does not meet`, `meets eligibility`, `is not eligible`, `is eligible`, `qualifies`, `does not qualify`), or after `applicant ` if present. Include all name words.
2. Copy `program` exactly.
   - Row: text between `Row: ` and ` intake sheet` (exclude `intake sheet`).
   - Memo: text between `for ` and the first period.
3. Eligibility first. If the input contains `does not meet`, `not eligible`, `fails eligibility`, `does not qualify`, or `review result: not eligible`, then `status`=`rejected` and `notice`=`Not eligible for this program.` Do this even if seats > 0.
4. Otherwise, if eligible (`meets eligibility`, `eligible`, `qualifies`, `review result: eligible`):
   - seats > 0: `status`=`accepted`, `notice`=`Enrollment confirmed.`
   - seats = 0: `status`=`waitlisted`, `notice`=`Added to waitlist.`
5. Parse seats from `open seats N` or `We have N open seat(s) left`. Keep all digits; commas are separators.
6. `notify_via`: `call`/`phone` -> `phone`; `email`/`e-mail` -> `email`; `mail`/`postal`/`letter` -> `mail`. Check email before mail.

## Traps

- Do not copy `intake sheet` into program.
- Do not let open seats override ineligibility.
- Do not change capitalization.
- Do not invent notice wording.
- Do not use names from examples.

## Examples

### Example 1 (row, strip suffix)
Input: Row: Adult Numeracy Series intake sheet | open seats 2 | applicant Felix Hartmann | review result: not eligible | notify by email
Output: {"applicant": "Felix Hartmann", "program": "Adult Numeracy Series", "status": "rejected", "notify_via": "email", "notice": "Not eligible for this program."}

### Example 2 (memo, ineligible with seat)
Input: Intake memo for Youth Mentorship Program. We have 1 open seat left. Tomas Duarte does not meet for this program, and the family asked for call notification.
Output: {"applicant": "Tomas Duarte", "program": "Youth Mentorship Program", "status": "rejected", "notify_via": "phone", "notice": "Not eligible for this program."}

### Example 3 (capitalized multi-word, e-mail)
Input: Row: Harbor Supply Co intake sheet | open seats 0 | applicant Gideon Okafor | review result: eligible | notify by e-mail
Output: {"applicant": "Gideon Okafor", "program": "Harbor Supply Co", "status": "waitlisted", "notify_via": "email", "notice": "Added to waitlist."}