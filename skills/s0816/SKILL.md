---
name: s0816
description: Document patient clinical encounters and prepare structured narrative clinical transfer summaries for healthcare providers.
---

# Nurse Midwife Clinical Record and Transfer Summary (Project 90, <= 3B Tier)

Produce a single JSON object summarizing patient medical records and provider narrative communication.

## Output Skeleton

```json
{
  "record_id": "REC-00000",
  "patient_full_name": "First Last",
  "encounter_date": "YYYY-MM-DD",
  "gestational_age_weeks": 0,
  "fetal_heart_rate_bpm": 0,
  "cervical_dilation_cm": 0.0,
  "systolic_bp_mmhg": 0,
  "diastolic_bp_mmhg": 0,
  "triage_acuity": "routine",
  "transfer_narrative_summary": "narrative string copied exactly"
}
```

## Ordered Steps

1. Copy `record_id` exactly from the record ID field.
2. Copy `patient_full_name` character for character from the patient full name.
3. Format `encounter_date` as YYYY-MM-DD.
4. Read `gestational_age_weeks` as an integer number of weeks.
5. Read `fetal_heart_rate_bpm` as an integer (beats per minute).
6. Read `cervical_dilation_cm` as a number (cervical dilation in centimeters).
7. Read `systolic_bp_mmhg` and `diastolic_bp_mmhg` as integers from blood pressure.
8. Determine `triage_acuity`:
   - `emergent` if systolic_bp_mmhg >= 160 or diastolic_bp_mmhg >= 110 or fetal_heart_rate_bpm < 110 or fetal_heart_rate_bpm > 160.
   - `urgent` if not emergent and (gestational_age_weeks < 37 or cervical_dilation_cm >= 6.0 or systolic_bp_mmhg >= 140 or diastolic_bp_mmhg >= 90).
   - `routine` otherwise.
9. Copy `transfer_narrative_summary` character for character from the provider narrative summary in the encounter record.

## Traps to Avoid

- Do not wrap the JSON output in markdown fences.
- Do not alter punctuation or capitalization in `patient_full_name` or `transfer_narrative_summary`.
- Output strictly valid JSON with no trailing comments or extra text.

## Example

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):

Input:
Midwifery Record REC-91402
Patient: Eleanor Vance
Date: 2026-05-12
Gestational Age: 39 weeks
Fetal Heart Rate: 138 bpm
Cervical Dilation: 4.5 cm
Blood Pressure: 118/76 mmHg
Narrative: G2P1 at 39 weeks presenting in spontaneous active labor with reassuring fetal status.

Output:
{"record_id": "REC-91402", "patient_full_name": "Eleanor Vance", "encounter_date": "2026-05-12", "gestational_age_weeks": 39, "fetal_heart_rate_bpm": 138, "cervical_dilation_cm": 4.5, "systolic_bp_mmhg": 118, "diastolic_bp_mmhg": 76, "triage_acuity": "routine", "transfer_narrative_summary": "G2P1 at 39 weeks presenting in spontaneous active labor with reassuring fetal status."}
