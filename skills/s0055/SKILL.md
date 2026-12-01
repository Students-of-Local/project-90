---
name: s0055
description: Turn a study protocol's Day 0 date and visit list into a JSON schedule of calendar dates, moving weekend clinic visits by the stated rule.
---

# Schedule Subject Visits (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object, no ``` fences, no other text:

{"study_code": "<code>", "subject_id": "<id>", "visits": [{"name": "<visit name>", "date": "YYYY-MM-DD"}]}

- Keys exactly: study_code, subject_id, visits; each visit has exactly name and date.
- One entry per visit, in the SAME order as the input.
- Copy study_code, subject_id and every name exactly as written in the input.

## Steps

1. Find: study code, subject ID, Day 0 date, the weekend rule, and each visit (name, study day N, type).
2. For each visit compute raw date = Day 0 + N calendar days.
   Do it by counting: days left in Day 0's month = month length - day; subtract, move to next month, repeat.
   Month lengths: Jan31 Feb28 (29 in 2024, 2028) Mar31 Apr30 May31 Jun30 Jul31 Aug31 Sep30 Oct31 Nov30 Dec31.
3. Find the weekday of the raw date.
   Weekday of Day 0 first (use the weekday if the input states it). Anchors: 2024-01-01 Monday, 2025-01-01 Wednesday,
   2026-01-01 Thursday, 2027-01-01 Friday, 2028-01-01 Saturday.
   Weekday of raw date = weekday of Day 0 moved forward by (N mod 7) days.
   (Quick check: N=7, 14, 21, 28 keep the same weekday as Day 0.)
4. If the type is "inpatient stay": keep the raw date. NEVER move it, even on a weekend.
5. If the type is "clinic visit" and the raw date is Monday-Friday: keep it.
6. If the type is "clinic visit" and the raw date is Saturday or Sunday, apply the rule:
   - next Monday:     Saturday +2 days, Sunday +1 day.
   - previous Friday: Saturday -1 day,  Sunday -2 days.
   The moved date is the answer date (it may cross into another month).
7. Write the JSON. Check: valid real dates, same number of visits as the input, same order.

## Traps (Do Not Do These)

- Do not move inpatient stays.
- Do not move clinic visits that land on Monday-Friday.
- Day N means N days AFTER Day 0 (Day 0 itself is the enrollment date, N=0).
- Do not sort or rename visits; do not add keys such as weekday or notes.
- Do not write dates like 3/9/2026; use YYYY-MM-DD with zero padding.

## Examples

### Example 1
Input:
Study ALPHA-12. Subject S-101 enrolled on Day 0 = 2026-03-02 (a Monday). Clinic visits or inpatient stays that fall on a weekend: clinic visits move to the next Monday; inpatient stays are not moved. Visits: Week 1 Visit, day 7, clinic visit. Week 2 Visit, day 12, clinic visit. Overnight Stay, day 19, inpatient stay. Final Visit, day 27, clinic visit.

Work: Day 7 = Mar 9 Monday, keep. Day 12 = Mar 14 Saturday, clinic, +2 = Mar 16. Day 19 = Mar 21 Saturday, inpatient, keep. Day 27 = Mar 29 Sunday, clinic, +1 = Mar 30.

Output:
{"study_code": "ALPHA-12", "subject_id": "S-101", "visits": [{"name": "Week 1 Visit", "date": "2026-03-09"}, {"name": "Week 2 Visit", "date": "2026-03-16"}, {"name": "Overnight Stay", "date": "2026-03-21"}, {"name": "Final Visit", "date": "2026-03-30"}]}

### Example 2
Input:
Study NEO-7, subject S-204, Day 0 is 2026-06-10. Weekend rule: move to the previous Friday for clinic visits; inpatient stays stay put. Visits: Baseline Labs (day 3, clinic visit); Dose Stay (day 10, inpatient stay); Final Check (day 20, clinic visit).

Work: Day 0 is Wednesday. Day 3 = Jun 13 Saturday, clinic, -1 = Jun 12. Day 10 = Jun 20 Saturday, inpatient, keep. Day 20 = Jun 30 Tuesday, keep.

Output:
{"study_code": "NEO-7", "subject_id": "S-204", "visits": [{"name": "Baseline Labs", "date": "2026-06-12"}, {"name": "Dose Stay", "date": "2026-06-20"}, {"name": "Final Check", "date": "2026-06-30"}]}
