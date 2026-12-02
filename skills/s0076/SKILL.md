---
name: s0076
description: Prepare a brownfield or construction permit application summary (permit types, total fee, submission deadline) from a project packet.
---

# Prepare Permit Application Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, with no markdown fences and no prose:

{"site_name": ..., "project_type": ..., "permits": [...], "total_fee_dollars": ..., "submission_deadline": ...}

- site_name: copy the site name exactly as written in the packet, keeping its original capitalization.
- project_type: one of demolition, cleanup, remediation, construction.
- permits: one object per required permit, each with permit_type and fee_dollars.
- total_fee_dollars: the sum of all permit fees.
- submission_deadline: the date as YYYY-MM-DD.

## Steps

1. Read the packet. Find the site name, the project type, the list of required permits with their fees, and the submission deadline.
2. Copy the site name character for character with its capitalization.
3. Map the project type to one of the four allowed values.
4. List each required permit. Map each permit to its permit_type value. A fee written with thousands separators: remove the commas and keep every digit (233,000 becomes 233000).
5. Add the fees to get total_fee_dollars.
6. Copy the submission deadline as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not invent permits that the packet does not list.
- Do not drop digits when removing commas from a fee.
- Do not change the capitalization of the site name.

## Examples

### Example 1
Input: Site: Harbor Supply Co. Project: demolition of the north warehouse. Required permits: demolition permit fee $1,200; air quality permit fee $450. Submit by 2026-03-14.
Output:
{"site_name": "Harbor Supply Co", "project_type": "demolition", "permits": [{"permit_type": "demolition", "fee_dollars": 1200}, {"permit_type": "air_quality", "fee_dollars": 450}], "total_fee_dollars": 1650, "submission_deadline": "2026-03-14"}

### Example 2
Input: Site: Riverside Lot 7. Project: remediation of contaminated soil. Required permits: remediation permit fee 233,000; stormwater permit fee 800. Due 2026-06-01.
Output:
{"site_name": "Riverside Lot 7", "project_type": "remediation", "permits": [{"permit_type": "remediation", "fee_dollars": 233000}, {"permit_type": "stormwater", "fee_dollars": 800}], "total_fee_dollars": 233800, "submission_deadline": "2026-06-01"}
