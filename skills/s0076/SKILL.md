---
name: s0076
description: Prepare a permit application summary for a demolition, cleanup, remediation or construction project from a project packet.
---

# Permit Application Summary

## Output Format

Return one JSON object with exactly these keys:
site_name, applicant, permit_type, fee_amounts, area_sqft, submission_status

- `site_name`, `applicant`: copied exactly, keeping original capitalization.
- `permit_type`: one of demolition, cleanup, remediation, construction.
- `fee_amounts`: a JSON list of the permit fee line amounts, as plain numbers. If the packet shows no fee lines (for example "no fee lines assessed yet"), write an empty list `[]`.
- `area_sqft`: the affected area as a whole number, every digit kept.
- `submission_status`: `ready_to_submit` or `incomplete`.

No markdown fences. No extra prose. Do not add a total key: a script computes the total from `fee_amounts`.

## Steps

1. Copy the site name character for character with its original capitalization, even when it starts the input.
2. Copy the applicant company name character for character with its original capitalization (`Harbor Supply Co` stays `Harbor Supply Co`).
3. Pick the permit type word that names the permit ("remediate" means remediation, "build" means construction).
4. List every permit fee line amount in `fee_amounts`. Remove thousands separators but keep every digit: each comma stands for three more digits, so `233,000` becomes `233000`. Do not add them up. Contractor estimates are never fee lines. No fee lines at all means `[]`.
5. Copy the affected area in square feet as a whole integer. Keep every digit (`377,488` becomes `377488`). `SF`, `sq ft` and `square feet` are all square feet.
6. Set submission_status to `ready_to_submit` only when site name, applicant, permit type and at least one fee line are present. With an empty `fee_amounts` it is always `incomplete`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names.
- Do not drop digits when removing commas.
- Do not include contractor estimates in fee_amounts.
- Do not compute or output a total yourself.
- Do not invent fields outside the six keys.
- Do not omit `fee_amounts`; use `[]` when there are no fee lines.

## Examples

### Example 1
Input:
Site: Quillon Yard. Applicant: Harbor Supply Co. Permit type: demolition. Fees: Plan review $450.00; Inspection $120.00. Area: 8,200 sq ft.
Output:
{"site_name": "Quillon Yard", "applicant": "Harbor Supply Co", "permit_type": "demolition", "fee_amounts": [450.00, 120.00], "area_sqft": 8200, "submission_status": "ready_to_submit"}

### Example 2
Input:
Site: Ferrow Lot. Applicant: Brightmere Builders. Permit type: remediation. Fees: Soil testing $1,250.00. Area: 3,000 sq ft.
Output:
{"site_name": "Ferrow Lot", "applicant": "Brightmere Builders", "permit_type": "remediation", "fee_amounts": [1250.00], "area_sqft": 3000, "submission_status": "ready_to_submit"}

### Example 3 (no fee lines)
Input:
Harbor Supply Co has filed a construction permit application at Garrick Terminal. The disturbed area measures 2126 square feet, and the agency fee schedule shows no fee lines assessed yet. The contractor estimate for the work is 1814000 USD, which is not a permit fee.
Output:
{"site_name": "Garrick Terminal", "applicant": "Harbor Supply Co", "permit_type": "construction", "fee_amounts": [], "area_sqft": 2126, "submission_status": "incomplete"}
