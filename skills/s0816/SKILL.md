---
name: s0816
description: Write a structured narrative summary of a midwifery patient encounter for the medical record and handoff to other providers.
---

# Nurse Midwife Patient Narrative Summary (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, in this order. No markdown fences, no prose.

{"patient_id": "...", "encounter_date": "YYYY-MM-DD", "visit_type": "...", "gestational_weeks": 0, "status": "...", "next_visit_date": "YYYY-MM-DD"}

## Steps

1. Copy patient_id exactly as written in the record header.
2. Copy encounter_date as YYYY-MM-DD.
3. visit_type must be one of: prenatal, postpartum, intrapartum, well_woman.
4. gestational_weeks is the whole number of weeks as stated (integer, not a string).
5. status must be one of: stable, monitor, refer. Use the provider's stated status.
6. next_visit_date = encounter_date plus interval_days, written as YYYY-MM-DD.
7. Check every key is present and no extra keys exist.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the six listed.
- Do not write gestational_weeks as a string.
- Do not invent a date; compute next_visit_date from interval_days.

## Examples

### Example 1
Input: Patient PT-4471. Prenatal visit on 2026-02-10. 28 weeks. Stable, no concerns. Return in 14 days.
Output: {"patient_id": "PT-4471", "encounter_date": "2026-02-10", "visit_type": "prenatal", "gestational_weeks": 28, "status": "stable", "next_visit_date": "2026-02-24"}
