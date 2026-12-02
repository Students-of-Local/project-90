---
name: s0981
description: Review property details and determine whether environmental regulations are met.
---

# Environmental Regulation Review (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:

{"property_name": "<copied name>", "parcel_id": "<copied id>", "compliance_status": "met" or "not_met", "margin": <number>}

No markdown fences. No extra prose.

## Steps

1. Copy property_name and parcel_id exactly as written in the record, keeping original capitalization.
2. Read the measured contaminant level and the regulatory limit. Remove thousands separators but keep every digit.
3. Compute margin = regulatory_limit - contaminant_reading.
4. compliance_status is "met" only when contaminant_reading is less than or equal to regulatory_limit. Otherwise it is "not_met". Note: "met" here means the reading does not exceed the limit, even when it equals the limit.
5. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of property_name or parcel_id.
- Do not drop digits when removing commas.
- Do not mark "met" when the reading exceeds the limit.

## Examples

### Example 1
Input: Harbor View Lot 4, parcel HV-204-55, measured 12.5 ppm against a limit of 15.0 ppm.
Output: {"property_name": "Harbor View Lot 4", "parcel_id": "HV-204-55", "compliance_status": "met", "margin": 2.5}

### Example 2
Input: Cedar Mill Annex, parcel CM-118-02, measured 40.0 ppm against a limit of 25.0 ppm.
Output: {"property_name": "Cedar Mill Annex", "parcel_id": "CM-118-02", "compliance_status": "not_met", "margin": -15.0}
