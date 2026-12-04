---
name: s0841
description: Compile a patient's medical record entry documenting condition and treatment from a chart excerpt.
---

# Medical Records Compilation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"record_number": "...", "patient_name": "...", "visit_date": "YYYY-MM-DD", "visit_type": "...", "diagnoses": [{"description": "...", "status": "..."}], "treatments": [{"treatment": "...", "quantity": 0}]}

No markdown fences. No prose before or after the JSON.

## Steps

1. Find the medical record number. Copy it character for character, original case kept.
2. Find the patient's full name. Copy it character for character, original case kept (e.g. `Lena Ortega`). Drop titles.
3. Find the encounter date. Write it as YYYY-MM-DD.
4. Choose visit_type from: office_visit, telehealth, inpatient, emergency. Use the cue words in the chart.
5. List each diagnosis with its description copied exactly and a status from: active, resolved, chronic.
6. List each treatment with its name copied exactly and a quantity as a whole integer. Remove thousands separators but keep every digit (`1,200` becomes `1200`).
7. Check the JSON is valid and every required key is present.

## Traps (Do Not Do These)

- Do not change capitalization of names or record numbers.
- Do not drop digits when removing commas.
- Do not write quantities as strings.
- Do not add keys that are not in the output format.

## Examples

### Example 1
Input: Record MR-20418. Patient Lena Ortega seen 14 March 2026 at an office visit. Diagnosis: Type 2 diabetes mellitus, chronic. Metformin 500 mg, 60 doses.
Output:
{"record_number": "MR-20418", "patient_name": "Lena Ortega", "visit_date": "2026-03-14", "visit_type": "office_visit", "diagnoses": [{"description": "Type 2 diabetes mellitus", "status": "chronic"}], "treatments": [{"treatment": "Metformin 500 mg", "quantity": 60}]}

### Example 2
Input: Record MR-7731, patient Harbor Supply Co staff member Dana Liu. Telehealth visit 2026-01-09. Diagnosis: Acute bronchitis, resolved. Amoxicillin 1,250 mg, 20 doses.
Output:
{"record_number": "MR-7731", "patient_name": "Dana Liu", "visit_date": "2026-01-09", "visit_type": "telehealth", "diagnoses": [{"description": "Acute bronchitis", "status": "resolved"}], "treatments": [{"treatment": "Amoxicillin 1250 mg", "quantity": 20}]}
