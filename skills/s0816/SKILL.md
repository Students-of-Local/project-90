---
name: s0816
description: Write a narrative medical record entry and a provider summary from structured encounter facts, returning JSON.
---

# Medical Record Narrative and Provider Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, and nothing else:

{"record_entry": "...", "provider_summary": "...", "next_visit_date": "YYYY-MM-DD"}

No markdown fences. No extra keys.

## Steps

1. Read the encounter facts: patient name, age, encounter date, visit type, gestational weeks, blood pressure, weight, findings, next visit interval, referral.
2. record_entry: copy the clinical findings text exactly as written, with its original capitalization.
3. provider_summary: choose the sentence that matches the visit type from the allowed list. Use the exact sentence.
4. next_visit_date: add the next visit weeks (7 days each) to the encounter date. Write the result as YYYY-MM-DD.
5. Check the JSON: three keys only, values are strings except none, date is valid.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of copied text.
- Do not invent findings or referrals not in the input.
- Weeks to days: multiply by 7, do not add 1.

## Examples

### Example 1
Input facts: encounter date 2026-02-11, visit prenatal, next visit 2 weeks, findings "Fundal height consistent with dates. Fetal movement present."
Output:
{"record_entry": "Fundal height consistent with dates. Fetal movement present.", "provider_summary": "Prenatal visit at 28 weeks, stable, routine follow-up.", "next_visit_date": "2026-02-25"}

### Example 2
Input facts: encounter date 2026-03-03, visit postpartum, next visit 4 weeks, findings "Incision healing well. Lochia moderate."
Output:
{"record_entry": "Incision healing well. Lochia moderate.", "provider_summary": "Postpartum visit, stable, routine follow-up.", "next_visit_date": "2026-03-31"}
