---
name: s0981
description: Review property details and determine whether environmental regulations are met.
---

# Environmental Regulation Review

## Output Format

Reply with exactly this JSON object and nothing else:

{"property_name": "<copied name>", "parcel_id": "<copied id>", "measured": <number>, "limit": <number>}

No markdown fences. No extra prose. No other keys.

## Steps

1. Copy property_name exactly as written in the record, character for character, keeping original capitalization and spaces, even when it starts the input or a sentence (for example "Harbor Supply Co" stays "Harbor Supply Co", never "harbor supply co"). Do not add words like "parcel" or a trailing comma.
2. Copy parcel_id exactly as written (letters, digits, dashes, same case).
3. `measured` is the measured contaminant level actually found on the property (the reading), as a plain JSON number. Remove thousands separators but keep every digit: each comma stands for three digits, so `233,000` becomes `233000`, and `1,234,567` becomes `1234567`. Drop the unit (ppm, mg/kg, ...). Keep decimals as written (`12.5`).
4. `limit` is the regulatory limit / threshold / maximum allowed, as a plain number with the same digit rule. Do not swap it with the measured value.
5. Do not compute margin or compliance. A script computes them: margin = limit - measured; compliance is "met" when measured <= limit (equal counts as met) and "not_met" when measured is above the limit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of property_name or parcel_id.
- Do not drop digits when removing commas; numbers have no quotes and no commas.
- Do not put the unit inside the numbers.
- Do not compute margin or compliance_status yourself.

## Examples

### Example 1
Input: Harbor View Lot 4, parcel HV-204-55, measured 12.5 ppm against a limit of 15.0 ppm.
Output: {"property_name": "Harbor View Lot 4", "parcel_id": "HV-204-55", "measured": 12.5, "limit": 15.0}

### Example 2
Input: Harbor Supply Co, parcel HS-330-17, measured 233,000 ppm against a limit of 250,000 ppm.
Output: {"property_name": "Harbor Supply Co", "parcel_id": "HS-330-17", "measured": 233000, "limit": 250000}

### Example 3
Input: Cedar Mill Annex, parcel CM-118-02, reading 40.0 ppm, limit 25.0 ppm, remediation required.
Output: {"property_name": "Cedar Mill Annex", "parcel_id": "CM-118-02", "measured": 40.0, "limit": 25.0}
