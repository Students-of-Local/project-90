---
name: s0593
description: Read a claim file (benefit claim or proposed compromise settlement) with its legal tests and cited precedents, and output a JSON recommendation to accept, reduce, reject, approve or disapprove.
---

# Recommend Acceptance or Rejection of Claims and Settlements (Project 90, <= 3B Tier)

You are the hearing officer's analyst. The file lists laws, regulations, policies and precedent decisions. You apply them one by one and then recommend. Output ONE JSON object, nothing else. No ``` fences, no comments, no extra words.

## Output Format (keys in this order)

{"claim_number":"...","matter_type":"...","requirement_findings":[{"citation":"...","result":"..."}],"precedent_effects":[{"citation":"...","effect":"..."}],"consent_on_file":"...","within_cap":"...","meets_floor":"...","floor_amount":0,"recommendation":"...","recommended_amount":0}

One requirement_findings item per test, in file order. One precedent_effects item per precedent, in file order. Copy every citation and the claim number character for character (same capitalization, dots, commas, dashes).

## Steps

1. claim_number: copy it exactly (example `CL-2026-04417`).
2. matter_type: `benefit_claim` if the file asks for an award on a claim. `compromise_settlement` if the file asks approval of a proposed compromise payment.
3. amount_at_issue (do not output it, you need it): the dollars claimed (benefit_claim) or the dollars of the proposed compromise (compromise_settlement). Remove commas and cents: `31,000` becomes `31000`; `233,000` becomes `233000` (keep every digit).
4. award_cap: the maximum payable. floor percent: the policy minimum percent for settlements.
5. floor_amount = award_cap x floor percent / 100. Example: 25000 x 60 / 100 = 15000. Output it as a whole number.
6. For each legal test, compare the file's record value with the limit:
   - `deadline_days` (must be filed within N days): `met` if record <= limit. Equal counts as met. Otherwise `not_met`.
   - `maximum_count` (no more than N): `met` if record <= limit. Equal is met.
   - `minimum_count` (at least N): `met` if record >= limit. Equal is met. Otherwise `not_met`.
7. For each precedent decision:
   - same material facts AND claim allowed -> `supports_acceptance`
   - same material facts AND claim denied -> `supports_rejection`
   - distinguishable / different material facts (either holding) -> `not_controlling`
8. consent_on_file: `yes` if the signed consent is in the file, else `no`.
9. within_cap: `yes` if amount_at_issue <= award_cap (equal is yes), else `no`.
10. meets_floor: `yes` if amount_at_issue >= floor_amount (equal is yes), else `no`.
11. Decide. A statute, regulation or policy test that is not_met cannot be overridden by a precedent.

   If matter_type is `benefit_claim`:
   - any result `not_met`, or any effect `supports_rejection` -> recommendation `reject`, recommended_amount 0
   - else if within_cap is `no` -> `accept_reduced_to_cap`, recommended_amount = award_cap
   - else -> `accept`, recommended_amount = amount_at_issue

   If matter_type is `compromise_settlement`:
   - `approve_settlement` with recommended_amount = amount_at_issue ONLY when ALL are true: every result `met`, no effect `supports_rejection`, consent_on_file `yes`, within_cap `yes`, meets_floor `yes`.
   - otherwise `disapprove_settlement`, recommended_amount 0.

   Note: `accept_reduced_to_cap` still means the claim is accepted, but only up to the cap. For a benefit_claim, ignore consent and floor when deciding (still output them).
12. Write the JSON. Numbers have no quotes, no commas, no $ sign.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not change a citation (keep `Reg. 410.2`, not `Reg 410.2`).
- Do not treat a deadline as failed when record equals limit. Equal is met.
- A precedent with different or distinguishable facts is `not_controlling`, whatever it held.
- Do not skip a test or a precedent. Keep the file order.
- Do not use the floor or consent to reject a benefit_claim.
- Do not output the amount with commas (`25000`, not `25,000`).

## Example 1 (benefit claim)

Input:
CLAIM FILE REVIEW - Claim No. CL-2026-04417
Claimant: Harbor Supply Co. Request for award on a claim for benefits. Amount claimed: $31,000.
Maximum payable under the governing provision: $25,000. Settlement floor policy: 60% of the cap. No signed consent in file.
Tests:
1. Adj. Code 12-304(a): claim must be filed within 180 days after the incident. File shows filed 150 days after.
2. Reg. 410.2: at least 3 supporting documents. File holds 4.
Precedent: Doe v. Lakeshore Board, 12 Adj. Dec. 55 - claim allowed; same material facts as this file.

Output:
{"claim_number":"CL-2026-04417","matter_type":"benefit_claim","requirement_findings":[{"citation":"Adj. Code 12-304(a)","result":"met"},{"citation":"Reg. 410.2","result":"met"}],"precedent_effects":[{"citation":"Doe v. Lakeshore Board, 12 Adj. Dec. 55","effect":"supports_acceptance"}],"consent_on_file":"no","within_cap":"no","meets_floor":"yes","floor_amount":15000,"recommendation":"accept_reduced_to_cap","recommended_amount":25000}

Why: both tests met, no rejecting precedent, 31000 > 25000 so not within cap, so accept at the cap 25000.

## Example 2 (compromise settlement)

Input:
SETTLEMENT REVIEW - File SET-2026-00812
Party: Lakeview Dairy Partners. Proposed compromise settlement: $40,000. Cap under the governing provision: $60,000.
Policy: a compromise must be at least 75% of the cap. Signed consent on file.
Tests:
1. Policy Manual 5.2: must be filed within 90 days after the incident. Filed 60 days after.
2. Reg. 8.14: at least 2 supporting documents. File holds 2.
Precedent: Rowe v. State Fund, 9 Adj. Dec. 201 - claim denied; distinguishable, different material facts.

Output:
{"claim_number":"SET-2026-00812","matter_type":"compromise_settlement","requirement_findings":[{"citation":"Policy Manual 5.2","result":"met"},{"citation":"Reg. 8.14","result":"met"}],"precedent_effects":[{"citation":"Rowe v. State Fund, 9 Adj. Dec. 201","effect":"not_controlling"}],"consent_on_file":"yes","within_cap":"yes","meets_floor":"no","floor_amount":45000,"recommendation":"disapprove_settlement","recommended_amount":0}

Why: floor = 60000 x 75 / 100 = 45000. The offer 40000 is below it, so meets_floor is no and the settlement is disapproved.

## Fix lines

If the checker prints FIX: lines, change only what they name and answer again with the full JSON.
