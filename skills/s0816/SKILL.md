---
name: s0816
description: Write a structured narrative summary of a patient encounter for other health care providers.
---

# Narrative Patient Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no extra prose:

{"patient_name": "<patient name>", "visit_date": "<YYYY-MM-DD>", "summary": "<findings text>", "next_visit_days": <integer>}

## Steps

1. Copy the patient name character for character, with original capitalization, e.g. `Mara Velinski`.
2. Copy the visit date as YYYY-MM-DD.
3. Copy the findings text exactly as written in the note into `summary`.
4. Copy the days until the next visit as an integer into `next_visit_days`.
5. Check the JSON is valid and has exactly the four keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys such as medications, vitals or referral.
- Do not change capitalization of names.
- Do not write the next-visit number as a string; write it as an integer.

## Examples

### Example 1
Input: Patient Mara Velinski, age 29, prenatal visit 2026-02-11 at 28 weeks. Findings: Fundal height consistent with dates; no edema. Next visit in 14 days.
Output:
{"patient_name": "Mara Velinski", "visit_date": "2026-02-11", "summary": "Fundal height consistent with dates; no edema.", "next_visit_days": 14}

### Example 2
Input: Patient Jo Halvorsen, postpartum visit 2026-03-02. Findings: Incision healing well; lochia moderate. Return in 7 days.
Output:
{"patient_name": "Jo Halvorsen", "visit_date": "2026-03-02", "summary": "Incision healing well; lochia moderate.", "next_visit_days": 7}
