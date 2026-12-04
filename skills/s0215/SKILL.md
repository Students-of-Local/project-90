---
name: s0215
description: Compute the license fee to collect for each application and the total to collect, from a fee schedule and application list.
---

# Collect fees for licenses (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"schedule_name": <string>, "applications": [{"applicant": <string>, "fee": <number>}, ...], "total_to_collect": <number>}

No markdown fences. No extra prose.

## Steps

1. Copy the schedule name exactly as written, with its original capitalization.
2. Read the base fee in dollars.
3. For each application, in input order:
   a. Copy the applicant name exactly, with its original capitalization and suffix.
   b. Read the surcharge percent (for example `10%` is 10).
   c. Compute fee = base fee + base fee * surcharge percent / 100.
   d. If the application was filed late, add a flat late penalty of 25 to the fee.
4. total_to_collect is the sum of all application fees.
5. Round every fee to 2 decimal places. Do not round in the middle of a calculation.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop the late penalty.
- Do not apply the surcharge to the late penalty.
- Copy names character for character. `Harbor Supply Co` stays `Harbor Supply Co`.
- When removing thousands separators, keep every digit: `1,250` becomes `1250`.

## Examples

### Example 1
Input:
Schedule: Regional Licensing Schedule 2026. Base fee: 150 dollars.
Harbor Supply Co (wholesale, surcharge 10%, filed on time).
Quillon Foods LLC (retail, surcharge 5%, filed late).
Output:
{"schedule_name": "Regional Licensing Schedule 2026", "applications": [{"applicant": "Harbor Supply Co", "fee": 165.0}, {"applicant": "Quillon Foods LLC", "fee": 182.5}], "total_to_collect": 347.5}
