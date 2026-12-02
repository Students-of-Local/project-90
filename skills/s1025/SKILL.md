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

1. Copy the applicant name exactly, with its original capitalization.
2. Copy the program name exactly, with its original capitalization.
3. Look at eligibility. If the input says the applicant does not meet eligibility, set status to "rejected" and notice to "Not eligible for this program."
4. Otherwise look at seats remaining. If seats remaining is greater than 0, set status to "accepted" and notice to "Enrollment confirmed."
5. If seats remaining is 0, set status to "waitlisted" and notice to "Added to waitlist."
6. Set notify_via to the preferred contact method: email, phone, or mail.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names or programs.
- Do not accept an applicant who is not eligible, even if seats are open.
- Do not invent notice wording; use only the three allowed notices.

## Examples

### Example 1
Input: Dana Whitfield applied to the Community Literacy Track. She meets eligibility. Seats remaining: 2. Preferred contact: email.
Output: {"applicant": "Dana Whitfield", "program": "Community Literacy Track", "status": "accepted", "notify_via": "email", "notice": "Enrollment confirmed."}

### Example 2
Input: Omar Reyes applied to the Evening Language Course. He meets eligibility. Seats remaining: 0. Preferred contact: phone.
Output: {"applicant": "Omar Reyes", "program": "Evening Language Course", "status": "waitlisted", "notify_via": "phone", "notice": "Added to waitlist."}

### Example 3
Input: Priya Natarajan applied to the Harbor Skills Program. She does not meet eligibility. Seats remaining: 5. Preferred contact: mail.
Output: {"applicant": "Priya Natarajan", "program": "Harbor Skills Program", "status": "rejected", "notify_via": "mail", "notice": "Not eligible for this program."}
