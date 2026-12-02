---
name: s1249
description: Verify completeness and accuracy of a license application and determine whether the applicant is qualified.
---

# License Application Verification (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and no other text:

{"applicant_name": "...", "documents_complete": "complete" or "incomplete", "fee_status": "paid_in_full" or "underpaid" or "overpaid", "age_requirement_met": true or false, "prior_revocation_clear": true or false, "qualified": true or false}

No markdown fences. No extra keys.

## Steps

1. Copy applicant_name exactly as written, keeping original capitalization.
2. documents_complete is "complete" only if identity_proof, residence_proof and training_certificate are all "received". If any is "missing", use "incomplete".
3. fee_status: compare fee_paid with fee_due. Equal means "paid_in_full". Paid less means "underpaid". Paid more means "overpaid".
4. age_requirement_met is true only if age_years is greater than or equal to minimum_age_years.
5. prior_revocation_clear is true only if has_prior_revocation is "no".
6. qualified is true only if documents_complete is "complete", fee_status is "paid_in_full", age_requirement_met is true and prior_revocation_clear is true. Otherwise false.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not use the recorded qualification_status to decide; compute qualified from the rules above.
- The word "within" in a rule means equal or greater, not strictly greater.
- Copy the applicant name character for character.

## Examples

### Example 1
Input: applicant_name Dana Whitfield, identity_proof received, residence_proof missing, training_certificate received, fee_paid 75.0, fee_due 75.0, age_years 34, minimum_age_years 18, has_prior_revocation no.
Output: {"applicant_name": "Dana Whitfield", "documents_complete": "incomplete", "fee_status": "paid_in_full", "age_requirement_met": true, "prior_revocation_clear": true, "qualified": false}

### Example 2
Input: applicant_name Marcus Ocampo-Reyes, all documents received, fee_paid 40.0, fee_due 60.0, age_years 21, minimum_age_years 21, has_prior_revocation yes.
Output: {"applicant_name": "Marcus Ocampo-Reyes", "documents_complete": "complete", "fee_status": "underpaid", "age_requirement_met": true, "prior_revocation_clear": false, "qualified": false}
