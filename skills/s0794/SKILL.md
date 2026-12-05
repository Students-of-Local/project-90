---
name: s0794
description: Turn a radiology procedure log (tech notes plus dictation) into a JSON documentation record of each procedure's performance, interpretation and outcome.
---

# Radiology Procedure Documentation (Project 90, <= 3B Tier)

You are documenting every procedure the radiologist performed: how it was
performed, how it was interpreted, and what the outcome was.
Reply with ONE JSON object. No ``` fences. No extra words.

## Output Format

{"procedures_documented": N, "complications_documented": M, "entries": [
 {"accession": "...", "procedure": "...", "procedure_date": "...",
  "performance": "...", "interpretation": "...", "outcome": "...",
  "dose_review": "...", "follow_up": "..."} ]}

One entry per procedure, in the same order as the log. N and M are whole numbers.

## Steps (do them in order, for each procedure)

1. Copy `accession`, `procedure`, `procedure_date` character for character
   from the log. Keep capital letters, hyphens and prefixes
   (`RAD-5522`, `CT-guided Lung Biopsy`, `2025-03-14`).
2. `performance` (how it was done):
   - `completed_as_planned`: "completed as planned" or "technically successful".
   - `completed_modified`: "completed with technique change" or modified approach.
   - `not_completed`: "not completed" or "aborted".
3. `interpretation` (radiologist's reading):
   - `normal`: "no abnormality" or "unremarkable".
   - `benign`: "benign-appearing" or "consistent with benign".
   - `indeterminate`: "indeterminate" or "cannot exclude neoplasm".
   - `suspicious`: "suspicious for malignancy" or "highly suspicious".
4. `outcome` (what happened after):
   - `no_complication`: "no immediate complication" / "tolerated well, no complication".
   - `minor_complication`: "minor complication" / "self-limited, observed only".
   - `major_complication`: "major complication" / "required admission".
5. `dose_review`: find the fluoroscopy time in minutes.
   `required` when it is 30 or MORE (exactly 30 counts as required).
   `not_required` when it is below 30 (also when it is 0 or no fluoroscopy).
6. `follow_up`: take the FIRST rule that matches, top to bottom:
   1. outcome is `major_complication` -> `within_24_hours`
   2. outcome is `minor_complication` -> `within_1_week`
   3. performance is `not_completed` -> `within_1_week`
   4. interpretation is `suspicious` -> `within_2_weeks`
   5. interpretation is `indeterminate` -> `within_30_days`
   6. anything else (normal or benign) -> `routine`
7. `procedures_documented` = number of entries.
   `complications_documented` = number of entries whose outcome is
   `minor_complication` or `major_complication`.
8. Re-read: every enum is spelled exactly as above, and the entry count equals
   the number of procedures in the log. Do not skip a procedure, even an aborted one.

## Traps (Do Not Do These)

- Do not write sentences or a narrative report; only the JSON.
- Do not change case or spelling of the accession, procedure name, or date.
- Do not invent fields. Do not put numbers in quotes (N and M are numbers).
- "Benign-appearing" is `benign`; "cannot exclude neoplasm" is `indeterminate`, not benign.
- A complication in the notes beats a good reading: a minor complication gives
  `within_1_week` even when the reading is normal.
- Technologist notes and dictation may repeat or differ in order; use the
  radiologist wording for interpretation and the post-procedure note for outcome.

## Example

Input:
IR SUITE 2 - PROCEDURE LOG 2025-03-14
1) Acc RAD-5521 | 2025-03-14 | Ultrasound-guided Thyroid FNA
   Tech: 4 passes, fluoro time 0 min. Operator: technically successful.
   Dictation: left lobe nodule, indeterminate. Post: no immediate complication.
2) Acc RAD-5522 | 2025-03-14 | CT-guided Lung Biopsy
   Tech: needle angle changed, fluoro time 31.5 min. Operator: completed with
   technique change. Dictation: suspicious for malignancy.
   Post: minor complication, small pneumothorax, observed only.

Output:
{"procedures_documented": 2, "complications_documented": 1, "entries": [{"accession": "RAD-5521", "procedure": "Ultrasound-guided Thyroid FNA", "procedure_date": "2025-03-14", "performance": "completed_as_planned", "interpretation": "indeterminate", "outcome": "no_complication", "dose_review": "not_required", "follow_up": "within_30_days"}, {"accession": "RAD-5522", "procedure": "CT-guided Lung Biopsy", "procedure_date": "2025-03-14", "performance": "completed_modified", "interpretation": "suspicious", "outcome": "minor_complication", "dose_review": "required", "follow_up": "within_1_week"}]}

Why entry 2: 31.5 is at least 30 so dose review is required; minor
complication is rule 2 so follow-up is within_1_week (rule 4 is never reached).
