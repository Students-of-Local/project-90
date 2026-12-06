---
name: s0841
description: Compile and audit medical records documenting patient condition, treatment, research data, and cost control metrics.
---

# Medical Records Compilation and Auditing (s0841)

## Output Skeleton
```json
{
  "patient_id": "PT-10001",
  "encounter_id": "ENC-2001",
  "primary_diagnosis_code": "E11.9",
  "secondary_diagnosis_codes": ["I10"],
  "procedure_codes": ["99214"],
  "total_billed_amount": 1250.0,
  "approved_cost_amount": 950.0,
  "cost_variance_amount": 300.0,
  "cost_control_status": "under_threshold",
  "research_registry_eligible": "yes",
  "care_quality_measure_met": "no"
}
```

## Steps
1. Copy `patient_id`, `encounter_id`, `primary_diagnosis_code`, `secondary_diagnosis_codes`, and `procedure_codes` verbatim.
   - Ensure order and casing are preserved exactly as written in the record.
2. Compute financial amounts:
   - `total_billed_amount`: Sum of item billed amounts (number with up to 2 decimal places).
   - `approved_cost_amount`: Sum of item approved amounts (number with up to 2 decimal places).
   - `cost_variance_amount`: `round(total_billed_amount - approved_cost_amount, 2)`.
3. Evaluate `cost_control_status`:
   - If `cost_variance_amount > cost_variance_threshold`, set `"exceeds_threshold"`.
   - Otherwise, set `"under_threshold"`.
4. Evaluate `research_registry_eligible`:
   - Check if `study_inclusion_criteria_met` is `"yes"` AND `informed_consent_signed` is `"yes"`.
   - If both are `"yes"`, set `"yes"`. Otherwise, set `"no"`.
5. Evaluate `care_quality_measure_met`:
   - If `vital_signs_recorded` is `"yes"` AND `treatment_plan_documented` is `"yes"` AND `follow_up_scheduled` is `"yes"`, set `"yes"`.
   - Otherwise, set `"no"`.

## Traps & Rules
- Output valid JSON only without markdown formatting or surrounding code fences.
- Every string marked with fact source must be copied character-for-character.
- All booleans are string enums: `"yes"` or `"no"`.

## Worked Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)
Input:
Patient ID: PT-90111
Encounter ID: ENC-55102
Primary Diagnosis: J45.909
Secondary Diagnoses: R05.9, E66.01
Procedures: 94010, 94060
Itemized charges:
- Charge 1: Billed 350.00, Approved 200.00
- Charge 2: Billed 150.50, Approved 120.00
Cost variance threshold: 100.00
Study inclusion criteria met: yes
Informed consent signed: yes
Vital signs recorded: yes
Treatment plan documented: yes
Follow-up scheduled: no

Output:
{
  "patient_id": "PT-90111",
  "encounter_id": "ENC-55102",
  "primary_diagnosis_code": "J45.909",
  "secondary_diagnosis_codes": ["R05.9", "E66.01"],
  "procedure_codes": ["94010", "94060"],
  "total_billed_amount": 500.5,
  "approved_cost_amount": 320.0,
  "cost_variance_amount": 180.5,
  "cost_control_status": "exceeds_threshold",
  "research_registry_eligible": "yes",
  "care_quality_measure_met": "no"
}
