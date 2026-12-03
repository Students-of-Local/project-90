---
name: s0794
description: Document the performance, interpretation, and outcome of one radiology procedure as a structured record.
---

# Radiology Procedure Documentation (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, in this order:
procedure_name, modality, performed_date, indication, technique_note, contrast_given, interpretation_category, key_finding, outcome_status, followup_recommended

No markdown fences. No extra prose. No extra keys.

## Steps

1. Find the procedure name. Copy it character for character, keeping original capitalization.
2. Set modality to one of: CT, MRI, X-ray, Ultrasound, Mammography, Fluoroscopy, Nuclear Medicine.
3. Copy performed_date exactly as written, in YYYY-MM-DD form.
4. Copy the indication text exactly as written.
5. Copy the technique note text exactly as written, without its label.
6. contrast_given is "yes" only if the record says contrast was given. "no" if it says without or non-contrast.
7. interpretation_category: "normal" for no acute abnormality or unremarkable; "abnormal_benign" for benign; "abnormal_indeterminate" for indeterminate or needing further evaluation; "abnormal_suspicious" for suspicious or concerning for malignancy.
8. Copy the primary finding sentence from the impression exactly as written.
9. outcome_status: "completed" if performed or completed; "cancelled" if cancelled; "incomplete" if terminated early or incomplete.
10. followup_recommended is "yes" only if the record recommends follow-up or repeat imaging; "no" otherwise.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed.
- Do not change capitalization of copied text.
- Do not treat "no contrast" as contrast given.
- Do not treat "no follow-up" as follow-up recommended.

## Examples

### Example 1
Input:
Procedure: CT Abdomen Pelvis with Contrast
Date performed: 2026-02-11
Indication: Abdominal pain, rule out appendicitis
Technique: Portal venous phase, weight-based IV contrast
Impression: No acute abnormality identified. No follow-up needed.
Status: completed

Output:
{"procedure_name": "CT Abdomen Pelvis with Contrast", "modality": "CT", "performed_date": "2026-02-11", "indication": "Abdominal pain, rule out appendicitis", "technique_note": "Portal venous phase, weight-based IV contrast", "contrast_given": "yes", "interpretation_category": "normal", "key_finding": "No acute abnormality identified.", "outcome_status": "completed", "followup_recommended": "no"}

### Example 2
Input:
Procedure: MRI Lumbar Spine without Contrast
Date performed: 2026-03-04
Indication: Chronic low back pain with radiculopathy
Technique: Sagittal T1 and T2, axial T2
Impression: Small L5-S1 disc protrusion, indeterminate significance. Repeat in 6 months.
Status: completed

Output:
{"procedure_name": "MRI Lumbar Spine without Contrast", "modality": "MRI", "performed_date": "2026-03-04", "indication": "Chronic low back pain with radiculopathy", "technique_note": "Sagittal T1 and T2, axial T2", "contrast_given": "no", "interpretation_category": "abnormal_indeterminate", "key_finding": "Small L5-S1 disc protrusion, indeterminate significance.", "outcome_status": "completed", "followup_recommended": "yes"}
