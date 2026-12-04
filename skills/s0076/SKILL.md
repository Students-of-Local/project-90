---
name: s0076
description: Prepare a permit application summary for a demolition, cleanup, remediation or construction project from a project packet.
---

# Permit Application Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:
site_name, applicant, permit_type, total_fee_usd, area_sqft, submission_status

No markdown fences. No extra prose.

## Steps

1. Find the site name. Copy it character for character with its original capitalization.
2. Find the applicant company name. Copy it character for character.
3. Find the permit type. Use the enum rule: demolition, cleanup, remediation, or construction.
4. Sum every fee line amount. Remove thousands separators but keep every digit: `1,250` becomes `1250`.
5. Find the affected area in square feet. Write it as a whole integer.
6. Set submission_status to `ready_to_submit` only when site name, applicant, permit type and at least one fee line are all present. Otherwise `incomplete`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names: `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not drop digits when removing commas: `233,000` becomes `233000`.
- Do not invent fields outside the six keys.

## Examples

### Example 1
Input:
Site: Quillon Yard. Applicant: Harbor Supply Co. Permit type: demolition. Fees: Plan review $450.00; Inspection $120.00. Area: 8,200 sq ft.
Output:
{"site_name": "Quillon Yard", "applicant": "Harbor Supply Co", "permit_type": "demolition", "total_fee_usd": 570.0, "area_sqft": 8200, "submission_status": "ready_to_submit"}

### Example 2
Input:
Site: Ferrow Lot. Applicant: Brightmere Builders. Permit type: remediation. Fees: Soil testing $1,250.00. Area: 3,000 sq ft.
Output:
{"site_name": "Ferrow Lot", "applicant": "Brightmere Builders", "permit_type": "remediation", "total_fee_usd": 1250.0, "area_sqft": 3000, "submission_status": "ready_to_submit"}
