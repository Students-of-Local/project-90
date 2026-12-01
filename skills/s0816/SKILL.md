---
name: s0816
description: Write a narrative summary of a patient's visit facts for another health care provider, using only stated facts.
---

# Narrative Patient Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys: summary, patient_id, visit_type, key_findings. No markdown fences, no extra prose.

## Steps

1. Copy patient_id exactly from the input.
2. Pick visit_type from: prenatal, postpartum, gynecologic, labor_delivery. Use the cue words in the input.
3. Copy key_findings as a list of the findings stated in the input, unchanged.
4. Write summary using only the narrative text. Do not add diagnoses or facts not stated.

## Traps (Do Not Do These)

- Do not add findings that are not in the input.
- Do not wrap output in ``` fences.
- Do not change any value or number.

## Examples

### Example 1
Input: patient_id PT-4471, prenatal visit. Narrative: Thirty-two week gestation, reports mild ankle swelling. Findings: blood pressure 118/76; fetal heart rate 140 bpm.
Output:
{"summary": "Thirty-two week gestation, reports mild ankle swelling.", "patient_id": "PT-4471", "visit_type": "prenatal", "key_findings": ["blood pressure 118/76", "fetal heart rate 140 bpm"]}
