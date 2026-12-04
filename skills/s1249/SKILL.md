---
name: s1249
description: Verify a license application for completeness, accuracy, and applicant qualification; output a JSON verdict.
---

# Verify License Application (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object with exactly these keys, in this order:

{"applicant_name": "<name>", "complete": true|false, "accurate": true|false, "qualified": true|false, "status": "submitted"|"withdrawn"}

No markdown fences. No prose before or after.

## Steps

1. Copy the applicant name exactly as written, with its original capitalization.
2. complete = true only if required_fields_missing is 0.
3. accurate = true only if fields_inconsistent is 0.
4. qualified = true only if all of these hold: age >= 18, residency_years >= residency_required, and fee_paid >= fee_required.
5. status is copied from the application: "submitted" or "withdrawn".

## Traps

- Do not mark qualified true when any single condition fails.
- "at least" means >=; a value exactly equal to the minimum passes.
- Do not wrap output in code fences.

## Examples

Input facts: applicant Maria Ortega, age 34, missing 0, inconsistent 0, residency 3.5 vs 2.0 required, fee 150 vs 150, status submitted.
Output:
{"applicant_name": "Maria Ortega", "complete": true, "accurate": true, "qualified": true, "status": "submitted"}

Input facts: applicant Tobias Rennick, age 17, missing 2, inconsistent 1, residency 0.5 vs 0.0 required, fee 0 vs 35, status submitted.
Output:
{"applicant_name": "Tobias Rennick", "complete": false, "accurate": false, "qualified": false, "status": "submitted"}
