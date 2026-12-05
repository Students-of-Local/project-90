---
name: s0551
description: Correct raw remote sensing band readings for skew offset and atmospheric transmittance, and report each correction.
---

# Correct Raw Remote Sensing Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

{"sensor": "<sensor name copied exactly>", "corrections": [{"band": "B1", "raw_value": 233000, "corrected_value": 0.0, "skew_offset": 12, "atmospheric_factor": 0.92}], "correction_status": "corrected"}

## Steps

1. Copy the sensor name exactly, keeping its original capitalization.
2. For each band, copy raw_value. Remove thousands separators but keep every digit: `233,000` becomes `233000`.
3. Copy skew_offset as written.
4. Convert the atmospheric transmittance percent to a fraction: `92%` becomes 0.92.
5. Apply the correction exactly as the script does. Do not round differently.
6. Set correction_status to "corrected" if any band has a nonzero skew_offset or a transmittance below 100, otherwise "no_correction_needed".

## Traps (Do Not Do These)

- Do not drop digits when removing commas.
- Do not change the sensor name's capitalization.
- Do not write the transmittance as a percent; use the fraction.
- Do not add keys that are not in the output format.

## Examples

Input facts: sensor Harbor Scan Unit; band B1 raw 233,000, skew 12, transmittance 92%.
Output: {"sensor": "Harbor Scan Unit", "corrections": [{"band": "B1", "raw_value": 233000, "corrected_value": 0.0, "skew_offset": 12, "atmospheric_factor": 0.92}], "correction_status": "corrected"}
