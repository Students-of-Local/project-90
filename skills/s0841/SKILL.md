---
name: s0841
description: Compile a patient's visit facts into a structured medical record summary documenting condition and treatment.
---

# Compile Medical Record (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: patient_name, record_id, entries.
Each entry has date, condition, treatment, status. No markdown fences, no prose.

## Steps

1. Copy patient_name and record_id exactly as written, keeping original capitalization.
2. List one entry per visit, in the same order as the input.
3. Copy condition and treatment exactly as written.
4. Date must be YYYY-MM-DD.
5. Status is one of: improving, stable, worsening, resolved. Use the status word the visit states.

## Traps

- Do not wrap output in ``` fences.
- Do not change capitalization of names (for example, keep "Harbor Supply Co").
- Do not invent visits or fields.

## Example

Input: Patient Harbor Supply Co, record MR-20417. Visit 2026-01-08, lower back pain, physical therapy, improving.
Output:
{"patient_name": "Harbor Supply Co", "record_id": "MR-20417", "entries": [{"date": "2026-01-08", "condition": "Lower back pain", "treatment": "Physical therapy", "status": "improving"}]}
